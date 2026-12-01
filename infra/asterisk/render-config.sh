#!/bin/sh
# Erzeugt /etc/asterisk aus /etc/asterisk-tpl (Repo, read-only eingehängt).
# Läuft beim Containerstart und bei "make asterisk-reload".
set -e

SRC=/etc/asterisk-tpl
DST=/etc/asterisk

: "${ASTERISK_DB_HOST:=central_postgres}" "${ASTERISK_DB_PORT:=5432}" "${ASTERISK_DB_NAME:=kitmunicator}"
export ASTERISK_DB_HOST ASTERISK_DB_PORT ASTERISK_DB_NAME

for var in ASTERISK_PUBLIC_IP ASTERISK_DB_USER ASTERISK_DB_PASSWORD ASTERISK_ARI_USER ASTERISK_ARI_SECRET; do
  eval "value=\${$var:-}"
  [ -n "$value" ] || { echo "[render-config] $var ist nicht gesetzt" >&2; exit 1; }
done

# Statische Dateien zuerst, damit erzeugte Dateien Vorrang haben (z. B. vor einer lokalen ari.conf)
cp "$SRC"/*.conf "$DST"/

# Nur die genannten Variablen ersetzen, alles andere bleibt unangetastet
render() {
  envsubst "$2" < "$SRC/$1.tmpl" > "$DST/$1"
}
render pjsip.conf     '${ASTERISK_PUBLIC_IP}'
render rtp.conf       ''
render res_pgsql.conf '${ASTERISK_DB_HOST} ${ASTERISK_DB_PORT} ${ASTERISK_DB_NAME} ${ASTERISK_DB_USER} ${ASTERISK_DB_PASSWORD}'
render ari.conf       '${ASTERISK_ARI_USER} ${ASTERISK_ARI_SECRET}'

# ICE: jede Container-Adresse als öffentliche Adresse ankündigen. Bei mehreren
# Docker-Netzen ist die Reihenfolge nicht festgelegt, deshalb alle eintragen.
for ip in ${ASTERISK_LOCAL_IP:-$(hostname -I)}; do
  case "$ip" in
    *:*) ;;  # IPv6 überspringen
    *) echo "$ip => $ASTERISK_PUBLIC_IP" >> "$DST/rtp.conf" ;;
  esac
done

chown asterisk:asterisk "$DST"/*.conf
# Enthalten Passwörter
chmod 600 "$DST/res_pgsql.conf" "$DST/ari.conf"
