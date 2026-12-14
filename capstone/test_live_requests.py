import json
from datetime import datetime,timezone
from test_portal import PortalTests
from portal import connect
class LiveRequestTests(PortalTests):
    def test_live_request_flow(self):
        self.login("red")
        def request(obj):return self.c.post("/live-requests",data={"csrf":self.csrf(),"objective":obj})
        self.assertEqual(request("A06").status_code,400)
        self.assertEqual(request("A03").status_code,302)
        self.assertEqual(request("A03").status_code,409)
        with connect(self.path) as d:rid=d.execute("SELECT id FROM live_requests").fetchone()[0]
        route="/live-requests/"+rid
        self.assertEqual(self.c.post(route+"/approve",data={"csrf":self.csrf()}).status_code,403)
        self.logout();self.login("soc")
        self.assertNotIn(rid.encode(),self.c.get("/").data)
        self.assertEqual(request("A01").status_code,403)
        self.logout();self.login("mentor")
        self.assertEqual(self.c.post(route+"/approve",data={"csrf":self.csrf()}).status_code,302)
        r={"status":"completed","mode":"benign_live_training","request_id":rid,"objective":"A03","observed_at":datetime.now(timezone.utc).isoformat(),"result":"training process"}
        def finish(x):return self.c.post(route+"/complete",data={"csrf":self.csrf(),"result":json.dumps(x)})
        self.assertEqual(finish(dict(r,objective="A01")).status_code,409)
        self.assertEqual(finish(r).status_code,302)
        self.assertEqual(finish(r).status_code,409)
        self.logout();self.login("red")
        self.assertIn(b"training process",self.c.get("/").data)
