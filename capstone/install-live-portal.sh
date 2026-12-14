#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")"
sudo -n true
systemctl is-active --quiet neolabs-portal
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
files=(portal.py manage.py test_portal.py health.py test_health.py import_health.py provision.py test_provision.py accept-rehearsal.py test_rehearsal.py workflow_extension.py test_workflow_extension.py live_requests.py test_live_requests.py)
for f in "${files[@]}"; do install -m 0644 "$f" "$stage/$f"; done
(cd "$stage" && sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B -m unittest -v test_portal test_health test_provision test_rehearsal test_workflow_extension test_live_requests)
backup=$(sudo -n mktemp -d /opt/neolabs-portal/live-backup.XXXXXXXX)
sudo -n cp -a /opt/neolabs-portal/portal.py "$backup/portal.py"
if sudo -n test -f /opt/neolabs-portal/live_requests.py; then sudo -n cp -a /opt/neolabs-portal/live_requests.py "$backup/live_requests.py"; fi
sudo -n install -o root -g root -m 0644 "$stage/live_requests.py" /opt/neolabs-portal/live_requests.py
sudo -n install -o root -g root -m 0644 "$stage/portal.py" /opt/neolabs-portal/portal.py
ok=0
if sudo -n systemctl restart neolabs-portal; then
 for i in $(seq 1 15); do
  if sudo -n curl -fsS --cacert /var/lib/neolabs-portal/tls.crt https://localhost:8443/login >/dev/null 2>&1; then ok=1;break;fi
  sleep 2
 done
fi
if [ "$ok" != 1 ]; then
 sudo -n cp -a "$backup/portal.py" /opt/neolabs-portal/portal.py
 if sudo -n test -f "$backup/live_requests.py"; then sudo -n cp -a "$backup/live_requests.py" /opt/neolabs-portal/live_requests.py;fi
 sudo -n systemctl restart neolabs-portal
 echo "Live portal update failed; previous portal restored. Additive table retained." >&2;exit 1
fi
echo "Live request interface ready for mentor-led acceptance; existing accounts preserved."
