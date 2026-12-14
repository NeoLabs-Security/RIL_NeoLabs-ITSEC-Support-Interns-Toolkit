import tempfile,unittest,runpy,uuid,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta
from portal import initialize,connect,account
check=runpy.run_path(str(Path(__file__).with_name("accept-rehearsal.py")))["check"]
class RehearsalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=str(Path(self.tmp.name)/"portal.sqlite")
        initialize(self.db)
        for role in ("soc","itops","mentor"):
            account(self.db,role+"-test",role,"test-only-password-"+role)
        self.cid=str(uuid.uuid4())
        start=datetime(2026,12,14,10,tzinfo=timezone.utc)
        self.times=[(start+timedelta(minutes=i)).isoformat() for i in range(8)]
        states=("open","triaged","approved","contained","recovered","verified","closed")
        roles=("soc","itops","mentor","itops","itops","soc","itops")
        with connect(self.db) as db:
            db.execute("INSERT INTO cases VALUES(?,?,?)",(self.cid,"test rehearsal","closed"))
            for i,(s,r) in enumerate(zip(states,roles)):
                note="alert:123.1" if i==0 else "alert:123.2" if i==5 else "test evidence"
                db.execute("INSERT INTO history(case_id,state,actor,evidence,at) VALUES(?,?,?,?,?)",(self.cid,s,r+"-test",note,self.times[i+1]))
        common=dict(agent_id="001",agent_name="neolabs-capstone-vcc",artifact="phase6-check-20261214T100000Z-123.txt")
        self.manifest=dict(schema="neolabs-rehearsal-v1",alerts=[dict(common,alert_id="123.1",rule_id="554",event="added",timestamp=self.times[0]),dict(common,alert_id="123.2",rule_id="553",event="deleted",timestamp=self.times[4])])
    def tearDown(self): self.tmp.cleanup()
    def test_accept(self):
        self.assertEqual(check(self.db,self.cid,self.manifest)["status"],"PASS")
    def test_reject_bad_evidence(self):
        for key,val in (("artifact","phase6-check-20261214T100000Z-999.txt"),("timestamp",self.times[1]),("rule_id","110500"),("agent_id","000")):
            m=copy.deepcopy(self.manifest); m["alerts"][1][key]=val
            with self.assertRaises(ValueError): check(self.db,self.cid,m)
    def test_reject_incomplete_case(self):
        with connect(self.db) as db: db.execute("UPDATE cases SET state='recovered' WHERE id=?",(self.cid,))
        with self.assertRaises(ValueError): check(self.db,self.cid,self.manifest)
if __name__=="__main__": unittest.main()
