import math, unittest
from living_pen.japanese_art import cubic,stitches,soft_rule,art_plan
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec

class JapaneseArtTests(unittest.TestCase):
    def test_cubic(self):
        p=cubic([(0,0),(0,1),(1,1),(1,0)])
        self.assertEqual((p[0],p[-1]),((0.,0.),(1.,0.)))
        self.assertIn((.5,.75),p)
    def test_tolerance(self):
        p=[(0,0),(0,1),(1,1),(1,0)]
        self.assertGreater(len(cubic(p,.001)),len(cubic(p,.02)))
    def test_stitches(self):
        s=stitches([(0,0),(.5,0),(.5,.5)],.1,.6)
        self.assertTrue(all(math.dist(*p)<=.060000001 for p in s))
        self.assertAlmostEqual(sum(math.dist(*p) for p in s),.6)
    def test_rule(self):
        p=(.2,.3);c=(0,0)
        self.assertEqual(soft_rule(p,c,1,45,0),p)
        self.assertAlmostEqual(math.dist(soft_rule(p,c,1,45,.5),c),math.dist(p,c))
        self.assertEqual(soft_rule((2,0),c,1,45,.5),(2.,0.))
    def test_invalid(self):
        with self.assertRaises(ValueError): cubic([(0,0)]*4,0)
        with self.assertRaises(ValueError): stitches([(0,0),(100,0)],.001)
        with self.assertRaises(ValueError): art_plan(float('nan'))
    def test_native(self):
        a=render_spec(compile_plan(**art_plan(0)))
        b=render_spec(compile_plan(**art_plan(.5)))
        self.assertEqual(a.shape,(512,512,3));self.assertTrue((a!=b).any())
    def test_deterministic(self): self.assertEqual(art_plan(.4),art_plan(.4))
