#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")"
[ "$#" = 3 ] || { echo "Usage: bash capstone/install-enrollment.sh PORTAL_PUBLIC_IPV4 SOC_PUBLIC_IPV4 /path/to/verified-soc-host-ed25519.pub" >&2; exit 2; }
sudo -n true
portal=$1; soc=$2; socpub=$(realpath -- "$3")
python3 - "$portal" "$soc" <<'PY'
import ipaddress,sys
for s in sys.argv[1:]:
    a=ipaddress.IPv4Address(s)
    if not a.is_global: raise SystemExit("Expected actual public IPv4 address")
PY
systemctl is-active --quiet neolabs-portal
test -f /opt/neolabs-portal/portal.py
test -f "$socpub"
sudo -n test -f /etc/ssh/ssh_host_ed25519_key.pub
state=/var/lib/neolabs-portal/enrollment
sudo -n install -d -o neolabs-portal -g neolabs-portal -m 0700 "$state"
for role in soc portal; do
  if ! sudo -n test -e "$state/$role"_ca; then
    sudo -n -u neolabs-portal ssh-keygen -q -t ed25519 -N '' -C "neolabs-$role-enrollment" -f "$state/$role"_ca
  fi
  sudo -n test -f "$state/$role"_ca.pub
done
if ! sudo -n test -e "$state/tls.key" && ! sudo -n test -e "$state/tls.crt"; then
  sudo -n -u neolabs-portal openssl req -x509 -newkey rsa:3072 -nodes -days 30 -subj "/CN=$portal" -addext "subjectAltName=IP:$portal" -keyout "$state/tls.key" -out "$state/tls.crt"
fi
sudo -n openssl x509 -in "$state/tls.crt" -noout -checkip "$portal"
sudo -n chmod 600 "$state/tls.key"
stage=$(mktemp -d); trap 'rm -rf "$stage"' EXIT
python3 - "$portal" "$soc" "$socpub" "$stage/config" <<'PY'
import json,sys,struct,base64
from pathlib import Path
def key(p):
    v=Path(p).read_text().split()
    if len(v)<2 or v[0]!="ssh-ed25519": raise SystemExit("Expected verified ed25519 host key")
    k=base64.b64decode(v[1],validate=True)
    if len(k)!=51 or k[:15]!=struct.pack(">I",11)+b"ssh-ed25519" or k[15:19]!=struct.pack(">I",32): raise SystemExit("Invalid host key")
    return " ".join(v[:2])
Path(sys.argv[4]).write_text(json.dumps({"portal":{"host":sys.argv[1],"host_key":key("/etc/ssh/ssh_host_ed25519_key.pub")},"soc":{"host":sys.argv[2],"host_key":key(sys.argv[3])}}))
PY
sudo -n install -o root -g neolabs-portal -m 0640 "$stage/config" /etc/neolabs-portal/enrollment.json
# Existing config directory is root-only; grant service group traversal, not listing.
sudo -n chgrp neolabs-portal /etc/neolabs-portal
sudo -n chmod 0710 /etc/neolabs-portal
sudo -n install -o root -g root -m 0644 enrollment.py /opt/neolabs-portal/enrollment.py
sudo -n tee /etc/systemd/system/neolabs-enrollment.service >/dev/null <<'UNIT'
[Unit]
Description=NeoLabs student certificate enrollment
After=network.target neolabs-portal.service
[Service]
Type=simple
User=neolabs-portal
Group=neolabs-portal
WorkingDirectory=/opt/neolabs-portal
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/neolabs-portal/venv/bin/gunicorn --workers 2 --bind 0.0.0.0:8444 --certfile /var/lib/neolabs-portal/enrollment/tls.crt --keyfile /var/lib/neolabs-portal/enrollment/tls.key enrollment:create_app()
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
sudo -n systemctl enable neolabs-enrollment
sudo -n systemctl restart neolabs-enrollment
for i in $(seq 1 15); do
  if sudo -n curl -fsS --noproxy '*' --cacert "$state/tls.crt" --resolve "$portal:8444:127.0.0.1" "https://$portal:8444/health"; then echo; break; fi
  sleep 2
done
sudo -n curl -fsS --noproxy '*' --cacert "$state/tls.crt" --resolve "$portal:8444:127.0.0.1" "https://$portal:8444/health" >/dev/null
mkdir -p "$HOME/.neolabs-capstone"; chmod 700 "$HOME/.neolabs-capstone"
for f in soc_ca.pub portal_ca.pub tls.crt; do
  sudo -n install -o "$(id -un)" -g "$(id -gn)" -m 0644 "$state/$f" "$HOME/.neolabs-capstone/$f"
done
echo "Enrollment health PASS. Public CA artifacts exported to ~/.neolabs-capstone. Keep all private keys server-side."
echo "Install certificate-only forwarding service on both hosts, configure restricted SGs, and test with non-admin identities before release."
