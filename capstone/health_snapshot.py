#!/usr/bin/env python3
import json, shutil, subprocess, sys
from datetime import datetime, timezone
if len(sys.argv)!=2 or sys.argv[1]!="itops": sys.exit("Usage: health_snapshot.py itops")
d=shutil.disk_usage("/")
mem={}
with open("/proc/meminfo") as f:
    for line in f:
        k,v=line.split(":",1)
        if k in ("MemTotal","MemAvailable"): mem[k]=int(v.split()[0])
print(json.dumps({"role":"itops","observed_at":datetime.now(timezone.utc).isoformat(),"disk_free_gib":round(d.free/2**30,2),"memory_available_mib":round(mem["MemAvailable"]/1024),"memory_total_mib":round(mem["MemTotal"]/1024),"services":{"neolabs-portal":subprocess.run(["systemctl","is-active","--quiet","neolabs-portal"],timeout=5).returncode==0}}))
