#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")"
sudo -n true
test -f /opt/neolabs-portal/portal.py
sudo -n test -f /etc/neolabs-portal/portal.env
systemctl is-active --quiet neolabs-portal
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"
for f in portal.py manage.py test_portal.py health.py test_health.py import_health.py provision.py test_provision.py accept-rehearsal.py test_rehearsal.py workflow_extension.py test_workflow_extension.py live_requests.py test_live_requests.py; do install -m 0644 "$f" "$stage/$f"; done
(cd "$stage" && sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B -m unittest -v test_portal test_health test_provision test_rehearsal test_workflow_extension test_live_requests)
# Preserve existing database, secrets, TLS certificates and service configuration.
for f in portal.py manage.py test_portal.py health.py test_health.py import_health.py provision.py test_provision.py accept-rehearsal.py test_rehearsal.py workflow_extension.py test_workflow_extension.py live_requests.py test_live_requests.py; do sudo -n install -o root -g root -m 0644 "$stage/$f" "/opt/neolabs-portal/$f"; done
sudo -n systemctl restart neolabs-portal
for i in $(seq 1 15); do
  if sudo -n curl -fsS --cacert /var/lib/neolabs-portal/tls.crt https://localhost:8443/login >/dev/null 2>&1; then break; fi
  sleep 2
done
python3 health_snapshot.py itops | sudo -n -u neolabs-portal env CAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite /opt/neolabs-portal/venv/bin/python /opt/neolabs-portal/import_health.py
bash verify.sh
