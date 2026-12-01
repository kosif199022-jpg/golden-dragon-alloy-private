import math,unittest
from fractions import Fraction
from living_pen.disney_acting import *
class ActingTests(unittest.TestCase):
    def test_calibration(self):
        self.assertTrue(all(v['pass'] for v in calibrate().values()))
    def test_direction(self):
        for i in range(101):
            t=i/100;self.assertAlmostEqual(look(t,-1)['pupil_x'],-look(t,1)['pupil_x'])
    def test_hold(self):
        for e in ('concern','resolve','relief'):
            self.assertEqual(attitude(0,e)['shoulders'],attitude(1,e)['shoulders'])
    def test_beats(self):
        for bpm in (73,97,137,181):
            for i,f in enumerate(beat_frames(bpm,24,1000)):self.assertLessEqual(abs(f-Fraction(i*1440,bpm)),Fraction(1,2))
    def test_retarget(self):
        p=[(0,0),(1,.5),(1,1.5)]
        for lengths in ((.7,.8),(1.4,.3)):
            for gain in (.7,1,1.3):
                q=retarget(p,lengths,gain)
                for a,b,L in zip(q,q[1:],lengths):self.assertAlmostEqual(math.dist(a,b),L)
    def test_framing(self):
        r=stage((.3,.3,.6,.8),(.7,.3,.9,.9),[(0,0,.5,.5),(0,0,1,1),(.2,.2,.7,.9)])
        self.assertEqual(r['visible'],1);self.assertEqual(r['safe'],1)
        self.assertEqual(r['overlap'],0)
    def test_invalid(self):
        for fn,args in [(look,(float('nan'),)),(beat_frames,(0,24,2)),(retarget,([(0,0),(0,0)],[1]))]:
            with self.assertRaises(ValueError):fn(*args)
    def test_portrait(self):
        from living_pen.description_plan import compile_plan
        for i in range(96):
            for corrected in (False,True):self.assertGreater(len(compile_plan(**portrait_plan(i,96,corrected))['strokes']),8)
    def test_hair_stays_outside_skull(self):
        # Regression 2026-12-01: the hair contour started inside the head ellipse and crossed the skull.
        for i in range(0,96,5):
            for corrected in (False,True):
                p=portrait_plan(i,96,corrected);head=p['strokes'][0]['points'];hair=p['strokes'][-1]['points']
                cx=sum(x for x,_ in head[:-1])/(len(head)-1);cy=sum(y for _,y in head[:-1])/(len(head)-1)
                rx=max(abs(x-cx) for x,_ in head);ry=max(abs(y-cy) for _,y in head)
                pts=hair+[((a[0]+b[0])/2,(a[1]+b[1])/2) for a,b in zip(hair,hair[1:])]
                for x,y in pts:self.assertGreaterEqual(((x-cx)/rx)**2+((y-cy)/ry)**2,1.02)
    def test_cli(self):
        import argparse,tempfile
        from pathlib import Path
        p=argparse.ArgumentParser();register(p.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as d:
            a=p.parse_args(['disney-acting','portrait','--out',str(Path(d)/'x.json'),'--approve-write'])
            self.assertEqual(a.ext_func(a),0);self.assertEqual(a.ext_func(a),1)
if __name__=='__main__':unittest.main()
