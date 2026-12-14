#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
trap 'echo "FAILED at line $LINENO; inspect the preceding error before retrying." >&2' ERR
cd "$(dirname "$0")"
if [ "$(id -u)" = 0 ]; then echo "Run as the mentor SSH user, not root." >&2; exit 1; fi
. /etc/os-release
if [ "$ID" != ubuntu ] || [ "$(uname -m)" != x86_64 ]; then echo "Expected Ubuntu x86_64." >&2; exit 1; fi

if ! sudo -n true 2>/dev/null; then
  echo "Deployment requires existing passwordless sudo for the mentor SSH user; no password will be requested." >&2
  exit 1
fi
sudo -n apt-get update
sudo -n apt-get install -y python3 python3-venv openssl curl
if ! id neolabs-portal >/dev/null 2>&1; then
  sudo -n useradd --system --home-dir /var/lib/neolabs-portal --shell /usr/sbin/nologin neolabs-portal
fi
sudo -n install -d -o root -g root -m 0755 /opt/neolabs-portal
sudo -n install -d -o neolabs-portal -g neolabs-portal -m 0700 /var/lib/neolabs-portal
sudo -n install -d -o root -g root -m 0700 /etc/neolabs-portal
for f in portal.py manage.py test_portal.py requirements.txt health.py test_health.py import_health.py provision.py test_provision.py accept-rehearsal.py test_rehearsal.py workflow_extension.py test_workflow_extension.py live_requests.py test_live_requests.py; do sudo -n install -o root -g root -m 0644 "$f" "/opt/neolabs-portal/$f"; done
sudo -n python3 -m venv /opt/neolabs-portal/venv
sudo -n /opt/neolabs-portal/venv/bin/python -m pip install -r /opt/neolabs-portal/requirements.txt
(cd /opt/neolabs-portal && sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B -m unittest -v test_portal test_health test_provision test_rehearsal test_workflow_extension test_live_requests)
if ! sudo -n test -f /etc/neolabs-portal/portal.env; then
  secret=$(openssl rand -hex 48)
  printf 'CAPSTONE_SECRET=%s\nCAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite\n' "$secret" | sudo -n tee /etc/neolabs-portal/portal.env >/dev/null
  unset secret
fi
sudo -n chmod 600 /etc/neolabs-portal/portal.env
if ! sudo -n test -e /var/lib/neolabs-portal/tls.key && ! sudo -n test -e /var/lib/neolabs-portal/tls.crt; then
  sudo -n -u neolabs-portal openssl req -x509 -newkey rsa:3072 -nodes -days 90 -subj /CN=localhost -addext subjectAltName=DNS:localhost,IP:127.0.0.1 -keyout /var/lib/neolabs-portal/tls.key -out /var/lib/neolabs-portal/tls.crt
fi
sudo -n chmod 600 /var/lib/neolabs-portal/tls.key
sudo -n tee /etc/systemd/system/neolabs-portal.service >/dev/null <<'UNIT'
[Unit]
Description=NeoLabs incident coordination portal (mentor staging)
After=network.target
[Service]
Type=simple
User=neolabs-portal
Group=neolabs-portal
WorkingDirectory=/opt/neolabs-portal
EnvironmentFile=/etc/neolabs-portal/portal.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/neolabs-portal/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:8443 --certfile /var/lib/neolabs-portal/tls.crt --keyfile /var/lib/neolabs-portal/tls.key portal:create_app()
Restart=on-failure
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/neolabs-portal
[Install]
WantedBy=multi-user.target
UNIT
sudo -n systemctl daemon-reload
sudo -n systemctl enable neolabs-portal
sudo -n systemctl restart neolabs-portal
for i in $(seq 1 15); do
  if sudo -n curl -fsS --cacert /var/lib/neolabs-portal/tls.crt https://localhost:8443/login >/dev/null; then break; fi
  sleep 2
done
sudo -n curl -fsS --cacert /var/lib/neolabs-portal/tls.crt https://localhost:8443/login >/dev/null
sudo -n systemctl is-active --quiet neolabs-portal
echo "ITOPS STAGING PASS: tests and local TLS login endpoint."
echo "Create individual accounts with:"
echo 'sudo -n -u neolabs-portal env CAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite /opt/neolabs-portal/venv/bin/python /opt/neolabs-portal/manage.py create mentor-test mentor'
echo "Local TLS is self-signed; verify certificate before use. No public service or real response runner installed."
