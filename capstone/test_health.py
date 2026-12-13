import unittest,tempfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from health import validate,load,store
class HealthTests(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/"portal.sqlite")
            self.assertTrue(all(r["status"]=="unknown" for r in load(p)))
            raw=dict(role="itops",observed_at=datetime.now(timezone.utc).isoformat(),disk_free_gib=10,memory_total_mib=4000,memory_available_mib=2000,services={"neolabs-portal":True})
            store(p,raw)
            self.assertEqual(next(r for r in load(p) if r["role"]=="itops")["status"],"healthy")
            old=dict(raw,observed_at=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat())
            with self.assertRaises(ValueError): store(p,old)
            with self.assertRaises(ValueError): validate(dict(raw,services={"arbitrary":True}))
            with self.assertRaises(ValueError): validate(dict(raw,memory_available_mib=5000))
    def test_stale(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/"portal.sqlite")
            store(p,dict(role="red",observed_at=(datetime.now(timezone.utc)-timedelta(minutes=16)).isoformat(),disk_free_gib=10,memory_total_mib=4000,memory_available_mib=2000,services={}))
            self.assertEqual(next(r for r in load(p) if r["role"]=="red")["status"],"stale")
if __name__=="__main__": unittest.main()
