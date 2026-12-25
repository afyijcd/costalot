#!/usr/bin/env bash
# Laat een andere machine (bijvoorbeeld de Proxmox-host met de NAS) elke nacht een reservekopie ophalen.
# Uitvoeren als root op DIE machine:  bash nas-setup.sh <adres van de server> <map voor de kopieën>
# De sleutel die dit maakt, kan op de server alleen de reservekopie opvragen en verder niets.
set -euo pipefail
host="${1:-}"; dir="${2:-}"
[ "$(id -u)" = 0 ] || { echo "Voer dit uit als root."; exit 1; }
[[ "$host" =~ ^[A-Za-z0-9.-]+$ && "$dir" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "Gebruik: nas-setup.sh <server> <map>"; exit 1; }
[ -d "$(dirname "$dir")" ] || { echo "$(dirname "$dir") bestaat niet op deze machine ($(hostname))."; exit 1; }
key=/root/.ssh/costalot_backup
job=/usr/local/bin/costalot-nas-copy

mkdir -p "$dir" /root/.ssh
chmod 700 "$dir" /root/.ssh
[ -f "$key" ] || ssh-keygen -q -t ed25519 -N '' -C costalot-backup -f "$key"

cat > "$job" <<EOF
#!/usr/bin/env bash
# Haalt de reservekopie van Costalot op en bewaart de nieuwste 10. Gemaakt door deploy/nas-setup.sh.
set -euo pipefail
umask 077
cd "$dir"
trap 'rm -f .nieuw.tar.gz' EXIT
fout() { echo "\$(date '+%F %T') FOUT: \$1" | tee -a backup.log >&2; exit 1; }
ssh -T -o BatchMode=yes -o ConnectTimeout=20 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -i $key root@$host > .nieuw.tar.gz || fout "ophalen lukte niet"
inhoud="\$(tar -tzf .nieuw.tar.gz 2>/dev/null)" || fout "de kopie is beschadigd"
grep -qx backup.db <<<"\$inhoud" || fout "de database zit niet in de kopie"
naam="costalot-\$(date +%F).tar.gz"
mv .nieuw.tar.gz "\$naam"
ls -1 costalot-????-??-??.tar.gz | sort -r | tail -n +11 | xargs -r rm -f --
echo "\$(date '+%F %T') ok \$naam (\$(du -h "\$naam" | cut -f1))" | tee -a backup.log
EOF
chmod 755 "$job"
echo "50 3 * * * root $job >/dev/null 2>&1" > /etc/cron.d/costalot-nas-copy

echo
echo "Deze machine is klaar. Plak nu dit op de server $host zelf, als root:"
echo
echo "cd /opt/costalot && git pull -q && printf '\\n%s\\n' 'restrict,command=\"bash /opt/costalot/deploy/backup.sh --stdout\" $(cat "$key.pub")' >> /root/.ssh/authorized_keys && echo GELUKT"
echo
echo "Staat daar GELUKT, typ dan hier:  costalot-nas-copy"
