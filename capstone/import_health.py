#!/usr/bin/env python3
"""Mentor SSH only; accepts one snapshot on stdin. No portal upload endpoint."""
import json, os, sys
from health import store
path=os.environ.get("CAPSTONE_DB","")
if not os.path.isabs(path): sys.exit("Set CAPSTONE_DB to existing portal database path")
raw=sys.stdin.read(16385)
if len(raw)>16384: sys.exit("Snapshot too large")
store(path,json.loads(raw))
print("Health snapshot imported.")
