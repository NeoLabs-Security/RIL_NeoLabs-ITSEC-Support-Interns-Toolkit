"""Mentor-only local account administration."""
import argparse, getpass, os
from pathlib import Path
from portal import initialize, account, revoke, ROLES
def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="command",required=True)
    a=s.add_parser("create"); a.add_argument("username"); a.add_argument("role",choices=sorted(ROLES))
    r=s.add_parser("revoke"); r.add_argument("username")
    args=p.parse_args()
    path=os.environ.get("CAPSTONE_DB","")
    if not path or not Path(path).is_absolute(): p.error("Set absolute CAPSTONE_DB")
    os.umask(0o077)
    initialize(path)
    if args.command=="create":
        pw=getpass.getpass("Password (14+ characters): ")
        if pw!=getpass.getpass("Confirm: "): p.error("Passwords differ")
        account(path,args.username,args.role,pw)
    else: revoke(path,args.username)
    print("Account change recorded.")
if __name__=="__main__": main()
