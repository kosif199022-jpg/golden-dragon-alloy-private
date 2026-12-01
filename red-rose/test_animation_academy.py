import unittest,math
from living_pen.animation_academy import *
class MotionSchoolTest(unittest.TestCase):
    def test_volume(self):
        for s in (.4,.7,1,1.5,2.5):self.assertAlmostEqual(math.prod(squash(s)),1)
    def test_arc(self):
        p=[(0,0,0),(1,2,0),(2,2,0),(3,0,0)]
        self.assertEqual(arc(p,0),p[0]);self.assertEqual(arc(p,1),p[-1]);self.assertGreater(arc(p,.5)[1],1)
    def test_acting(self):
        self.assertLess(acting(.2)[0],0);self.assertGreater(acting(.7)[0],1);self.assertAlmostEqual(acting(1)[0],1)
        self.assertTrue(all(abs(acting(i/100)[1])<=.12 for i in range(101)))
    def test_balance(self):
        self.assertTrue(support([(0,2),(1,2)],[(0,1)])['balanced'])
        self.assertFalse(support([(2,2)],[(0,1)])['balanced'])
    def test_turnaround(self):
        self.assertAlmostEqual(head_landmarks(0)['nose']['xy'][0],0)
        self.assertGreater(head_landmarks(90)['nose']['xy'][0],1)
        self.assertFalse(head_landmarks(180)['nose']['visible'])
    def test_tone(self):
        self.assertGreater(tone((0,0,1),(0,0,1)),tone((1,0,0),(0,0,1)))
        self.assertGreater(tone((0,0,-1),(0,0,1)),tone((1,0,-.1),(0,0,1)))
    def test_grid(self):self.assertEqual(grid_transfer((2,3),(0,0,4,6),(10,20,8,12)),(14,26))
    def test_ticks(self):
        self.assertEqual(stable_ticks('hair',20),stable_ticks('hair',20));self.assertNotEqual(stable_ticks('hair',20),stable_ticks('cloth',20))
    def test_practice(self):
        self.assertEqual(len({practice(d)['day'] for d in range(1,366)}),365);self.assertEqual(practice(365)['difficulty'],5)
    def test_invalid(self):
        for f,args in [(squash,(0,)),(acting,(float('nan'),)),(tone,((0,0,0),(1,0,0))),(practice,(366,)),(support,([],[]))]:
            with self.assertRaises(ValueError):f(*args)

    def test_teacher_frames(self):
        from living_pen.description_plan import compile_plan
        for i in range(72):
            result=compile_plan(**study_plan(i))
            self.assertTrue(result['strokes'])
    def test_cli(self):
        import argparse,tempfile
        from pathlib import Path
        p=argparse.ArgumentParser();register(p.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'frame.json'
            a=p.parse_args(['animation-study','--frame','35','--out',str(f),'--approve-write'])
            self.assertEqual(a.ext_func(a),0)
            self.assertTrue(f.exists())
            self.assertEqual(a.ext_func(a),1)
