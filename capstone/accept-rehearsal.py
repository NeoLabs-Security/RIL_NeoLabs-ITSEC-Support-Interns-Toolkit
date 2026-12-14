#!/usr/bin/env python3
"""Read-only verification of a real, mentor-recorded cross-team rehearsal."""
import argparse,json,re,sqlite3,sys,uuid
from datetime import datetime
from pathlib import Path
STATES=("open","triaged","approved","contained","recovered","verified","closed")
ROLES=("soc","itops","mentor","itops","itops","soc","itops")
ID=re.compile(r"[0-9]+\.[0-9]+")
REF=re.compile(r"(?<![A-Za-z0-9_])alert:([0-9]+\.[0-9]+)(?![0-9.])")
PROBE=re.compile(r"phase6-check-[0-9]{8}T[0-9]{6}Z-[0-9]+\.txt")
def stamp(s):
    t=datetime.fromisoformat(s)
    if t.tzinfo is None: raise ValueError("Timestamp must include timezone")
    return t
def check(path,cid,manifest):
    if str(uuid.UUID(cid))!=cid: raise ValueError("Invalid case ID")
    if not isinstance(manifest,dict) or set(manifest)!={"schema","alerts"} or manifest["schema"]!="neolabs-rehearsal-v1": raise ValueError("Invalid manifest")
    alerts=manifest["alerts"]
    if not isinstance(alerts,list) or not 2<=len(alerts)<=10: raise ValueError("Invalid alert count")
    evidence={}
    for a in alerts:
        if set(a)!={"alert_id","agent_id","agent_name","rule_id","event","artifact","timestamp"} or not ID.fullmatch(a["alert_id"]) or a["alert_id"] in evidence or a["agent_id"]!="001" or a["agent_name"]!="neolabs-capstone-vcc" or not PROBE.fullmatch(a["artifact"]) or {"550":"modified","553":"deleted","554":"added"}.get(a["rule_id"])!=a["event"]: raise ValueError("Invalid native alert reference")
        stamp(a["timestamp"]); evidence[a["alert_id"]]=a
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    try:
        case=db.execute("SELECT state FROM cases WHERE id=?",(cid,)).fetchone()
        rows=db.execute("SELECT h.state,h.actor,h.at,h.evidence,u.role FROM history h LEFT JOIN users u ON h.actor=u.username WHERE h.case_id=? ORDER BY h.seq",(cid,)).fetchall()
    finally: db.close()
    if not case or case["state"]!="closed" or tuple(r["state"] for r in rows)!=STATES or tuple(r["role"] for r in rows)!=ROLES: raise ValueError("Incomplete or invalid case lifecycle")
    times=[stamp(r["at"]) for r in rows]
    if times!=sorted(times) or any(not r["evidence"].strip() for r in rows): raise ValueError("Missing or invalid history")
    if len({rows[i]["actor"] for i in (0,1,2)})!=3: raise ValueError("Distinct SOC, IT and mentor identities required")
    opened=set(REF.findall(rows[0]["evidence"]))
    verified=set(REF.findall(rows[5]["evidence"]))
    if not opened or not verified or opened & verified or not (opened|verified)<=evidence.keys(): raise ValueError("Open and verification need distinct exported alert:ID references")
    first=[evidence[x] for x in opened]; last=[evidence[x] for x in verified]
    if any(a["event"] not in ("added","modified") for a in first) or any(a["event"]!="deleted" for a in last): raise ValueError("Expected initial FIM creation/modification and recovery deletion")
    artifacts={a["artifact"] for a in first+last}
    if len(artifacts)!=1: raise ValueError("Evidence must concern one designated probe")
    if max(stamp(a["timestamp"]) for a in first)>times[0] or min(stamp(a["timestamp"]) for a in last)<times[2] or max(stamp(a["timestamp"]) for a in last)>times[5] or min(stamp(a["timestamp"]) for a in last)<=max(stamp(a["timestamp"]) for a in first): raise ValueError("Alert timestamps inconsistent with approval or case history")
    return {"case_id":cid,"status":"PASS","artifact":next(iter(artifacts)),"initial_alerts":sorted(opened),"recovery_alerts":sorted(verified),"transitions":[{"state":r["state"],"actor":r["actor"],"at":r["at"]} for r in rows],"limitation":"Mentor-transferred evidence manifest; not cryptographic attestation or proof of attack."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default="/var/lib/neolabs-portal/portal.sqlite")
    p.add_argument("--case",required=True)
    a=p.parse_args()
    raw=sys.stdin.read(32769)
    if len(raw)>32768: sys.exit("Manifest too large")
    try: print(json.dumps(check(a.db,a.case,json.loads(raw)),indent=2))
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error) as e: sys.exit("REHEARSAL NOT ACCEPTED: "+str(e))
if __name__=="__main__": main()
