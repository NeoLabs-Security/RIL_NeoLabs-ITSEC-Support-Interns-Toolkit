#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
if [ "$#" != 2 ]; then echo "Usage: bash capstone/provision.sh /absolute/roster.csv BATCH_NAME" >&2; exit 2; fi
if [ "$(id -u)" = 0 ]; then echo "Run as mentor SSH user, not root" >&2; exit 1; fi
csv=$(realpath -- "$1")
[[ "$2" =~ ^[a-zA-Z0-9_-]{1,40}$ ]] || { echo "Invalid batch name" >&2; exit 2; }
cd "$(dirname "$0")"
sudo -n true
state="$HOME/.neolabs-capstone"
install -d -m 0700 "$state"
out="$state/portal-$2.json"
python3 make_roster.py "$csv" "$out"
# The trusted mentor shell opens the private file; the service user never gets the path.
sudo -n -u neolabs-portal env CAPSTONE_DB=/var/lib/neolabs-portal/portal.sqlite /opt/neolabs-portal/venv/bin/python -B /opt/neolabs-portal/provision.py < "$out"
echo "Private credential file: $out. Distribute each entry separately; never commit or share whole file."
