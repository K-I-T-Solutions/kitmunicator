"""Zeitlich begrenzte TURN-Zugangsdaten (coturn "use-auth-secret").

Benutzername ist "<Ablauf als Unix-Zeit>:<Name>", das Passwort
base64(HMAC-SHA1(TURN_SECRET, Benutzername)). coturn rechnet mit demselben
Secret nach – das Secret selbst verlässt das Backend nie.
"""
import base64
import hashlib
import hmac
import time

from config import Settings


def turn_credentials(secret: str, name: str, ttl: int, now: float | None = None) -> tuple[str, str]:
    username = f"{int(now if now is not None else time.time()) + ttl}:{name}"
    digest = hmac.new(secret.encode(), username.encode(), hashlib.sha1).digest()
    return username, base64.b64encode(digest).decode()


def ice_servers(settings: Settings, name: str) -> list[dict]:
    """ICE-Server für RTCPeerConnection. Ohne TURN_SECRET nur STUN."""
    if not settings.TURN_HOST:
        return []
    address = f"{settings.TURN_HOST}:{settings.TURN_PORT}"
    servers: list[dict] = [{"urls": [f"stun:{address}"]}]
    if settings.TURN_SECRET:
        username, credential = turn_credentials(settings.TURN_SECRET, name, settings.TURN_TTL_SECONDS)
        servers.append({
            # TCP für Netze, die UDP sperren
            "urls": [f"turn:{address}?transport=udp", f"turn:{address}?transport=tcp"],
            "username": username,
            "credential": credential,
        })
    return servers
