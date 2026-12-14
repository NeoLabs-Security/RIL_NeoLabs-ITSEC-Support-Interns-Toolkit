#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")"
sudo -n true
ip=10.20.34.210
hostname -I | tr ' ' '\n' | grep -Fxq "$ip" || { echo "Expected IT Operations private IP $ip"; exit 1; }
systemctl is-active --quiet neolabs-portal
state=/var/lib/neolabs-portal/health-ingest
sudo -n install -d -o neolabs-portal -g neolabs-portal -m 0700 "$state"
sudo -n -u neolabs-portal python3 - "$state" "$ip" <<'PY'
import json,os,secrets,sys
from pathlib import Path
p=Path(sys.argv[1])/"tokens.json"
if not p.exists():
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w") as f: json.dump({r:secrets.token_hex(32) for r in ("vcc","soc","red","itops")},f)
PY
if ! sudo -n test -e "$state/tls.crt" && ! sudo -n test -e "$state/tls.key"; then
 sudo -n -u neolabs-portal openssl req -x509 -newkey rsa:3072 -nodes -days 30 -subj "/CN=$ip" -addext "subjectAltName=IP:$ip" -keyout "$state/tls.key" -out "$state/tls.crt"
fi
sudo -n openssl x509 -in "$state/tls.crt" -noout -checkip "$ip"
sudo -n install -o root -g root -m 0644 health_ingest.py test_health_ingest.py /opt/neolabs-portal/
(cd /opt/neolabs-portal && sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B -m unittest -v test_health_ingest)
sudo -n tee /etc/systemd/system/neolabs-health-ingest.service >/dev/null <<'UNIT'
[Unit]
Description=NeoLabs private health ingestion
After=network-online.target
[Service]
User=neolabs-portal
Group=neolabs-portal
WorkingDirectory=/opt/neolabs-portal
ExecStart=/opt/neolabs-portal/venv/bin/gunicorn --workers 1 --bind 10.20.34.210:8445 --certfile /var/lib/neolabs-portal/health-ingest/tls.crt --keyfile /var/lib/neolabs-portal/health-ingest/tls.key health_ingest:create_app()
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
sudo -n systemctl enable neolabs-health-ingest
sudo -n systemctl restart neolabs-health-ingest
for i in $(seq 1 15); do
 code=$(sudo -n curl -s --noproxy '*' --cacert "$state/tls.crt" -X POST -o /dev/null -w '%{http_code}' "https://$ip:8445/snapshot/vcc" || true)
 [ "$code" = 401 ] && break
 sleep 1
done
[ "$code" = 401 ]
out="$HOME/.neolabs-capstone/health-reporters"
install -d -m 0700 "$out"
# Export separate role bundles; no private TLS key leaves IT Operations.
sudo -n python3 - "$state" "$out" "$(id -u)" "$(id -g)" "$ip" <<'PY'
import json,os,sys,tempfile
from pathlib import Path
state,out=map(Path,sys.argv[1:3]); uid,gid=map(int,sys.argv[3:5])
tokens=json.loads((state/"tokens.json").read_text())
for role,token in tokens.items():
    fd,tmp=tempfile.mkstemp(dir=out)
    with os.fdopen(fd,"w") as f:
        json.dump({"role":role,"token":token,"url":"https://"+sys.argv[5]+":8445","ca":(state/"tls.crt").read_text()},f)
        os.fchown(f.fileno(),uid,gid)
    os.replace(tmp,out/(role+".json"))
PY
echo "Private health ingest active; unauthenticated request denied. Role bundles stored in $out (private)."
