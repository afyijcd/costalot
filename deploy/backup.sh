#!/usr/bin/env bash
# Reservekopie van database en foto's.
#   bash deploy/backup.sh            naar BACKUP_DIR uit .env; de nieuwste 10 blijven staan
#   bash deploy/backup.sh --stdout   naar de uitvoer, voor een andere machine die hem ophaalt (nas-setup.sh)
# Terugzetten: stop de app, pak het bestand uit in data/ en hernoem backup.db naar costalot.db.
set -euo pipefail
cd "$(dirname "$0")/.."
dir="$(sed -n 's/^BACKUP_DIR=//p' .env)"
[ "${1:-}" = --stdout ] || [ -n "$dir" ] || { echo "BACKUP_DIR staat niet in .env" >&2; exit 1; }
trap 'rm -f data/backup.db' EXIT
docker compose exec -T app python - >&2 <<'PY'
import os, sqlite3
path = "/data/backup.db"
if os.path.exists(path):
    os.remove(path)
src, dst = sqlite3.connect("/data/costalot.db"), sqlite3.connect(path)
with dst:
    src.backup(dst)
dst.close()
PY
if [ "${1:-}" = --stdout ]; then
  tar -C data -czf - backup.db photos
  exit
fi
mkdir -p "$dir"
out="$dir/costalot-$(date +%F).tar.gz"
(umask 077; tar -C data -czf "$out.tmp" backup.db photos)
mv "$out.tmp" "$out"
ls -1 "$dir"/costalot-????-??-??.tar.gz | sort -r | tail -n +11 | xargs -r rm -f --
