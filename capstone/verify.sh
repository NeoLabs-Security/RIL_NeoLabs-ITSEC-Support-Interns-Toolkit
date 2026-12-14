#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")"
systemctl is-active --quiet neolabs-portal
sudo -n curl -fsS --cacert /var/lib/neolabs-portal/tls.crt https://localhost:8443/login >/dev/null
(cd /opt/neolabs-portal && sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B -m unittest -v test_portal test_health test_provision)
echo "ITOPS PHASE 4 LOCAL CHECKS PASS. Remote snapshots require mentor import."
