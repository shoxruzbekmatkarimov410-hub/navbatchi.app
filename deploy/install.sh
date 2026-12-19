#!/usr/bin/env bash
# Navbatchi: klinika serveriga o'rnatish (Ubuntu Server 24.04).
# DIQQAT: bu skript hali SINALMAGAN. Avval test kompyuterda sinab ko'ring, keyin klinikada ishlating.
# Ishlatish:  sudo STAFF_NET=192.168.10.0/24 ./deploy/install.sh
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "sudo bilan ishga tushiring"; exit 1; }

SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/navbatchi
STAFF_NET="${STAFF_NET:-192.168.10.0/24}"   # xodimlar tarmog'i (resepshn, shifokor, egasi shu yerdan kiradi)

apt-get update
apt-get install -y python3 python3-venv sqlite3 caddy ufw

id navbatchi >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin navbatchi
mkdir -p "$APP" /var/backups/navbatchi
cp "$SRC/main.py" "$SRC/core.py" "$SRC/requirements.txt" "$APP/"
[ -d "$SRC/web" ] && cp -r "$SRC/web" "$APP/"          # sahifalar tayyor bo'lganda shu papkaga qo'yiladi

python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -r "$APP/requirements.txt"
chown -R navbatchi:navbatchi "$APP" /var/backups/navbatchi
chmod 700 "$APP"

install -m 644 "$SRC/deploy/navbatchi.service" /etc/systemd/system/navbatchi.service
sed "s#192.168.10.0/24#$STAFF_NET#g" "$SRC/deploy/Caddyfile" > /etc/caddy/Caddyfile
install -m 755 "$SRC/deploy/backup.sh" /usr/local/bin/navbatchi-backup
echo "0 2 * * * navbatchi /usr/local/bin/navbatchi-backup" > /etc/cron.d/navbatchi-backup

# Xavfsizlik devori: SSH faqat xodimlar tarmog'idan, sayt hammaga (Caddy o'zi sahifalarni cheklaydi)
ufw allow from "$STAFF_NET" to any port 22 proto tcp
ufw allow 80/tcp
ufw --force enable

systemctl daemon-reload
systemctl enable --now navbatchi
systemctl restart caddy

sleep 4
echo
echo "=== BIRINCHI PAROLLAR (saqlab qo'ying, qayta ko'rsatilmaydi) ==="
journalctl -u navbatchi --no-pager | grep "BIRINCHI" || echo "Parollar chiqmadi: journalctl -u navbatchi bilan tekshiring"
echo "Tayyor. Xodimlar tarmog'idan http://<server-IP>/ ni oching."
