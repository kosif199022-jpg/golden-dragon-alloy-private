import math
import unittest
from unittest.mock import patch
from living_pen.language_lab import LESSONS, curriculum, run_lesson, sample_channel, validate

class LanguageLabTests(unittest.TestCase):
    def test_unique_channels(self):
        self.assertEqual(len({r["channel"] for r in curriculum()}),len(LESSONS))
    def test_bad_data(self):
        for a in ([0.0]*16,[math.nan]*16,[2.0]*16,[0.0,1.0]):
            with self.assertRaises(ValueError):validate(a,16,0,1)
    def test_bounds(self):
        for n in (0,15,721,True):
            with self.assertRaises(ValueError):run_lesson("camera",n)
    def test_no_fallback(self):
        with patch("living_pen.language_lab.shutil.which",return_value=None):
            with self.assertRaises(RuntimeError):run_lesson("cast")
    def test_python_real(self):
        r=run_lesson("camera",72)
        self.assertTrue(r["native_execution"])
        self.assertFalse(r["fallback"])
        self.assertEqual(len(r["values"]),72)
        self.assertGreater(sample_channel(r,36,0,72),.95)
        self.assertEqual(sample_channel(r,73,0,72),0)
    def test_interpolation(self):
        self.assertEqual(sample_channel({"values":[0,1]},5,0,10),.5)
