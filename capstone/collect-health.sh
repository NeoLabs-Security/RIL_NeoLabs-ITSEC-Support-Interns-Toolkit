#!/usr/bin/env bash
# Mentor workstation only: existing verified SSH aliases, no new keys on servers.
set -Eeuo pipefail
umask 077
[ "$#" = 4 ] || { echo "Usage: bash collect-health.sh VCC_ALIAS SOC_ALIAS RED_ALIAS ITOPS_ALIAS" >&2; exit 2; }
for host in "$@"; do [[ "$host" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$ ]] || exit 2; done
vcc=$1; soc=$2; red=$3; itops=$4
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ServerAliveInterval=10 -o ServerAliveCountMax=2)
collect() {
  local host=$1 role=$2 folder=$3
  ssh "${opts[@]}" "$host" "python3 ~/$folder/capstone/health_snapshot.py $role" > "$tmp/$role.json" || { rm -f "$tmp/$role.json"; return 1; }
}
failed=0
collect "$vcc" vcc capstone-vcc || failed=1
collect "$soc" soc capstone-soc || failed=1
collect "$red" red capstone-red || failed=1
collect "$itops" itops capstone-itops || failed=1
for role in vcc soc red itops; do
  if [ -s "$tmp/$role.json" ]; then
    if ! ssh "${opts[@]}" "$itops" 'sudo -n -u neolabs-portal env CAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite /opt/neolabs-portal/venv/bin/python /opt/neolabs-portal/import_health.py' < "$tmp/$role.json"; then failed=1; fi
  else
    echo "$role snapshot unavailable; existing observation will age to stale" >&2; failed=1
  fi
done
exit "$failed"
