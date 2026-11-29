import unittest, tempfile, argparse, contextlib, io
from pathlib import Path
import numpy as np
from living_pen.magic_ink import CLIPS, pose, motion_plan, spring, two_bone, register

class MagicInkTests(unittest.TestCase):
    def test_clips(self):
        for clip in CLIPS:
            plan=motion_plan(clip)
            self.assertEqual(len(plan['frames']),120)
            for row in plan['frames']:
                self.assertTrue(any(row['contacts']))
                j=row['joints']
                for side in ('left','right'):
                    for a,b,l in [('hip','knee',148),('knee','ankle',100),('shoulder','elbow',98),('elbow','wrist',100)]:
                        self.assertAlmostEqual(np.linalg.norm(np.array(j[side+'_'+a])-j[side+'_'+b]),l,places=8)
            for a,b in zip(plan['frames'],plan['frames'][1:]):
                for i,s in enumerate(('left','right')):
                    if a['contacts'][i] and b['contacts'][i]: self.assertEqual(a['joints'][s+'_ankle'],b['joints'][s+'_ankle'])
    def test_endpoints(self):
        for clip in CLIPS: self.assertEqual(pose(clip,0)['joints'],pose(clip,1)['joints'])
    def test_spring(self):
        np.testing.assert_allclose(spring([2]*120),2)
        x=spring([0]*12+[10]*108);self.assertTrue(np.all(np.diff(x)>=-1e-10));self.assertLessEqual(x.max(),10);self.assertAlmostEqual(x[-1],10,places=6)
    def test_invalid(self):
        with self.assertRaises(ValueError): two_bone([0,0],[500,0],148,100)
        with self.assertRaises(ValueError): motion_plan('unknown')
        with self.assertRaises(ValueError): motion_plan('sway',fps=0)
    def test_repeatable(self): self.assertEqual(motion_plan('side-step'),motion_plan('side-step'))
    def test_cli(self):
        p=argparse.ArgumentParser();register(p.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            out=Path(d)/'clip.json'; args=p.parse_args(['magic-ink','sway','--out',str(out)])
            self.assertEqual(args.ext_func(args),3);self.assertFalse(out.exists())
            args.approve_write=True;self.assertEqual(args.ext_func(args),0);self.assertEqual(args.ext_func(args),1)
