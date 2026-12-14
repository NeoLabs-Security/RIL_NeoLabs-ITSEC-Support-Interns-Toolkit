"""Authenticated requests for fixed mentor-local benign exercises; no remote execution."""
import json,uuid
from datetime import datetime
from flask import abort,g,request,redirect,url_for
OBJECTIVES={"A01":"System information","A02":"Synthetic account information","A03":"Training process observation","A04":"Training directory inspection","A05":"Training file modification"}
def register_live(app,db,require,csrf,now):
    with db() as d:
        d.executescript("""
        CREATE TABLE IF NOT EXISTS live_requests(id TEXT PRIMARY KEY,actor TEXT NOT NULL REFERENCES users(username),objective TEXT NOT NULL,state TEXT NOT NULL,requested_at TEXT NOT NULL,mentor TEXT,result TEXT,completed_at TEXT,UNIQUE(actor,objective));
        """)
    @app.post("/live-requests")
    def request_live():
        require("red");csrf()
        objective=request.form.get("objective")
        if objective not in OBJECTIVES:abort(400)
        with db() as d:
            d.execute("BEGIN IMMEDIATE")
            if d.execute("SELECT 1 FROM live_requests WHERE actor=? AND objective=?",(g.user["username"],objective)).fetchone():abort(409)
            d.execute("INSERT INTO live_requests VALUES(?,?,?,?,?,NULL,NULL,NULL)",(str(uuid.uuid4()),g.user["username"],objective,"requested",now()))
        return redirect(url_for("home"))
    @app.post("/live-requests/<rid>/approve")
    def approve_live(rid):
        require("mentor");csrf()
        with db() as d:
            if d.execute("UPDATE live_requests SET state='approved',mentor=? WHERE id=? AND state='requested'",(g.user["username"],rid)).rowcount!=1:abort(409)
        return redirect(url_for("home"))
    @app.post("/live-requests/<rid>/complete")
    def complete_live(rid):
        require("mentor");csrf()
        raw=request.form.get("result","")
        if not 1<=len(raw)<=4000:abort(400)
        try:
            r=json.loads(raw)
            if set(r)!={"status","mode","request_id","objective","observed_at","result"} or r["status"]!="completed" or r["mode"]!="benign_live_training" or r["request_id"]!=rid or not isinstance(r["result"],str) or len(r["result"])>1000 or datetime.fromisoformat(r["observed_at"]).tzinfo is None:abort(400)
        except (ValueError,TypeError,AttributeError):abort(400)
        with db() as d:
            if d.execute("UPDATE live_requests SET state='completed',result=?,completed_at=? WHERE id=? AND objective=? AND state='approved'",(json.dumps(r),now(),rid,r["objective"])).rowcount!=1:abort(409)
        return redirect(url_for("home"))
def live_list(db,user):
    if user["role"] not in ("red","mentor"):return []
    with db() as d:
        if user["role"]=="red":rows=d.execute("SELECT * FROM live_requests WHERE actor=? ORDER BY rowid DESC",(user["username"],))
        else:rows=d.execute("SELECT * FROM live_requests ORDER BY rowid DESC LIMIT 200")
        return [dict(x) for x in rows]
