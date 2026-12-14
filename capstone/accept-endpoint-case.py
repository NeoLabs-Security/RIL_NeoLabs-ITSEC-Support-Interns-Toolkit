#!/usr/bin/env python3
"""Read-only acceptance for one known-executable response case."""
import argparse,json,re,sqlite3,sys,uuid
from pathlib import Path
from datetime import datetime
REF=re.compile(r"(?<![A-Za-z0-9_])alert:([0-9]+\.[0-9]+)(?![0-9.])")
STATES=("open","triaged","approved","contained","recovered","verified","closed")
ROLES=("soc","itops","mentor","itops","itops","soc","itops")
def stamp(s):
    t=datetime.fromisoformat(s)
    if t.tzinfo is None: raise ValueError("Timezone required")
    return t
def check(path,cid,manifest):
    if str(uuid.UUID(cid))!=cid or manifest.get("schema")!="neolabs-endpoint-v1": raise ValueError("Invalid case or schema")
    events=manifest["alerts"]
    if not isinstance(events,list) or not 3<=len(events)<=10: raise ValueError("Need 3–10 selected alerts")
    by={}
    for e in events:
        aid=e["alert_id"]
        if not isinstance(aid,str) or not re.fullmatch(r"[0-9]+\.[0-9]+",aid) or aid in by or e["agent_id"]!="001" or not re.fullmatch(r"[a-f0-9]{64}",e["sha256"]): raise ValueError("Invalid alert record")
        if {"110600":"known_executable_running","110601":"known_file_present","110602":"process_exit_confirmed","110603":"file_quarantined","110604":"containment_pending"}.get(e["rule_id"])!=e["event"]: raise ValueError("Invalid rule/event pairing")
        stamp(e["observed_at"]);stamp(e["alert_at"]);uuid.UUID(e["event_id"]);by[aid]=e
    with sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True) as d:
        d.row_factory=sqlite3.Row
        case=d.execute("SELECT state FROM cases WHERE id=?",(cid,)).fetchone()
        rows=d.execute("SELECT h.*,u.role FROM history h LEFT JOIN users u ON h.actor=u.username WHERE h.case_id=? ORDER BY h.seq",(cid,)).fetchall()
    if not case or case["state"]!="closed" or tuple(r["state"] for r in rows)!=STATES or tuple(r["role"] for r in rows)!=ROLES or len({rows[i]["actor"] for i in (0,1,2)})!=3: raise ValueError("Incomplete role-separated lifecycle")
    times=[stamp(r["at"]) for r in rows]
    if times!=sorted(times): raise ValueError("Invalid case chronology")
    opened=set(REF.findall(rows[0]["evidence"])); verified=set(REF.findall(rows[5]["evidence"]))
    if not opened or not verified or opened&verified or not (opened|verified)<=by.keys(): raise ValueError("Distinct actual endpoint alert references required")
    initial=[by[x] for x in opened if by[x]["rule_id"]=="110600"]
    stops=[by[x] for x in verified if by[x]["rule_id"]=="110602"]
    files=[by[x] for x in verified if by[x]["rule_id"]=="110603"]
    if len(initial)!=1 or len(stops)!=1 or len(files)!=1 or any(by[x]["rule_id"] not in ("110600","110601") for x in opened) or any(by[x]["rule_id"] not in ("110602","110603") for x in verified): raise ValueError("Require one initial running match and both response records")
    first,stop,quarantine=initial[0],stops[0],files[0]
    if len({by[x]["sha256"] for x in opened|verified})!=1 or first["pid"]!=stop["pid"] or first["start_ticks"]!=stop["start_ticks"] or first["executable"]!=stop["executable"] or first["executable"]!=quarantine["artifact"] or stop["case_id"]!=cid or quarantine["case_id"]!=cid: raise ValueError("Case, process or file identity mismatch")
    if max(stamp(by[x]["observed_at"]) for x in opened)>times[0] or min(stamp(stop["observed_at"]),stamp(quarantine["observed_at"]))<times[2] or stamp(stop["observed_at"])>stamp(quarantine["observed_at"]) or max(stamp(stop["observed_at"]),stamp(quarantine["observed_at"]))>times[5]: raise ValueError("Invalid response chronology")
    return {"status":"PASS","case_id":cid,"sha256":first["sha256"],"initial_alerts":sorted(opened),"response_alerts":sorted(verified),"limitation":"Mentor-transferred observations; not proof of eradication, all objectives, or application recovery."}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",default="/var/lib/neolabs-portal/portal.sqlite")
    p.add_argument("--case",required=True);a=p.parse_args()
    raw=sys.stdin.read(32769)
    if len(raw)>32768: sys.exit("Oversized manifest")
    print(json.dumps(check(a.db,a.case,json.loads(raw)),indent=2))
if __name__=="__main__":
    try: main()
    except (OSError,ValueError,TypeError,KeyError,AttributeError,sqlite3.Error) as e: sys.exit("ENDPOINT ACCEPTANCE NOT PASSED: "+str(e))
