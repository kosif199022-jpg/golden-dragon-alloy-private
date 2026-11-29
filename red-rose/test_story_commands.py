import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from living_pen.story_commands import register, frames
from living_pen.story_workflow import build_plan

class StoryCommandsTests(unittest.TestCase):
    def test_frames(self):
        a,p=build_plan(Image.new('RGB',(40,64),(40,90,130)))
        f=list(frames(p,12)); self.assertEqual(len(f),12)
        self.assertTrue(np.all(f[0]==[238,233,225])); np.testing.assert_array_equal(f[-1],a)
    def test_cli(self):
        parser=argparse.ArgumentParser(); register(parser.add_subparsers(dest='pen_action',required=True))
        def run(*argv):
            args=parser.parse_args(argv)
            with contextlib.redirect_stdout(io.StringIO()): return args.ext_func(args)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); ref=p/'ref.png'; Image.new('RGB',(32,48),(30,60,90)).save(ref)
            out=p/'out.png'; plan=p/'plan.json'; replay=p/'replay.png'
            self.assertEqual(run('draw',str(ref),'--out',str(out)),3); self.assertFalse(out.exists())
            self.assertEqual(run('draw',str(ref),'--out',str(out),'--approve-write'),0)
            self.assertEqual(run('draw',str(ref),'--out',str(out),'--approve-write'),1)
            self.assertEqual(run('story-plan',str(ref),'--out',str(plan),'--approve-write'),0)
            ref.unlink()
            self.assertEqual(run('story-replay',str(plan),'--out',str(replay),'--approve-write'),0)
            self.assertEqual(out.read_bytes(),replay.read_bytes())
