# Keycloak für KITmunicator einrichten (Prod)

Admin-Konsole: **https://login.kit-it-koblenz.de** → oben links Realm **`kit`** wählen (nicht `master`).

> Auf die Adresse achten: `login.intern.…` ist die Dev-Umgebung. Dort nichts ändern.

## 1. Client `kitmunicator` (Web-App)

*Clients → Create client*

| Feld | Wert |
|---|---|
| Client type | OpenID Connect |
| Client ID | `kitmunicator` (genau so, das Backend prüft ihn) |
| Client authentication | **Off** (Public Client) |
| Authentication flow | nur **Standard flow** anhaken |
| PKCE (Code Challenge Method) | **S256** (in den Capability-Einstellungen oder unter *Advanced*) |
| Root URL / Home URL | `https://kitmunicator.kit-it-koblenz.de` |
| Valid redirect URIs | `https://kitmunicator.kit-it-koblenz.de/*` |
| Valid post logout redirect URIs | `https://kitmunicator.kit-it-koblenz.de` und `https://kitmunicator.kit-it-koblenz.de/*` |
| Web origins | `https://kitmunicator.kit-it-koblenz.de` |

**Mobile App** (erst nötig, wenn sie gegen Prod getestet wird): zusätzlich die Redirect-URI `de.kititkoblenz.kitmunicator://callback`.

## 2. Client `kitmunicator-service` (Verwaltung, liest die Nutzerliste)

*Clients → Create client*

| Feld | Wert |
|---|---|
| Client ID | `kitmunicator-service` |
| Client authentication | **On** |
| Authentication flow | nur **Service accounts roles** anhaken |
| Redirect URIs / Web origins | leer |

Danach:

1. Tab *Service accounts roles → Assign role* → nach **Client-Rollen** filtern → von `realm-management` nur **`view-users`** und **`query-users`** zuweisen
2. Tab *Credentials* → *Client secret* kopieren und **direkt in Vaultwarden** speichern (nicht in Chat, Notizen oder Git)

## 3. Realm-Rolle `telephony_admin`

1. *Realm roles → Create role* → Name `telephony_admin` (falls sie schon existiert: weiter)
2. *Users* → deinen Benutzer → *Role mapping → Assign role* → `telephony_admin`

Nach der Zuweisung in der App neu anmelden, sonst fehlt die Rolle im Token.

## 4. Werte für die `.env` auf dem Server

```ini
KEYCLOAK_URL=https://login.kit-it-koblenz.de
KEYCLOAK_ISSUER=https://login.kit-it-koblenz.de
KEYCLOAK_REALM=kit
KEYCLOAK_CLIENT_ID=kitmunicator
KEYCLOAK_ADMIN_CLIENT_ID=kitmunicator-service
KEYCLOAK_ADMIN_CLIENT_SECRET=<aus Vaultwarden>
CORS_ORIGINS=["https://kitmunicator.kit-it-koblenz.de"]
```

Die passenden `VITE_KEYCLOAK_*` stehen in `.env.example` und gehören in die `.env.prod` zum Bauen.

## 5. Prüfen

**Web-Client** – diese Adresse im Browser öffnen. Richtig ist das **Login-Formular** (oder, falls du schon angemeldet bist, eine Weiterleitung zur App, die vor dem Deployment noch nicht lädt). `Client not found` oder `Invalid parameter: redirect_uri` bedeutet: Schritt 1 prüfen.

```
https://login.kit-it-koblenz.de/realms/kit/protocol/openid-connect/auth?client_id=kitmunicator&redirect_uri=https%3A%2F%2Fkitmunicator.kit-it-koblenz.de%2F&response_type=code&scope=openid&code_challenge=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA&code_challenge_method=S256
```

**Service-Client** – in der Shell (bash oder zsh, braucht `curl` und `jq`). Das Secret wird verdeckt abgefragt und landet nicht in der History. Ausgegeben wird nur die Anzahl der Benutzer.

```sh
printf 'Client Secret: '; read -rs SECRET; echo
KC=https://login.kit-it-koblenz.de
TOKEN=$(printf 'grant_type=client_credentials&client_id=kitmunicator-service&client_secret=%s' "$SECRET" \
  | curl -s -d @- "$KC/realms/kit/protocol/openid-connect/token" | jq -r .access_token)
printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" \
  | curl -s -K - "$KC/admin/realms/kit/users/count"; echo
unset SECRET TOKEN
```

Eine Zahl bedeutet: alles richtig. `HTTP 401` oder `invalid_client`/`null` deutet auf ein falsches Secret hin, `403` auf fehlende Rollen aus Schritt 2.
