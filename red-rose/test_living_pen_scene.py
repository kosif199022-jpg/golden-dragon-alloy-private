import json
import unittest
from pathlib import Path

import numpy as np

from living_pen.scene import LivingPen


class SceneTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).parent / "living_pen" / "sample_rig_scene.json"
        self.spec = json.loads(path.read_text())

    def test_random_access_pose(self):
        scene = LivingPen(self.spec)
        start = scene.render_frame(0)
        self.assertFalse(np.array_equal(start, scene.render_frame(12)))
        np.testing.assert_array_equal(start, scene.render_frame(0))

    def test_reference_and_rig_composite(self):
        reference = np.full((128, 96, 3), 210, dtype=np.uint8)
        self.spec["layers"].insert(0, {"kind": "reference"})
        combined = LivingPen(self.spec).render_frame(12, reference)
        self.spec["layers"].pop()
        background = LivingPen(self.spec).render_frame(12, reference)
        self.assertGreater(np.abs(combined.astype(float) - background).sum(), 0)

    def test_duplicate_stroke_identity(self):
        marks = self.spec["layers"][0]["strokes"]
        marks.append(marks[0])
        with self.assertRaises(ValueError):
            LivingPen(self.spec)
