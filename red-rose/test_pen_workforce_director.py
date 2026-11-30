import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from living_pen import workforce_director as w

def sample():
    import math
    return {"schema":"living-pen.workforce.v1",
            "ruby":w.radial.native_points(8),"javascript":w.radial.native_points(12),
            "nadesiko":w.spiral._reference(32),
            "tonyu":[dict(frame=i,hip=.5,left=math.sin(i),right=-math.sin(i)) for i in range(24)],
            "workers":{}}

class WorkforceTests(unittest.TestCase):
    def test_validate(self):
        d=sample()
        self.assertIs(w.validate_bundle(d),d)
        d["ruby"][0][0]=float("nan")
        with self.assertRaises(ValueError):w.validate_bundle(d)
    def test_bad_motion(self):
        d=sample()
        d["tonyu"][2]["frame"]=9
        with self.assertRaises(ValueError):w.validate_bundle(d)
    def test_approval(self):
        with patch.object(w.radial,"_execute") as p:
            with self.assertRaises(PermissionError):w.collect(".",".")
            p.assert_not_called()
        with self.assertRaises(PermissionError):w.run("x.mp4",".",".")
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.mp4";p.write_bytes(b"existing")
            with self.assertRaises(ValueError):w.run(p,".",".",approved=True)
            self.assertEqual(p.read_bytes(),b"existing")

    def test_catalog_distinguishes_research_from_native(self):
        from living_pen.workforce_catalog import inventory
        rows=inventory()['entries']
        names={x['name'] for x in rows}
        self.assertEqual(len(names),len(rows))
        self.assertGreater(len(rows),100)
        self.assertEqual(next(x for x in rows if x['name']=='Rust')['status'],'research-only')
        self.assertEqual(next(x for x in rows if x['name']=='Ruby')['status'],'bounded-native-adapter')
