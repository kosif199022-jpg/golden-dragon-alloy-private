import argparse
import unittest
from unittest.mock import patch
from living_pen import compiled_curve as c

class CompiledCurveTests(unittest.TestCase):
    def test_endpoints(self):
        p=c.validate(c.reference(32),32)
        self.assertEqual(len(p),33)
        self.assertEqual(p[0],[.1,.8])
        self.assertEqual(p[-1],[.9,.8])
    def test_invalid_output(self):
        p=c.reference(32);p[1][0]+=1
        with self.assertRaises(ValueError): c.validate(p,32)
    def test_invalid_input(self):
        for w,n in (("rust",32),("c",0),("cpp",65),("c",True)):
            with self.assertRaises(ValueError): c.native(w,n)
    @patch("living_pen.compiled_curve.shutil.which",return_value=None)
    def test_no_silent_fallback(self,m):
        with self.assertRaises(FileNotFoundError): c.native()
    @patch("living_pen.compiled_curve.native")
    def test_permission(self,m):
        p=argparse.ArgumentParser();c.register(p.add_subparsers(dest="action",required=True))
        args=p.parse_args(["compiled-curve","--out","unused.png"])
        self.assertEqual(args.ext_func(args),3);m.assert_not_called()
