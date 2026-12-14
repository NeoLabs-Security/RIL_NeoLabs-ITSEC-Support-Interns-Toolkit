"""Generate mentor-owned credentials from a username,role CSV, preserving existing batch."""
import csv,json,os,re,secrets,stat,sys
from pathlib import Path
def main():
    if len(sys.argv)!=3: sys.exit("Usage: make_roster.py input.csv output.json")
    inp,out=map(Path,sys.argv[1:])
    with inp.open(newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=["username","role"]: sys.exit("Expected CSV header username,role")
        rows=list(reader)
    if not 1<=len(rows)<=200: sys.exit("Expected 1–200 accounts")
    seen=set()
    for r in rows:
        if set(r)!={"username","role"} or not isinstance(r["username"],str) or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,63}",r["username"]) or r["role"] not in ("soc","itops","red","mentor") or r["username"] in seen: sys.exit("Invalid or duplicate roster identity")
        seen.add(r["username"])
    if out.exists() or out.is_symlink():
        st=out.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode & 0o077: sys.exit("Existing credential file is not private")
        old=json.loads(out.read_text())
        if [(r["username"],r["role"]) for r in old]!=[(r["username"],r["role"]) for r in rows]: sys.exit("Batch differs; use a new output filename")
        print("Existing private batch reused.")
        return
    for r in rows: r["password"]=secrets.token_hex(24)
    fd=os.open(out,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"w") as f:
        json.dump(rows,f,indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    print("Private credential batch generated.")
if __name__=="__main__": main()
