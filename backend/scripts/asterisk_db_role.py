"""Legt die DB-Rolle für Asterisk Realtime an (nur Lesen auf die vier Views).

Idempotent, läuft nach "alembic upgrade head": Migrationen, die eine View neu
anlegen, verlieren deren Rechte.

    python -m scripts.asterisk_db_role   (ASTERISK_DB_USER, ASTERISK_DB_PASSWORD)
"""
import asyncio
import os
import sys

import asyncpg

from config import get_settings

VIEWS = ("ps_endpoints", "ps_auths", "ps_aors", "voicemail_users")


async def main() -> None:
    role = os.environ.get("ASTERISK_DB_USER", "")
    password = os.environ.get("ASTERISK_DB_PASSWORD", "")
    if not role or not password:
        sys.exit("ASTERISK_DB_USER und ASTERISK_DB_PASSWORD müssen gesetzt sein")

    conn = await asyncpg.connect(get_settings().DATABASE_URL)
    try:
        if role == await conn.fetchval("SELECT current_user"):
            sys.exit("ASTERISK_DB_USER darf nicht der Datenbank-Besitzer sein")

        async with conn.transaction():
            exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role)
            # Rollen-DDL kennt keine Parameter, format() quotet Name (%I) und Passwort (%L)
            verb = "ALTER" if exists else "CREATE"
            await conn.execute(await conn.fetchval(
                f"SELECT format('{verb} ROLE %I LOGIN PASSWORD %L', $1::text, $2::text)", role, password,
            ))
            ident = await conn.fetchval("SELECT quote_ident($1)", role)
            await conn.execute(f"GRANT USAGE ON SCHEMA public TO {ident}")
            await conn.execute(f"GRANT SELECT ON {', '.join(VIEWS)} TO {ident}")
    finally:
        await conn.close()
    print(f"Asterisk-DB-Rolle '{role}' bereit (SELECT auf {', '.join(VIEWS)})")


if __name__ == "__main__":
    asyncio.run(main())
