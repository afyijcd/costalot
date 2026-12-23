#!/usr/bin/env bash
# Zet Costalot op een server met Docker en maakt hem met Tailscale Funnel bereikbaar.
# Kan gerust nog een keer: gegevens, code en adres blijven staan.
#   bash deploy/install.sh
# Met dagelijkse reservekopie:  BACKUP_DIR=/pad/naar/map bash deploy/install.sh
set -euo pipefail
cd "$(dirname "$0")/.."
BACKUP_TO="${BACKUP_DIR:-}"

[ "$(id -u)" = 0 ] || { echo "Voer dit uit als root (sudo)."; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Docker met 'docker compose' ontbreekt op deze server."; exit 1; }

if [ ! -f .env ]; then
  (umask 077; cp .env.example .env)
  code="$(LC_ALL=C tr -dc 'a-hjkmnp-z2-9' </dev/urandom 2>/dev/null | head -c 16 || true)"
  [ "${#code}" = 16 ] || { echo "Code maken mislukt."; rm -f .env; exit 1; }
  sed -i "s/^ADMIN_CODE=.*/ADMIN_CODE=${code:0:4}-${code:4:4}-${code:8:4}-${code:12:4}/" .env
fi
chmod 600 .env
mkdir -p data tailscale
chown -R 1000:1000 data
chmod 700 data tailscale

echo "== App bouwen en starten"
docker compose up -d --build

echo "== Even wachten tot de app draait"
port="${LOCAL_PORT:-8001}"
for i in $(seq 1 40); do
  curl -fsS "http://127.0.0.1:$port/api/health" >/dev/null 2>&1 && break
  [ "$i" = 40 ] && { echo "De app start niet:"; docker compose logs --tail 30 app; exit 1; }
  sleep 2
done

ts() { docker compose exec -T tailscale tailscale "$@"; }
echo "== Eigen adres bij Tailscale"
if ! ts status >/dev/null 2>&1; then
  echo "Open de link hieronder en log in met je eigen Tailscale-account. Daarna gaat dit vanzelf verder."
  ts up --hostname=costalot
fi
echo "== Funnel aanzetten. Vraagt Tailscale om toestemming, open dan de link die verschijnt."
ts funnel --bg 8000
host="$(ts status --json | docker compose exec -T app python -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')"

if [ -n "$BACKUP_TO" ]; then
  if [ -d "$(dirname "$BACKUP_TO")" ]; then
    sed -i "s|^BACKUP_DIR=.*|BACKUP_DIR=$BACKUP_TO|" .env
    echo "40 3 * * * root bash $PWD/deploy/backup.sh >/dev/null" > /etc/cron.d/costalot-backup
    bash deploy/backup.sh || echo "LET OP: de reservekopie lukte niet."
  else
    echo "LET OP: $(dirname "$BACKUP_TO") bestaat niet, er is geen reservekopie ingesteld."
  fi
fi

echo
echo "Costalot draait."
echo "  Adres:            https://$host"
echo "  Beheerderscode:   $(sed -n 's/^ADMIN_CODE=//p' .env)"
echo "Het adres kan de eerste keer een paar minuten nodig hebben voor het overal werkt."
