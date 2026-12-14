"""Mentor-only batch account provisioning; credentials arrive via stdin."""
import json, re, sys
from portal import initialize, connect, now, ROLES
from werkzeug.security import generate_password_hash, check_password_hash

def provision(path, rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=200:
        raise ValueError("Expected 1–200 accounts")
    seen=set()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"username","role","password"}:
            raise ValueError("Invalid roster record")
        u,role,pw=r["username"],r["role"],r["password"]
        if not all(isinstance(x,str) for x in (u,role,pw)) or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,63}",u) or role not in ROLES or not re.fullmatch(r"[a-f0-9]{48}",pw) or u in seen:
            raise ValueError("Invalid or duplicate roster identity")
        seen.add(u)
    initialize(path)
    created=kept=0
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        for r in rows:
            u,role,pw=r["username"],r["role"],r["password"]
            old=db.execute("SELECT role,password,enabled FROM users WHERE username=?",(u,)).fetchone()
            if old:
                if not old["enabled"] or old["role"]!=role or not check_password_hash(old["password"],pw):
                    raise ValueError("Existing account differs or revoked: "+u+"; no changes committed")
                kept+=1
                continue
            db.execute("INSERT INTO users(username,role,password) VALUES(?,?,?)",(u,role,generate_password_hash(pw)))
            db.execute("INSERT INTO security_events(actor,event,at) VALUES(?,?,?)",(u,"mentor_batch_created",now()))
            created+=1
    return created,kept

if __name__=="__main__":
    import os
    path=os.environ.get("CAPSTONE_DB","")
    if not os.path.isabs(path): sys.exit("Set absolute CAPSTONE_DB")
    raw=sys.stdin.read(131073)
    if len(raw)>131072: sys.exit("Roster too large")
    try:
        a,b=provision(path,json.loads(raw))
    except (ValueError,TypeError) as e: sys.exit(str(e))
    print(f"PORTAL PROVISION PASS: {a} created, {b} existing unchanged")
