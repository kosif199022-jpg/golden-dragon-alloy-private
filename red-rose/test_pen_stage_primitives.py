import unittest
import numpy as np
from living_pen.stage_primitives import diffuse_step,transform_points,word_start_frames


class StagePrimitives(unittest.TestCase):
    def test_diffusion_mass_and_stability(self):
        a=np.zeros((9,9));a[0,0]=1
        for _ in range(50): a=diffuse_step(a,.24)
        self.assertAlmostEqual(float(a.sum()),1,places=12)
        self.assertGreaterEqual(float(a.min()),0)
        with self.assertRaises(ValueError): diffuse_step(a,.26)

    def test_rigid_translation(self):
        self.assertEqual(transform_points([[1,2],[3,4]],[[1,0],[0,1]],[5,-2]),[[6,0],[8,2]])

    def test_onset(self):
        values=[0,.024,.53,1.99]
        frames=word_start_frames(values,60)
        self.assertTrue(all(abs(f/60-x)<=.5/60+1e-12 for f,x in zip(frames,values)))
