# KITmunicator

Internes SIP/WebRTC-Kommunikationssystem für K.I.T. Solutions.

## Stack

- **Backend:** FastAPI + PostgreSQL + Alembic (async SQLAlchemy), Python 3.12
- **Frontend:** Vue 3 (Composition API), SIP.js 0.21.x, Vite dev server (Prod: nginx)
- **UI:** Tailwind 3 + lucide-vue-next. Theme-Farben als CSS-Variablen (`--c-*`) in `frontend/src/assets/global.css`, Hell/Dunkel über `.dark` auf `<html>`. Schriften lokal via `@fontsource` (kein Google Fonts)
- **Telefonie:** Asterisk 20.x, PJSIP WebRTC, ARI via App `kitmunicator`. SIP-WebSocket läuft über den Asterisk-HTTP-Server (**Port 8088, `/ws`**)
- **Auth:** Keycloak SSO, Realm `kit`, Client `kitmunicator`
- Frontend ruft das Backend relativ unter `/api/…` auf (Dev: Vite-Proxy, Prod: Traefik mit StripPrefix)

## Umgebungen

- **Dev:** Stack auf cisco (Homelab), `docker-compose.dev.yml`, DB in `central_postgres`, Caddy → `kitmunicator.intern.phudevelopement.xyz` (`api.…`, `sip.…`)
- **Prod:** noch nicht deployed. Ziel ist file-01 mit vorhandenem Traefik und coturn (`docker-compose.yml`, eigene Postgres)
- Befehle: `make help`. Nach Änderungen an `infra/asterisk/Dockerfile` oder den Skripten: `make dev-up` (neu bauen), reine Konfiguration: `make asterisk-reload`
- Keycloak-Einrichtung für Prod (Clients, Rolle): `docs/keycloak-prod-setup.md`
- Prod-Images: `make prod-build` (Werte aus `.env.prod`) und `make prod-ship HOST=…`, auf dem Server `make prod-up`

## Datenbank

- Schema **nur** über Alembic (kein `create_all`). `0000` ist das Basisschema, aktueller Stand: Migration 0008
- `backend/alembic/versions/` muss im Docker-Image bleiben (nicht in `.dockerignore`)
- Prod legt die lesende Asterisk-DB-Rolle bei jedem Start an (`backend/scripts/asterisk_db_role.py`). Neue Realtime-Views dort eintragen

## Asterisk

- `/etc/asterisk` erzeugt `infra/asterisk/render-config.sh`: statische `*.conf`, dazu `pjsip.conf`, `rtp.conf`, `res_pgsql.conf`, `ari.conf` aus `*.tmpl` und Umgebungsvariablen
- Auf Port 8088 liegen SIP-WebSocket **und** ARI: nach außen nur `/ws` weiterleiten
- RTP: UDP 10000–10059 (Docker startet je Port zwei Hilfsprozesse, deshalb klein halten). ICE-Adresse über `[ice_host_candidates]` und `ASTERISK_PUBLIC_IP`
- **Verbose höchstens 2** (`asterisk.conf`, kein `-v` im CMD): ab 3 landen Dialplan-Zeilen samt `ASTERISK_INTERNAL_SECRET` im Log. Debuggen mit `make asterisk-shell`, Ausgabe nicht ungeprüft weitergeben
- Dialplan → Backend (`/telephony/internal/*`, Push-Webhook) nur mit Header `X-Internal-Secret`; ohne `ASTERISK_INTERNAL_SECRET` lehnt das Backend ab
- Ausgehende Anrufe sind gesperrt, es gibt keinen Trunk (#3, geplant easybell). Vor dem Freischalten braucht es eine Freigabeliste für Ziele
- `sipgate` steckt noch im ARI-Consumer (`_TRUNK_PREFIX`), in Kommentaren und in der Verwaltung

## Asterisk Realtime

- Interne User/Mailboxen kommen **nicht** aus `pjsip.conf`/`voicemail.conf`, sondern aus Views auf `sip_accounts` (Migration 0006): `ps_endpoints`, `ps_auths` (md5_cred, kein Klartext), `ps_aors`, `voicemail_users`. Asterisk liest per `res_config_pgsql` (`sorcery.conf`, `extconfig.conf`, `res_pgsql.conf.tmpl`)
- Neuer User / sperren = DB-Update, wirkt sofort. Kein ARI-Endpoint-Anlegen mehr
- Realtime kennt keine Templates: Endpoint-Optionen stehen in der View `ps_endpoints` (Änderung = neue Migration)
- Durchwahlen: Personen 10xx, Sammelrufgruppen 20xx (`ring_groups`, Dialplan `_20XX` holt Dial-String von `/telephony/internal/group/{ext}`), eingehend vom Trunk → `/telephony/internal/inbound/{did}`
- Verwaltung: Web-App `/admin` (Rolle `telephony_admin`), Backend `backend/admin/`. Keycloak-Nutzerliste über Service-Client `KEYCLOAK_ADMIN_CLIENT_ID/SECRET` (realm-management: view-users, query-users)

## STUN/TURN

- coturn mit `use-auth-secret`. `GET /telephony/ice-servers` erzeugt zeitlich begrenzte Zugangsdaten aus `TURN_SECRET` (`backend/telephony/turn.py`); im Frontend stehen keine
- Dev-coturn läuft im **Host-Netz**: im Bridge-Netz lehnt er Gegenstellen unter der eigenen IP ab (`403 Forbidden IP`), dort ist Asterisk erreichbar
- Relay testen: `localStorage` `kitmunicator.forceRelay` = `1`, neu laden. Nachweis im coturn-Log: `peer usage`
- Die mobile App nutzt nur STUN

## Features

- Presence ↔ Asterisk Sync via ARI WebSocket (ChannelCreated/StateChange/Destroyed)
- CDR-System: CallRecord bei ChannelDestroyed, caller_name + callee_name aus SipAccount-Lookup
- Voicemail (deutsche Sounds aus `asterisk-prompt-de`), eigene Ansagen
- Voicemail im Web: Backend liest den Asterisk-Spool (Volume `asterisk_voicemail*`, im Backend read-only) und gleicht ihn bei `GET /telephony/voicemail` mit der DB ab (`telephony/voicemail_store.py`, Schlüssel `msg_id`). Kein Webhook mehr
- Automatisches SIP-Onboarding via n8n-Workflow, Offboarding-Workflow (`n8n-offboarding-workflow.json`)

## Bekannte Probleme und offene Punkte

Offene Punkte stehen als GitHub-Issues (`gh issue list`). Das Repo ist **öffentlich**: Sicherheitsthemen nicht als Issue anlegen.

- ARI-Reconnect verwirft laufende Anrufe → CDR-Verlust (#5)
- `cdr_csv` meldet fehlendes `Master.csv`, ohne Folgen für das eigene CDR-System (#8)

## K.I.T.-Umfeld

- Team-Chat: **Nextcloud Talk** auf file-01 (cloud.kit-it-koblenz.de) mit Keycloak SSO. Mattermost wird nicht mehr genutzt
- Netbird Zero Trust deployed (netbird.kit-it-koblenz.de), alle 5 Server im 100.99.0.0/16 Netz

## Branding

```css
--kit-navy:   #0A1628
--kit-cyan:   #06B6D4   /* KIT-Schriftzug */
--kit-orange: #FF6B35   /* Akzent */
--kit-blue:   #3B82F6
```

Produktname immer zweifarbig: `<span class="brand-kit">KIT</span><span class="brand-munic">municator</span>`
Nie als plain text. Klassen in `frontend/src/assets/global.css`.

## Netbird (Stand 2026-07-20)

`AUTH_REDIRECT_URI=/callback` (NICHT `/` — führt zu `storage[oidc.login] is empty` Bug)
