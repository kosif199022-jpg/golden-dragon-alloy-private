import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from living_pen.story_workflow import build_plan, render_plan, plan_bytes, load_plan, validate

class StoryWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image,cls.plan=build_plan(Image.new('RGB',(40,64),(40,90,130)))
    def test_replay(self):
        np.testing.assert_array_equal(self.image,render_plan(self.plan))
    def test_stages(self):
        for i in range(6): self.assertEqual(render_plan(self.plan,i).shape,(64,40,3))
        self.assertTrue(np.all(render_plan(self.plan,0)==[238,233,225]))
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'plan.json'; p.write_bytes(plan_bytes(self.plan))
            np.testing.assert_array_equal(self.image,render_plan(load_plan(p)))
    def test_bad_hash(self):
        p=copy.deepcopy(self.plan); p['pixel_sha256']='0'*64
        with self.assertRaises(ValueError): render_plan(p)
    def test_bad_stage(self):
        p=copy.deepcopy(self.plan); p['stages'][0]['marks']=1
        with self.assertRaises(ValueError): validate(p)
    def test_bad_mark(self):
        p=copy.deepcopy(self.plan); p['marks'][-1][0]=-1
        with self.assertRaises(ValueError): validate(p)
    def test_stage_bounds(self):
        with self.assertRaises(ValueError): render_plan(self.plan,6)
    def test_seed(self):
        with self.assertRaises(ValueError): build_plan(Image.new('RGB',(32,32)),seed=-1)
