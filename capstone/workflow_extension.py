"""Bounded exercise handoffs and read-only diagnostics. No remote execution."""
import json,re,uuid
from datetime import datetime,timezone
from flask import abort,g,redirect,request,url_for,jsonify
from health import load
SIGNALS=("c2_periodicity","host_inventory","account_inventory","process_inventory","network_inventory","file_change","privilege_indicator","persistence_indicator","data_movement_indicator","service_availability")
def fixture(raw):
    try: f=json.loads(raw)
    except (ValueError,TypeError): raise ValueError("Invalid fixture JSON")
    if not isinstance(f,dict) or set(f)!={"scenario","mode","capstone_signal","event_id","timestamp","host","synthetic"}: raise ValueError("Invalid fixture fields")
    if f["scenario"]!="operation-silent-signal" or f["mode"]!="offline_fixture" or f["synthetic"] is not True or f["host"]!="synthetic-vcc" or f["capstone_signal"] not in SIGNALS: raise ValueError("Only approved synthetic fixtures")
    if not isinstance(f["event_id"],str) or str(uuid.UUID(f["event_id"]))!=f["event_id"]: raise ValueError("Invalid event ID")
    stamp=datetime.fromisoformat(f["timestamp"])
    if stamp.tzinfo is None or (stamp-datetime.now(timezone.utc)).total_seconds()>120: raise ValueError("Invalid fixture time")
    return f
def initialize_extension(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS handoffs(id TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users(username), objective TEXT NOT NULL, fixture TEXT NOT NULL, notes TEXT NOT NULL, at TEXT NOT NULL, published_by TEXT, published_at TEXT);
    CREATE TABLE IF NOT EXISTS diagnostics(id TEXT PRIMARY KEY, case_id TEXT NOT NULL REFERENCES cases(id), actor TEXT NOT NULL REFERENCES users(username), snapshot TEXT NOT NULL, at TEXT NOT NULL);
    """)
def register(app,db,require,csrf,now,path):
    with db() as d: initialize_extension(d)
    @app.post("/handoffs")
    def handoff_submit():
        require("red"); csrf()
        raw=request.form.get("fixture","")
        notes=request.form.get("notes","").strip()
        if not 1<=len(raw)<=2000 or not 1<=len(notes)<=2000: abort(400)
        try: f=fixture(raw)
        except (ValueError,TypeError,AttributeError): abort(400)
        objective="A%02d"%(SIGNALS.index(f["capstone_signal"])+1)
        with db() as d:
            try: d.execute("INSERT INTO handoffs VALUES(?,?,?,?,?,?,NULL,NULL)",(f["event_id"],g.user["username"],objective,json.dumps(f),notes,now()))
            except __import__("sqlite3").IntegrityError: abort(409)
        return redirect(url_for("home"))
    @app.post("/handoffs/<eid>/publish")
    def handoff_publish(eid):
        require("mentor"); csrf()
        with db() as d:
            if d.execute("UPDATE handoffs SET published_by=?,published_at=? WHERE id=? AND published_at IS NULL",(g.user["username"],now(),eid)).rowcount!=1: abort(409)
        return redirect(url_for("home"))
    @app.get("/handoffs/<eid>")
    def handoff_detail(eid):
        require("red","soc","mentor")
        with db() as d: r=d.execute("SELECT * FROM handoffs WHERE id=?",(eid,)).fetchone()
        if not r: abort(404)
        role=g.user["role"]
        if role=="red" and r["actor"]!=g.user["username"]: abort(403)
        if role=="soc" and not r["published_at"]: abort(403)
        result={"reference":"fixture:"+r["id"],"objective":r["objective"],"fixture":json.loads(r["fixture"]),"published_at":r["published_at"]}
        # SOC receives only structured synthetic data, never unreviewed free text.
        if role in ("red","mentor"): result.update(notes=r["notes"],actor=r["actor"])
        return jsonify(result)
    @app.post("/cases/<cid>/diagnostics")
    def diagnostic_capture(cid):
        require("itops"); csrf()
        with db() as d:
            d.execute("BEGIN IMMEDIATE")
            c=d.execute("SELECT state FROM cases WHERE id=?",(cid,)).fetchone()
            if not c: abort(404)
            if c["state"] not in ("open","triaged","approved","contained","recovered"): abort(409)
            # Samples only: capture age and unknown/stale status without promoting it to live proof.
            snapshots=load(path)
            d.execute("INSERT INTO diagnostics VALUES(?,?,?,?,?)",(str(uuid.uuid4()),cid,g.user["username"],json.dumps(snapshots),now()))
        return redirect(url_for("home"))
    @app.get("/cases/<cid>/diagnostics")
    def diagnostic_view(cid):
        require("soc","itops","mentor")
        with db() as d:
            if not d.execute("SELECT 1 FROM cases WHERE id=?",(cid,)).fetchone(): abort(404)
            rows=d.execute("SELECT * FROM diagnostics WHERE case_id=? ORDER BY rowid DESC LIMIT 100",(cid,)).fetchall()
        return jsonify(case_id=cid,diagnostics=[{"reference":"diag:"+r["id"],"actor":r["actor"],"captured_at":r["at"],"observations":json.loads(r["snapshot"])} for r in rows],limitation="Imported health snapshots, not live remote checks or proof of recovery.")
def handoff_list(db,user):
    with db() as d:
        if user["role"]=="red": rows=d.execute("SELECT id,objective,at,published_at FROM handoffs WHERE actor=? ORDER BY rowid DESC LIMIT 100",(user["username"],))
        elif user["role"]=="mentor": rows=d.execute("SELECT id,objective,at,published_at FROM handoffs ORDER BY rowid DESC LIMIT 200")
        elif user["role"]=="soc": rows=d.execute("SELECT id,objective,at,published_at FROM handoffs WHERE published_at IS NOT NULL ORDER BY rowid DESC LIMIT 200")
        else: return []
        return [dict(r) for r in rows]
