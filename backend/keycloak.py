import asyncio
import logging
import time
from typing import Any
import httpx
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from config import get_settings, Settings

bearer_scheme = HTTPBearer()

log = logging.getLogger(__name__)

# JWKS-Cache. Keycloak rotiert Schlüssel: neue Tokens tragen eine neue kid, alte
# Schlüssel verschwinden irgendwann. Deshalb
#  - unbekannte kid → neu laden (höchstens alle JWKS_MIN_REFRESH_S Sekunden,
#    damit gefälschte Tokens keine Abrufe auslösen)
#  - sonst nach JWKS_MAX_AGE_S neu laden, damit entfernte Schlüssel ungültig werden
JWKS_MAX_AGE_S = 3600
JWKS_MIN_REFRESH_S = 30

_jwks: dict[str, Any] | None = None
_jwks_fetched_at = 0.0
_jwks_lock = asyncio.Lock()


async def _fetch_jwks(settings: Settings) -> None:
    global _jwks, _jwks_fetched_at
    url = f"{settings.KEYCLOAK_URL}/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect/certs"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, timeout=10)
            resp.raise_for_status()
            _jwks = resp.json()
    except httpx.HTTPError:
        # Zeitstempel trotzdem setzen: sonst würde jede Anfrage den Abruf wiederholen
        _jwks_fetched_at = time.monotonic()
        if _jwks is None:
            raise
        log.warning("JWKS-Abruf fehlgeschlagen – bisherige Schlüssel bleiben in Gebrauch")
        return
    _jwks_fetched_at = time.monotonic()


def _find_key(kid: str | None) -> dict[str, Any] | None:
    if _jwks is None:
        return None
    return next((k for k in _jwks["keys"] if k.get("kid") == kid), None)


async def get_signing_key(settings: Settings, kid: str | None) -> dict[str, Any] | None:
    """Signaturschlüssel zur kid des Tokens oder None, wenn Keycloak ihn nicht kennt.
    Wirft httpx.HTTPError, wenn Keycloak nicht erreichbar ist und es keinen Cache gibt."""
    async with _jwks_lock:
        age = time.monotonic() - _jwks_fetched_at
        if _jwks is None or age >= JWKS_MAX_AGE_S:
            await _fetch_jwks(settings)
        key = _find_key(kid)
        if key is None and time.monotonic() - _jwks_fetched_at >= JWKS_MIN_REFRESH_S:
            await _fetch_jwks(settings)
            key = _find_key(kid)
        return key


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token ungültig oder abgelaufen",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        # Unverified header auslesen um den passenden Key zu wählen
        unverified_header = jwt.get_unverified_header(token)
        signing_key = await get_signing_key(settings, unverified_header.get("kid"))
        if signing_key is None:
            raise credentials_exception

        base = settings.KEYCLOAK_ISSUER or settings.KEYCLOAK_URL
        issuer = f"{base}/realms/{settings.KEYCLOAK_REALM}"
        # Audience aus dem unverifizierten Token lesen und zurückgeben,
        # damit python-jose nicht auf None==aud prüft.
        # Stattdessen prüfen wir azp (authorized party) manuell.
        unverified_claims = jwt.get_unverified_claims(token)
        aud = unverified_claims.get("aud")
        # jose 3.3 erwartet String oder None – Liste auf erstes Element kürzen
        if isinstance(aud, list):
            aud = aud[0] if aud else None

        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=aud,
        )
        azp = payload.get("azp", "")
        if azp != settings.KEYCLOAK_CLIENT_ID:
            raise credentials_exception
        return payload

    except JWTError as e:
        import logging
        logging.getLogger(__name__).warning("JWT-Fehler: %s", e)
        raise credentials_exception
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Keycloak nicht erreichbar",
        )


def require_role(role: str):
    """Dependency-Factory: prüft ob der User eine bestimmte Keycloak-Rolle hat."""
    async def _check(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        realm_roles: list[str] = (
            user.get("realm_access", {}).get("roles", [])
        )
        if role not in realm_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Rolle '{role}' erforderlich",
            )
        return user
    return _check
