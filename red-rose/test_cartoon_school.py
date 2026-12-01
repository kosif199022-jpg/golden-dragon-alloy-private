import unittest, math, argparse, tempfile
from pathlib import Path
from living_pen.cartoon_school import *
class Tests(unittest.TestCase):
    def test_geometry(self):
        for n in SOURCES:
            for t in (0,.5,1):
                p=lesson(n,t)
                self.assertGreater(len(p['strokes']),5)
                for s in p['strokes']:
                    self.assertTrue(all(0<=v<=1 for xy in s['points'] for v in xy))
                    self.assertTrue(all(math.dist(a,b)>1e-9 for a,b in zip(s['points'],s['points'][1:])))
    def test_grip(self):
        for t in (0,.25,.5,.75,1):
            a=(.42,.42);b=(lerp(.68,.61,t),lerp(.57,.37,t));e=elbow(a,b,.18,.18)
            self.assertAlmostEqual(math.dist(a,e),.18,places=8);self.assertAlmostEqual(math.dist(b,e),.18,places=8)
            r=grip(t)['strokes'];self.assertEqual(r[-3]['points'][-1],r[-2]['points'][1])
    def test_unreachable(self):
        with self.assertRaises(ValueError):elbow((0,0),(1,1),.1,.1)
    def test_face(self):
        self.assertEqual(expression(0,'fear'),expression(0,'neutral'))
        self.assertNotEqual(expression(1,'fear'),expression(1,'surprise'))
    def test_ink(self):
        p=[(.2,.3),(.4,.4),(.6,.3)];a=ink_polygon(p)
        self.assertEqual(a,ink_polygon(p));self.assertNotEqual(a,ink_polygon(p,stroke_id='other'))
        self.assertLess(math.dist(a[0],a[-1]),math.dist(a[1],a[-2]))
    def test_invalid(self):
        for n in SOURCES:
            with self.assertRaises(ValueError):lesson(n,float('nan'))
        with self.assertRaises(ValueError):ink_polygon([(.1,.2),(.1,.2),(.3,.4)])
