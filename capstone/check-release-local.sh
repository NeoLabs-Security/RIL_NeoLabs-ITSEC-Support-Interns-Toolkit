#!/usr/bin/env bash
set -Eeuo pipefail
# Mentor-local read-only readiness checks; no credential values or case evidence printed.
sudo -n true
for unit in neolabs-portal neolabs-enrollment neolabs-cert-ssh neolabs-health-ingest neolabs-health-report.timer; do
  systemctl is-active --quiet "$unit" || { echo "NOT READY: $unit"; exit 1; }
  echo "ACTIVE: $unit"
done
sudo -n -u neolabs-portal /opt/neolabs-portal/venv/bin/python -B - <<'PY'
import sys,sqlite3
sys.path.insert(0,"/opt/neolabs-portal")
from health import load
p="/var/lib/neolabs-portal/portal.sqlite"
with sqlite3.connect("file:"+p+"?mode=ro",uri=True) as db:
    roles=dict(db.execute("SELECT role,count(*) FROM users WHERE enabled=1 GROUP BY role"))
    for role,n in (("soc",13),("red",4),("itops",1),("mentor",1)):
        count=roles.get(role,0)
        print(f"Enabled {role}: {count}; minimum expected {n}")
        if count<n: sys.exit("NOT READY: missing role accounts")
    print("Case counts:",dict(db.execute("SELECT state,count(*) FROM cases GROUP BY state")))
    print("Published synthetic handoffs:",db.execute("SELECT count(*) FROM handoffs WHERE published_at IS NOT NULL").fetchone()[0])
bad=False
for h in load(p):
    print("Health:",h["role"],h["status"],"age_seconds:",h.get("age_seconds"))
    if h["status"] not in ("healthy","offline workspace"): bad=True
if bad: sys.exit("NOT READY: stale, unknown or degraded observation")
print("LOCAL READINESS PASS — not proof of student permissions, actual rehearsal, application recovery or credential delivery.")
PY
