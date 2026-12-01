import argparse
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from living_pen import global_drawing as g

class GlobalDrawingTests(unittest.TestCase):
    def test_parabola(self):
        for worker in ("wenyan","lua","hsp"):
            p=g.normalize(worker,[i*i for i in range(17)])
            self.assertEqual(p[0],[.1,.1])
            self.assertEqual(p[-1],[.9,.9])
    def test_reject_wrong_values(self):
        for raw in ([0]*17,[float(i*i) for i in range(17)],None):
            with self.assertRaises(ValueError):g.normalize("lua",raw)
    def test_missing_profile_no_fallback(self):
        with TemporaryDirectory() as t:
            with self.assertRaises(FileNotFoundError):g.native("hsp",t)
    def test_unknown_worker(self):
        with self.assertRaises(ValueError):g.native("unknown")
    @patch("living_pen.global_drawing.native")
    def test_write_gate(self,m):
        p=argparse.ArgumentParser();g.register(p.add_subparsers(dest="action",required=True))
        a=p.parse_args(["global-draw","--worker","lua","--out","unused.png"])
        self.assertEqual(a.ext_func(a),3);m.assert_not_called()
