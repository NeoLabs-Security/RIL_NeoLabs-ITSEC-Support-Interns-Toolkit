import json,os,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from health_ingest import create_app
from health import load,EXPECTED
class IngestTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.p=Path(self.tmp.name)
        self.tokens={r:format(i+1,"064x") for i,r in enumerate(EXPECTED)}
        (self.p/"tokens.json").write_text(json.dumps(self.tokens))
        self.env=patch.dict(os.environ,{"HEALTH_STATE":str(self.p),"HEALTH_DB":str(self.p/"portal.sqlite")})
        self.env.start()
        self.c=create_app().test_client()
    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()
    def snapshot(self,role="soc",age=0):
        return {"role":role,"observed_at":(datetime.now(timezone.utc)-timedelta(seconds=age)).isoformat(),"disk_free_gib":10,"memory_available_mib":100,"memory_total_mib":200,"services":{s:True for s in EXPECTED[role]}}
    def send(self,role,data,token=None):
        return self.c.post("/snapshot/"+role,json=data,headers={"Authorization":"Bearer "+(token or self.tokens[role])})
    def test_auth_and_role_isolation(self):
        self.assertEqual(self.send("soc",self.snapshot(),self.tokens["red"]).status_code,401)
        self.assertEqual(self.send("soc",self.snapshot("vcc")).status_code,400)
        self.assertEqual(self.send("soc",self.snapshot()).status_code,200)
        self.assertEqual(self.c.get("/snapshot/soc").status_code,405)
    def test_older_and_malformed(self):
        self.assertEqual(self.send("soc",self.snapshot()).status_code,200)
        self.assertEqual(self.send("soc",self.snapshot(age=100)).status_code,400)
        self.assertEqual(self.send("soc",{}).status_code,400)
        rows=load(str(self.p/"portal.sqlite"))
        self.assertEqual(next(x for x in rows if x["role"]=="soc")["status"],"healthy")
        self.assertEqual(next(x for x in rows if x["role"]=="vcc")["status"],"unknown")
    def test_stale_stays_stale(self):
        self.assertEqual(self.send("soc",self.snapshot(age=1000)).status_code,200)
        rows=load(str(self.p/"portal.sqlite"))
        self.assertEqual(next(x for x in rows if x["role"]=="soc")["status"],"stale")
if __name__=="__main__": unittest.main()
