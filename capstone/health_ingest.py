"""Private, write-only authenticated health ingest; never executes host commands."""
import fcntl,hmac,json,os
from pathlib import Path
from flask import Flask,request,jsonify
from health import validate,store,EXPECTED
def create_app():
    app=Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"]=8192
    state=Path(os.environ.get("HEALTH_STATE","/var/lib/neolabs-portal/health-ingest"))
    db=os.environ.get("HEALTH_DB","/var/lib/neolabs-portal/portal.sqlite")
    tokens=json.loads((state/"tokens.json").read_text())
    if set(tokens)!=set(EXPECTED) or any(not isinstance(v,str) or len(v)!=64 for v in tokens.values()) or len(set(tokens.values()))!=len(tokens): raise RuntimeError("Invalid role credentials")
    @app.after_request
    def headers(r):
        r.headers["Cache-Control"]="no-store"
        return r
    @app.post("/snapshot/<role>")
    def receive(role):
        token=request.headers.get("Authorization","")
        if role not in tokens or not hmac.compare_digest(token,"Bearer "+tokens[role]): return jsonify(error="Unauthorized"),401
        if not request.is_json: return jsonify(error="JSON required"),415
        try:
            raw=validate(request.get_json(silent=True))
            if raw["role"]!=role: raise ValueError("Role mismatch")
            with (state/"store.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                store(db,raw)
        except (ValueError,TypeError,OverflowError): return jsonify(error="Invalid or older snapshot"),400
        return jsonify(status="accepted",role=role)
    return app
