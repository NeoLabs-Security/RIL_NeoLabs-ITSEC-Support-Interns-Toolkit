"""Capstone enrollment: portal identity -> short-lived, forwarding-only SSH certificates."""
import base64,json,os,re,struct,subprocess,tempfile,time,uuid
from pathlib import Path
from flask import Flask,request,jsonify
from werkzeug.security import check_password_hash,generate_password_hash
from portal import connect,now
BASE=Path("/var/lib/neolabs-portal/enrollment")
DB="/var/lib/neolabs-portal/portal.sqlite"
ROLES={"soc":("soc","portal"),"red":("portal",),"itops":("portal",)}
def public_key(raw):
    if not isinstance(raw,str) or len(raw)>256: raise ValueError("Invalid public key")
    p=raw.split()
    if len(p)!=2 or p[0]!="ssh-ed25519": raise ValueError("Expected Ed25519 public key")
    k=base64.b64decode(p[1],validate=True)
    if len(k)!=51 or k[:15]!=struct.pack(">I",11)+b"ssh-ed25519" or k[15:19]!=struct.pack(">I",32): raise ValueError("Invalid public key")
    return " ".join(p)
def create_app():
    app=Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"]=4096
    config=json.loads(Path("/opt/neolabs-portal/enrollment.json").read_text())
    if set(config)!={"soc","portal"}: raise RuntimeError("Invalid enrollment configuration")
    for role,v in config.items():
        if set(v)!={"host","host_key"} or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}",v["host"]): raise RuntimeError("Invalid host")
        public_key(v["host_key"])
    dummy=generate_password_hash(uuid.uuid4().hex)
    @app.after_request
    def headers(resp):
        resp.headers["Cache-Control"]="no-store"
        resp.headers["X-Content-Type-Options"]="nosniff"
        return resp
    @app.get("/health")
    def health(): return jsonify(status="ready")
    @app.post("/enroll")
    def enroll():
        if not request.is_json: return jsonify(error="JSON required"),415
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or set(data)!={"username","password","public_key"}: return jsonify(error="Invalid request"),400
        name,pw=data["username"],data["password"]
        if not isinstance(name,str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,63}",name) or not isinstance(pw,str) or not 1<=len(pw)<=256: return jsonify(error="Invalid request"),400
        try: pub=public_key(data["public_key"])
        except (ValueError,TypeError): return jsonify(error="Invalid public key"),400
        t=int(time.time())
        with connect(DB) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM attempts WHERE until<=?",(t,))
            keys=("enroll:user:"+name,"enroll:global")
            counts=[db.execute("SELECT n FROM attempts WHERE key=?",(k,)).fetchone() for k in keys]
            if any(r and r["n"]>=lim for r,lim in zip(counts,(5,100))): return jsonify(error="Try again later"),429
            u=db.execute("SELECT role,password,enabled FROM users WHERE username=?",(name,)).fetchone()
            ok=check_password_hash(u["password"] if u else dummy,pw)
            if not (u and ok and u["enabled"] and u["role"] in ROLES):
                for k in keys: db.execute("INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1",(k,t+300))
                db.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(name,"enrollment_denied",now()))
                return jsonify(error="Invalid credentials"),401
            # Rate-limit successful issuance as well; no long-lived credentials.
            for k in keys: db.execute("INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET n=n+1",(k,t+300))
            roles=ROLES[u["role"]]
            db.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(name,"enrollment_authorized",now()))
        endpoints=[]
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            p=Path(tmp)/"client.pub";p.write_text(pub+"\n")
            for role in roles:
                cert=p.with_name("client-cert.pub")
                if cert.exists(): cert.unlink()
                # Separate CAs and fixed principals; no shell or arbitrary forwarding.
                subprocess.run(["ssh-keygen","-q","-s",str(BASE/(role+"_ca")),"-I",name+"-"+uuid.uuid4().hex,"-n","neolabs-"+role,"-V","-1m:+15m","-O","clear","-O","permit-port-forwarding",str(p)],check=True,timeout=10,capture_output=True)
                endpoints.append({"service":role,"host":config[role]["host"],"host_key":config[role]["host_key"],"certificate":cert.read_text().strip()})
        return jsonify(endpoints=endpoints,certificate_validity_minutes=15)
    return app
