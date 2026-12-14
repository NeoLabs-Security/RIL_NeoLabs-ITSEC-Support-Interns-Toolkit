import os, tempfile, unittest
from pathlib import Path
from portal import create_app,account,revoke
class PortalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=str(Path(self.tmp.name)/"db.sqlite")
        os.environ.update(CAPSTONE_DB=self.path,CAPSTONE_SECRET="x"*64)
        self.app=create_app()
        self.app.testing=True
        self.c=self.app.test_client()
        for r in ("soc","itops","red","mentor"):
            account(self.path,r+"-one",r,"test-only-password-"+r)
    def tearDown(self): self.tmp.cleanup()
    def csrf(self):
        with self.c.session_transaction() as s: return s["csrf"]
    def login(self,r):
        self.c.get("/login")
        return self.c.post("/login",data=dict(username=r+"-one",password="test-only-password-"+r,csrf=self.csrf()))
    def logout(self): self.c.post("/logout",data=dict(csrf=self.csrf()))
    def test_access(self):
        self.assertEqual(self.c.get("/cases/no").status_code,401)
        self.assertEqual(self.login("red").status_code,302)
        self.assertEqual(self.c.get("/cases/no").status_code,403)
        self.assertEqual(self.c.post("/cases",data=dict(csrf=self.csrf(),title="x",evidence="x")).status_code,403)
        revoke(self.path,"red-one")
        self.assertEqual(self.c.get("/").status_code,302)
    def test_offline_report(self):
        self.login("red")
        self.assertEqual(self.c.post("/exercise-reports",data=dict(csrf=self.csrf(),objective="A99",evidence="x")).status_code,400)
        self.assertEqual(self.c.post("/exercise-reports",data=dict(csrf=self.csrf(),objective="A01",evidence="offline-evidence-123")).status_code,302)
        self.assertIn(b"offline-evidence-123",self.c.get("/").data)
        self.logout(); self.login("soc")
        self.assertNotIn(b"offline-evidence-123",self.c.get("/").data)
        self.assertEqual(self.c.post("/exercise-reports",data=dict(csrf=self.csrf(),objective="A01",evidence="x")).status_code,403)
        self.logout(); self.login("mentor")
        self.assertIn(b"offline-evidence-123",self.c.get("/").data)
    def test_workflow(self):
        self.login("soc")
        self.assertEqual(self.c.post("/cases",data=dict(title="x",evidence="x")).status_code,403)
        self.assertEqual(self.c.post("/cases",data=dict(csrf=self.csrf(),title="x",evidence="alert-1")).status_code,302)
        from portal import connect
        with connect(self.path) as db: cid=db.execute("SELECT id FROM cases").fetchone()[0]
        endpoint="/cases/"+cid+"/advance"
        def advance(state): return self.c.post(endpoint,data=dict(csrf=self.csrf(),state=state,evidence="proof"))
        self.assertEqual(advance("triaged").status_code,403)
        self.logout(); self.login("itops")
        self.assertEqual(advance("approved").status_code,409)
        self.assertEqual(advance("triaged").status_code,302)
        self.assertEqual(advance("approved").status_code,403)
        self.logout(); self.login("mentor")
        self.assertEqual(advance("approved").status_code,302)
        self.logout(); self.login("itops")
        self.assertEqual(advance("contained").status_code,302)
        self.assertEqual(advance("recovered").status_code,302)
        self.logout(); self.login("soc")
        self.assertEqual(advance("verified").status_code,302)
        self.logout(); self.login("itops")
        self.assertEqual(advance("closed").status_code,302)
        self.assertEqual(self.c.get("/cases/"+cid).json["case"]["state"],"closed")
if __name__=="__main__": unittest.main()
