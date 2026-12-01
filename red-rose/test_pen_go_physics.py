import shutil
import unittest
from unittest.mock import patch
from living_pen import go_physics as g
from living_pen import workforce_director as w
from test_pen_workforce_director import sample

class GoPhysicsTests(unittest.TestCase):
    def test_reference(self):
        d=g.reference()
        self.assertIs(g.validate(d),d)
        self.assertEqual(len(d["frames"]),120)
        self.assertEqual(len(d["frames"][30]["particles"]),48)
        self.assertGreater(d["frames"][24]["light"],1000)
        self.assertNotEqual(d["frames"][60]["cape"],0)
    def test_tamper(self):
        d=g.reference()
        d["frames"][10]["particles"][0]["z"]=float("nan")
        with self.assertRaises(ValueError):g.validate(d)
    def test_gate(self):
        with patch.object(g.subprocess,"run") as p:
            with self.assertRaises(PermissionError):g.native()
            p.assert_not_called()
    def test_bundle(self):
        d=sample()
        d["physics"]=g.reference()
        self.assertIs(w.validate_bundle(d),d)
        d["physics"]["frames"].pop()
        with self.assertRaises(ValueError):w.validate_bundle(d)
    @unittest.skipUnless(shutil.which("go"),"Go compiler missing")
    def test_native(self):
        d,version=g.native(approved=True)
        self.assertIs(g.validate(d),d)
        self.assertTrue(version.startswith("go version"))
