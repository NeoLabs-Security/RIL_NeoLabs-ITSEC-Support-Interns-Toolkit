"""Validated, mentor-imported infrastructure snapshots. No remote access."""
import json, math, os, tempfile
from datetime import datetime, timezone
from pathlib import Path

EXPECTED={"vcc":{"auditd","wazuh-agent","docker"},"soc":{"wazuh-manager","wazuh-indexer","wazuh-dashboard","filebeat"},"itops":{"neolabs-portal"},"red":set()}
def validate(raw):
    if not isinstance(raw,dict) or set(raw)!={"role","observed_at","disk_free_gib","memory_available_mib","memory_total_mib","services"}: raise ValueError("Invalid snapshot schema")
    role=raw["role"]
    if not isinstance(role,str) or role not in EXPECTED: raise ValueError("Invalid role")
    services=raw["services"]
    if not isinstance(services,dict) or set(services)!=EXPECTED[role] or any(type(v) is not bool for v in services.values()): raise ValueError("Invalid services")
    for k in ("disk_free_gib","memory_available_mib","memory_total_mib"):
        if type(raw[k]) not in (int,float) or not math.isfinite(raw[k]) or not 0<=raw[k]<=10**9: raise ValueError("Invalid metric")
    if raw["memory_available_mib"]>raw["memory_total_mib"]: raise ValueError("Invalid memory")
    stamp=datetime.fromisoformat(raw["observed_at"])
    if stamp.tzinfo is None or (stamp-datetime.now(timezone.utc)).total_seconds()>120: raise ValueError("Invalid snapshot time")
    return raw
def load(path):
    rows=[]
    for role in EXPECTED:
        p=Path(path).parent/"health"/(role+".json")
        try:
            if p.stat().st_size>16384: raise ValueError("Oversized snapshot")
            r=validate(json.loads(p.read_text()))
            if r["role"]!=role: raise ValueError("Role mismatch")
            age=max(0,int((datetime.now(timezone.utc)-datetime.fromisoformat(r["observed_at"])).total_seconds()))
            rows.append(dict(r,age_seconds=age,status="stale" if age>900 else ("offline workspace" if role=="red" else ("healthy" if all(r["services"].values()) else "degraded"))))
        except (OSError,ValueError,TypeError,OverflowError): rows.append({"role":role,"status":"unknown"})
    return rows
def store(path,raw):
    r=validate(raw)
    dest=Path(path).parent/"health"
    dest.mkdir(mode=0o700,exist_ok=True)
    p=dest/(r["role"]+".json")
    if p.exists():
        old=validate(json.loads(p.read_text()))
        if datetime.fromisoformat(r["observed_at"])<datetime.fromisoformat(old["observed_at"]): raise ValueError("Refusing older snapshot")
    fd,tmp=tempfile.mkstemp(dir=dest)
    try:
        with os.fdopen(fd,"w") as f: json.dump(r,f)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
