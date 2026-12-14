import tempfile, unittest
from pathlib import Path
from provision import provision
from portal import connect, revoke
class ProvisionTests(unittest.TestCase):
    def test_repeat_and_conflict(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/"db.sqlite")
            rows=[dict(username="soc-demo",role="soc",password="a"*48),dict(username="itops-demo",role="itops",password="b"*48)]
            self.assertEqual(provision(p,rows),(2,0))
            self.assertEqual(provision(p,rows),(0,2))
            changed=[dict(username="new-demo",role="red",password="c"*48),dict(rows[0],role="mentor")]
            with self.assertRaises(ValueError): provision(p,changed)
            with connect(p) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM users").fetchone()[0],2)
            revoke(p,"soc-demo")
            with self.assertRaises(ValueError): provision(p,rows)
    def test_reject_invalid(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/"db.sqlite")
            r=dict(username="soc-demo",role="soc",password="a"*48)
            for rows in ([r,r],[dict(r,role="root")],[dict(r,password="short")]):
                with self.assertRaises(ValueError): provision(p,rows)
if __name__=="__main__": unittest.main()
