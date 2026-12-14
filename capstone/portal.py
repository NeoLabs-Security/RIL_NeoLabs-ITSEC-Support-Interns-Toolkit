"""Native authentication and incident coordination. No remote execution."""
import os, re, secrets, sqlite3, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from health import load as load_health
from workflow_extension import register, handoff_list
from live_requests import register_live,live_list,OBJECTIVES
from flask import Flask, abort, g, jsonify, redirect, render_template_string, request, session, url_for
from werkzeug.security import generate_password_hash, check_password_hash

ROLES={"red","soc","itops","mentor"}
NEXT={"open":("triaged","itops"),"triaged":("approved","mentor"),"approved":("contained","itops"),"contained":("recovered","itops"),"recovered":("verified","soc"),"verified":("closed","itops")}
def now(): return datetime.now(timezone.utc).isoformat()
def connect(path):
    db=sqlite3.connect(path,timeout=10)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db
def initialize(path):
    with connect(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,role TEXT NOT NULL,password TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,version INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY,title TEXT NOT NULL,state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY,case_id TEXT NOT NULL REFERENCES cases(id),state TEXT NOT NULL,actor TEXT NOT NULL,evidence TEXT NOT NULL,at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS security_events(seq INTEGER PRIMARY KEY,actor TEXT NOT NULL,event TEXT NOT NULL,at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS exercise_reports(id TEXT PRIMARY KEY,actor TEXT NOT NULL,objective TEXT NOT NULL,mode TEXT NOT NULL,evidence TEXT NOT NULL,at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,n INTEGER NOT NULL,until INTEGER NOT NULL);
        """)
def account(path, username, role, password):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,63}",username) or role not in ROLES or len(password)<14 or len(password)>256: raise ValueError("Invalid username, role or password length")
    with connect(path) as db:
        db.execute("INSERT INTO users(username,role,password) VALUES(?,?,?)",(username,role,generate_password_hash(password)))
def revoke(path,username):
    with connect(path) as db:
        if db.execute("UPDATE users SET enabled=0,version=version+1 WHERE username=?",(username,)).rowcount!=1: raise ValueError("Unknown user")
        db.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(username,"account_revoked",now()))
def create_app():
    app=Flask(__name__)
    key=os.environ.get("CAPSTONE_SECRET","")
    path=os.environ.get("CAPSTONE_DB","")
    if len(key)<48 or not path or not Path(path).is_absolute(): raise RuntimeError("Set a random CAPSTONE_SECRET and absolute CAPSTONE_DB")
    app.config.update(SECRET_KEY=key,SESSION_COOKIE_SECURE=True,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Strict",PERMANENT_SESSION_LIFETIME=1800,MAX_CONTENT_LENGTH=16384)
    initialize(path)
    dummy=generate_password_hash(secrets.token_hex(32))
    def db(): return connect(path)
    def token():
        if "csrf" not in session: session["csrf"]=secrets.token_urlsafe(32)
        return session["csrf"]
    def csrf():
        v=request.form.get("csrf","")
        if not v or not secrets.compare_digest(v,session.get("csrf","")): abort(403)
    def require(*roles):
        if not g.user: abort(401)
        if g.user["role"] not in roles: abort(403)
    @app.before_request
    def identity():
        g.user=None
        if session.get("user"):
            with db() as d:
                u=d.execute("SELECT username,role,enabled,version FROM users WHERE username=?",(session["user"],)).fetchone()
            if u and u["enabled"] and u["version"]==session.get("version"): g.user=u
            else: session.clear()
    @app.after_request
    def headers(resp):
        resp.headers["Cache-Control"]="no-store"
        resp.headers["X-Content-Type-Options"]="nosniff"
        resp.headers["X-Frame-Options"]="DENY"
        resp.headers["Content-Security-Policy"]="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        return resp
    @app.route("/login",methods=["GET","POST"])
    def login():
        if request.method=="GET":
            return render_template_string(LOGIN,csrf=token(),error="")
        csrf()
        name=request.form.get("username","").strip().lower()[:64]
        pw=request.form.get("password","")[:257]
        t=int(time.time())
        with db() as d:
            d.execute("BEGIN IMMEDIATE")
            d.execute("DELETE FROM attempts WHERE until<=?",(t,))
            keys=["user:"+name,"global"]
            counts=[d.execute("SELECT n FROM attempts WHERE key=?",(k,)).fetchone() for k in keys]
            if any(r and r["n"]>=limit for r,limit in zip(counts,(5,100))): abort(429)
            u=d.execute("SELECT * FROM users WHERE username=?",(name,)).fetchone()
            ok=check_password_hash(u["password"] if u else dummy,pw)
            if not (u and u["enabled"] and ok and len(pw)<=256):
                for k in keys: d.execute("INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1",(k,t+300))
                d.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(name,"login_failed",now()))
                return render_template_string(LOGIN,csrf=token(),error="Invalid credentials"),401
            d.execute("DELETE FROM attempts WHERE key=?",(keys[0],))
            d.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(name,"login_success",now()))
        session.clear()
        session.update(user=name,version=u["version"],csrf=secrets.token_urlsafe(32))
        session.permanent=True
        return redirect(url_for("home"))
    @app.post("/logout")
    def logout():
        csrf(); session.clear(); return redirect(url_for("login"))
    @app.get("/")
    def home():
        if not g.user: return redirect(url_for("login"))
        role=g.user["role"]
        cases=[]
        if role!="red":
            with db() as d: cases=[dict(x) for x in d.execute("SELECT * FROM cases ORDER BY rowid DESC LIMIT 200")]
        reports=[]
        if role in ("red","mentor"):
            with db() as d:
                if role=="red": reports=[dict(x) for x in d.execute("SELECT * FROM exercise_reports WHERE actor=? ORDER BY rowid DESC LIMIT 100",(g.user["username"],))]
                else: reports=[dict(x) for x in d.execute("SELECT * FROM exercise_reports ORDER BY rowid DESC LIMIT 200")]
        return render_template_string(HOME,reports=reports,role=role,user=g.user["username"],csrf=token(),cases=cases,nexts=NEXT,handoffs=handoff_list(db,g.user),live_requests=live_list(db,g.user),live_objectives=OBJECTIVES,health=load_health(path) if role in ("soc","itops","mentor") else [])
    @app.post("/exercise-reports")
    def report():
        require("red"); csrf()
        objective=request.form.get("objective","")
        evidence=request.form.get("evidence","").strip()
        if not re.fullmatch(r"A(0[1-9]|10)",objective) or not 1<=len(evidence)<=2000: abort(400)
        with db() as d:
            d.execute("INSERT INTO exercise_reports VALUES(?,?,?,?,?,?)",(str(uuid.uuid4()),g.user["username"],objective,"offline_fixture",evidence,now()))
        return redirect(url_for("home"))
    @app.post("/cases")
    def open_case():
        require("soc"); csrf()
        title=request.form.get("title","").strip()
        evidence=request.form.get("evidence","").strip()
        if not 1<=len(title)<=200 or not 1<=len(evidence)<=2000: abort(400)
        cid=str(uuid.uuid4())
        with db() as d:
            d.execute("INSERT INTO cases VALUES(?,?,?)",(cid,title,"open"))
            d.execute("INSERT INTO history(case_id,state,actor,evidence,at) VALUES(?,?,?,?,?)",(cid,"open",g.user["username"],evidence,now()))
        return redirect(url_for("home"))
    @app.get("/cases/<cid>")
    def detail(cid):
        require("soc","itops","mentor")
        with db() as d:
            row=d.execute("SELECT * FROM cases WHERE id=?",(cid,)).fetchone()
            if not row: abort(404)
            history=[dict(x) for x in d.execute("SELECT state,actor,evidence,at FROM history WHERE case_id=? ORDER BY seq",(cid,))]
        return jsonify(case=dict(row),history=history)
    @app.post("/cases/<cid>/advance")
    def advance(cid):
        require("soc","itops","mentor"); csrf()
        desired=request.form.get("state","")
        evidence=request.form.get("evidence","").strip()
        if not 1<=len(evidence)<=2000: abort(400)
        with db() as d:
            d.execute("BEGIN IMMEDIATE")
            row=d.execute("SELECT state FROM cases WHERE id=?",(cid,)).fetchone()
            if not row: abort(404)
            expected=NEXT.get(row["state"])
            if not expected or expected[0]!=desired: abort(409)
            if expected[1]!=g.user["role"]: abort(403)
            d.execute("UPDATE cases SET state=? WHERE id=?",(desired,cid))
            d.execute("INSERT INTO history(case_id,state,actor,evidence,at) VALUES(?,?,?,?,?)",(cid,desired,g.user["username"],evidence,now()))
        return redirect(url_for("home"))
    register(app,db,require,csrf,now,path)
    register_live(app,db,require,csrf,now)
    return app

STYLE="<style>body{font:16px system-ui;max-width:860px;margin:3rem auto;padding:0 1rem;background:#f5f7fa;color:#172335}section,article{background:white;border:1px solid #d8dee7;padding:1rem;margin:1rem 0;border-radius:8px}label,input,textarea{display:block;margin:.5rem 0}input,textarea{box-sizing:border-box;width:100%;padding:.6rem}button{padding:.6rem 1rem}small{color:#536274}</style>"
LOGIN=STYLE+"""<title>NeoLabs login</title><h1>Operation Silent Signal</h1><section><h2>Individual sign-in</h2><p>{{error}}</p><form method=post><input type=hidden name=csrf value="{{csrf}}"><label>Username<input name=username autocomplete=username required></label><label>Password<input type=password name=password autocomplete=current-password required></label><button>Sign in</button></form></section>"""
HOME=STYLE+"""<title>NeoLabs incident centre</title><h1>Operation Silent Signal</h1><p>{{user}} · {{role}}</p><form action="/logout" method=post><input type=hidden name=csrf value="{{csrf}}"><button>Sign out</button></form>
{% if role in ('red','mentor') %}<section><h2>Live endpoint training</h2><p>Five fixed benign activities on VCC. Mentor approves and executes locally; no remote shell or C2. Result records are mentor-imported, not Wazuh alerts.</p>{% if role == 'red' %}<form method=post action="/live-requests"><input type=hidden name=csrf value="{{csrf}}"><label>Activity<select name=objective>{% for id,label in live_objectives.items() %}<option value="{{id}}">{{id}} — {{label}}</option>{% endfor %}</select></label><button>Request live activity</button></form>{% endif %}{% for x in live_requests %}<article><strong>{{x.objective}} — {{x.state}}</strong><p>{{x.actor}} · {{x.id}} · {{x.requested_at}}</p>{% if role == 'mentor' and x.state == 'requested' %}<form method=post action="/live-requests/{{x.id}}/approve"><input type=hidden name=csrf value="{{csrf}}"><button>Approve fixed activity</button></form>{% endif %}{% if role == 'mentor' and x.state == 'approved' %}<p>Run the approved local activity on VCC using objective and request UUID above.</p><form method=post action="/live-requests/{{x.id}}/complete"><input type=hidden name=csrf value="{{csrf}}"><label>Actual local result JSON<textarea name=result maxlength=4000 required></textarea></label><button>Record actual result</button></form>{% endif %}{% if x.result %}<pre style="white-space:pre-wrap">{{x.result}}</pre>{% endif %}</article>{% else %}<p>No requests yet.</p>{% endfor %}</section>{% endif %}{% if role in ('red','soc','mentor') %}<section><h2>Structured exercise evidence handoffs</h2><p>Offline synthetic records only. Not native alerts, incident evidence or proof of live C2.</p>{% if role == 'red' %}<form method=post action="/handoffs"><input type=hidden name=csrf value="{{csrf}}"><label>Fixture JSON from the approved generator<textarea name=fixture maxlength=2000 required></textarea></label><label>Analysis notes (mentor review only)<textarea name=notes maxlength=2000 required></textarea></label><button>Submit for mentor review</button></form>{% endif %}{% for h in handoffs %}<article><strong>{{h.objective}} · {{'Published' if h.published_at else 'Awaiting review'}}</strong><p>fixture:{{h.id}}</p><a href="/handoffs/{{h.id}}">View structured evidence</a>{% if role == 'mentor' and not h.published_at %}<form method=post action="/handoffs/{{h.id}}/publish"><input type=hidden name=csrf value="{{csrf}}"><button>Publish synthetic evidence to SOC</button></form>{% endif %}</article>{% else %}<p>No handoffs yet.</p>{% endfor %}</section>{% endif %}{% if role == 'red' %}<section><h2>Exercise access</h2><p>Historical offline exercise materials only. Use Live endpoint training above for the revised exercise. No C2 credentials or target shell are issued here.</p><form method=post action="/exercise-reports"><input type=hidden name=csrf value="{{csrf}}"><label>Objective<select name=objective>{% for i in range(1,11) %}<option>A{{'%02d'|format(i)}}</option>{% endfor %}</select></label><label>Offline evidence reference and explanation<textarea name=evidence maxlength=2000 required></textarea></label><button>Submit offline exercise evidence</button></form></section>{% else %}
<section><h2>Infrastructure health</h2><p>Mentor-imported snapshots; not live remote monitoring. Stale after 15 minutes.</p>{% for h in health %}<article><strong>{{h.role}} — {{h.status}}</strong>{% if h.observed_at %}<p>Observed: {{h.observed_at}} UTC | Age: {{h.age_seconds}}s</p><p>Free disk: {{h.disk_free_gib}} GiB | RAM available: {{h.memory_available_mib}} / {{h.memory_total_mib}} MiB</p>{% for name,active in h.services.items() %}<p>{{name}}: {{"active" if active else "inactive"}}</p>{% endfor %}{% endif %}</article>{% endfor %}</section><h2>Incident queue</h2><p>State changes document approved work; this portal never executes host commands.</p>
{% if role == 'soc' %}<section><form action="/cases" method=post><input type=hidden name=csrf value="{{csrf}}"><label>Incident title<input name=title maxlength=200 required></label><label>Evidence reference<textarea name=evidence maxlength=2000 required></textarea></label><button>Escalate to IT Support</button></form></section>{% endif %}
{% for c in cases %}<article><h3>{{c.title}}</h3><p>{{c.state}}</p><a href="/cases/{{c.id}}">Evidence and history (JSON)</a> · <a href="/cases/{{c.id}}/diagnostics">Diagnostic records (JSON)</a>{% if role == "itops" and c.state in ("open","triaged","approved","contained","recovered") %}<form method=post action="/cases/{{c.id}}/diagnostics"><input type=hidden name=csrf value="{{csrf}}"><button>Capture current imported health observations</button></form>{% endif %}
{% if c.state in nexts and nexts[c.state][1]==role %}<form method=post action="/cases/{{c.id}}/advance"><input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=state value="{{nexts[c.state][0]}}"><label>Evidence / approval reference<textarea name=evidence required maxlength=2000></textarea></label><button>Record {{nexts[c.state][0]}}</button></form>{% endif %}</article>{% else %}<p>No incidents yet.</p>{% endfor %}{% endif %}{% if role in ('red','mentor') %}<section><h2>Offline exercise submissions</h2><p>Not live attack or detection evidence.</p>{% for r in reports %}<article><strong>{{r.objective}} · {{r.actor}}</strong><p>{{r.at}} · {{r.mode}}</p><p>{{r.evidence}}</p></article>{% else %}<p>No submissions yet.</p>{% endfor %}</section>{% endif %}"""
