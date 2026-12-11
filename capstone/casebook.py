"""Local-only case tracker for workflow rehearsal; no AWS or remote execution."""
import argparse, json, sqlite3, uuid
from datetime import datetime, timezone

STATES=("open","triaged","approved","contained","recovered","verified","closed")
def now(): return datetime.now(timezone.utc).isoformat()
def init(db):
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,title TEXT NOT NULL,state TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY,case_id TEXT NOT NULL REFERENCES cases(id),state TEXT NOT NULL,actor TEXT NOT NULL,evidence TEXT NOT NULL,at TEXT NOT NULL)")
    db.commit()
def record(db, cid, state, actor, evidence):
    if not actor.strip() or not evidence.strip(): raise ValueError("Actor and evidence are required")
    db.execute("INSERT INTO history(case_id,state,actor,evidence,at) VALUES(?,?,?,?,?)",(cid,state,actor,evidence,now()))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True)
    s=p.add_subparsers(dest="cmd",required=True)
    o=s.add_parser("open"); o.add_argument("--title",required=True)
    a=s.add_parser("advance"); a.add_argument("id"); a.add_argument("--state",choices=STATES[1:],required=True)
    for x in (o,a):
        x.add_argument("--actor",required=True); x.add_argument("--evidence",required=True)
    s.add_parser("list"); sh=s.add_parser("show"); sh.add_argument("id")
    args=p.parse_args()
    with sqlite3.connect(args.db) as db:
        db.row_factory=sqlite3.Row
        init(db)
        try:
            if args.cmd=="open":
                if not args.title.strip(): raise ValueError("Title required")
                cid=str(uuid.uuid4())
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO cases VALUES(?,?,?)",(cid,args.title,"open"))
                record(db,cid,"open",args.actor,args.evidence)
                result={"id":cid,"state":"open"}
            elif args.cmd=="advance":
                db.execute("BEGIN IMMEDIATE")
                row=db.execute("SELECT state FROM cases WHERE id=?",(args.id,)).fetchone()
                if not row: raise ValueError("Case not found")
                idx=STATES.index(row["state"])
                if idx+1>=len(STATES) or STATES[idx+1]!=args.state: raise ValueError("Invalid transition")
                db.execute("UPDATE cases SET state=? WHERE id=?",(args.state,args.id))
                record(db,args.id,args.state,args.actor,args.evidence)
                result={"id":args.id,"state":args.state}
            elif args.cmd=="list":
                result=[dict(x) for x in db.execute("SELECT * FROM cases ORDER BY id")]
            else:
                row=db.execute("SELECT * FROM cases WHERE id=?",(args.id,)).fetchone()
                if not row: raise ValueError("Case not found")
                result={"case":dict(row),"history":[dict(x) for x in db.execute("SELECT * FROM history WHERE case_id=? ORDER BY seq",(args.id,))]}
            db.commit()
        except ValueError as e:
            db.rollback(); p.error(str(e))
        print(json.dumps(result,indent=2))
if __name__=="__main__": main()
