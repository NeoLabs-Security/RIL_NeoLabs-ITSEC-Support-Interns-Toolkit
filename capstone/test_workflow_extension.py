import json,uuid
from datetime import datetime,timezone
from test_portal import PortalTests
class ExtensionTests(PortalTests):
    def test_handoff(self):
        f={"scenario":"operation-silent-signal","mode":"offline_fixture","capstone_signal":"c2_periodicity","event_id":str(uuid.uuid4()),"timestamp":datetime.now(timezone.utc).isoformat(),"host":"synthetic-vcc","synthetic":True}
        endpoint="/handoffs/"+f["event_id"]
        self.login("red")
        def submit(x): return self.c.post("/handoffs",data=dict(csrf=self.csrf(),fixture=json.dumps(x),notes="mentor-only note"))
        self.assertEqual(submit(dict(f,synthetic=False)).status_code,400)
        self.assertEqual(submit(f).status_code,302)
        self.assertEqual(submit(f).status_code,409)
        self.assertEqual(self.c.post(endpoint+"/publish",data=dict(csrf=self.csrf())).status_code,403)
        self.logout();self.login("soc")
        self.assertEqual(self.c.get(endpoint).status_code,403)
        self.logout();self.login("mentor")
        self.assertEqual(self.c.post(endpoint+"/publish",data=dict(csrf=self.csrf())).status_code,302)
        self.assertEqual(self.c.post(endpoint+"/publish",data=dict(csrf=self.csrf())).status_code,409)
        self.logout();self.login("soc")
        self.assertEqual(self.c.get(endpoint).json["reference"],"fixture:"+f["event_id"])
        self.assertNotIn("notes",self.c.get(endpoint).json)
        self.logout();self.login("itops")
        self.assertEqual(self.c.get(endpoint).status_code,403)
    def test_diagnostic(self):
        self.login("soc")
        self.c.post("/cases",data=dict(csrf=self.csrf(),title="test case",evidence="test"))
        from portal import connect
        with connect(self.path) as d: cid=d.execute("SELECT id FROM cases").fetchone()[0]
        endpoint="/cases/"+cid+"/diagnostics"
        self.assertEqual(self.c.post(endpoint,data=dict(csrf=self.csrf())).status_code,403)
        self.logout();self.login("itops")
        self.assertEqual(self.c.post(endpoint,data=dict(csrf=self.csrf())).status_code,302)
        r=self.c.get(endpoint).json["diagnostics"][0]
        self.assertTrue(r["reference"].startswith("diag:"))
        self.assertEqual(r["actor"],"itops-one")
        self.assertTrue(all(x["status"]=="unknown" for x in r["observations"]))
        self.logout();self.login("red")
        self.assertEqual(self.c.get(endpoint).status_code,403)
