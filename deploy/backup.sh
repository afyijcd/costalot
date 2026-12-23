#!/usr/bin/env bash
# Dagelijkse reservekopie van database en foto's; de nieuwste 10 blijven staan.
# Terugzetten: stop de app, pak het bestand uit in data/ en hernoem backup.db naar costalot.db.
set -euo pipefail
cd "$(dirname "$0")/.."
dir="$(sed -n 's/^BACKUP_DIR=//p' .env)"
[ -n "$dir" ] || { echo "BACKUP_DIR staat niet in .env" >&2; exit 1; }
mkdir -p "$dir"
trap 'rm -f data/backup.db' EXIT
docker compose exec -T app python - <<'PY'
import os, sqlite3
path = "/data/backup.db"
if os.path.exists(path):
    os.remove(path)
src, dst = sqlite3.connect("/data/costalot.db"), sqlite3.connect(path)
with dst:
    src.backup(dst)
dst.close()
PY
out="$dir/costalot-$(date +%F).tar.gz"
(umask 077; tar -C data -czf "$out.tmp" backup.db photos)
mv "$out.tmp" "$out"
ls -1 "$dir"/costalot-????-??-??.tar.gz | sort -r | tail -n +11 | xargs -r rm -f --
