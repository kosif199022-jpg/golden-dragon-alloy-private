"""Mitch School painted pipeline, style gate and the two drawing fixes."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from living_pen import mitch_school as m
from living_pen import style_match as sm


class SDFTest(unittest.TestCase):
    def test_ellipsoid_sign(self):
        p = m.Prim("e", "ell", "g", "#ffffff", c=(0, 0, 0), r=(1, 0.5, 0.5))
        d = p.sdf(np.array([[0, 0, 0], [2, 0, 0], [0.99, 0, 0]], np.float32))
        self.assertLess(d[0], 0)
        self.assertGreater(d[1], 0)
        self.assertLess(abs(d[2]), 0.05)

    def test_round_cone_matches_sphere_ends(self):
        p = m.Prim("c", "cone", "g", "#ffffff", a=(0, 0, 0), b=(0, 1, 0), r1=0.3, r2=0.1)
        d = p.sdf(np.array([[0, -0.3, 0], [0, 1.1, 0], [0, 0.5, 0]], np.float32))
        np.testing.assert_allclose(d[:2], [0, 0], atol=1e-4)
        self.assertLess(d[2], 0)

    def test_bounding_cull_is_conservative(self):
        sc = m.baby_dragon()
        rng = np.random.default_rng(0)
        P = rng.uniform(-2, 2, (4000, 3)).astype(np.float32)
        fast, exact = sc.dist(P), sc.dist(P, exact=True)
        # culling may only differ far from the surface: it can never
        # report a surface (or interior) where the exact field has none
        differs = np.abs(fast - exact) > 1e-4
        self.assertTrue(np.all(exact[differs] > 0.02))
        self.assertTrue(np.all(fast[differs] >= 0.0799))
        near = exact < 0.05
        np.testing.assert_allclose(fast[near], exact[near], atol=1e-4)


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = m.render_layers(m.baby_dragon(), 180, 220)

    def test_every_book_stage_renders(self):
        for st in m.STAGES:
            im = m.compose(self.L, st)
            self.assertEqual(im.size, (180, 220), st)
            self.assertGreater(np.asarray(im).std(), 3, st)

    def test_silhouette_reads(self):
        rep = m.silhouette_report(self.L)
        self.assertTrue(rep["ok"], rep)

    def test_painted_values_and_variable_ink(self):
        rep = m.quality_report(self.L, m.compose(self.L, "final"))
        self.assertGreater(rep["value_range"], 0.5)          # light to core shadow
        self.assertGreater(rep["ink_weight_p90"], rep["ink_weight_p10"])  # thick/thin line

    def test_lines_are_coloured_not_black(self):
        a, col = m.ink_layer(self.L)
        sel = a > 0.6
        rgb = col[sel]
        self.assertGreater(float((rgb.max(1) - rgb.min(1)).mean()), 0.04)

    def test_principles_have_pages_and_critic(self):
        for p in m.principles():
            self.assertTrue(p["page"] > 0 and p["critic"].endswith("?"))


class StyleGateTest(unittest.TestCase):
    def test_reference_stats_are_numbers_only(self):
        ref = json.loads(Path("living_pen/MITCH_REFERENCE_STATS.json").read_text(encoding="utf-8"))
        self.assertEqual(set(ref["stats"]), set(sm.METRICS))
        for row in ref["stats"].values():
            self.assertTrue(all(isinstance(v, float) for v in row.values()))

    def test_compare_flags_out_of_band(self):
        ref = json.loads(Path("living_pen/MITCH_REFERENCE_STATS.json").read_text(encoding="utf-8"))["stats"]
        good = {k: v["median"] for k, v in ref.items()}
        self.assertTrue(sm.compare(good, ref)["ok"])
        bad = dict(good, sat_mean=0.99)
        res = sm.compare(bad, ref)
        self.assertFalse(res["ok"])
        self.assertEqual(res["fails"], ["sat_mean"])

    def test_flat_grey_blob_fails_the_gate(self):
        ref = json.loads(Path("living_pen/MITCH_REFERENCE_STATS.json").read_text(encoding="utf-8"))["stats"]
        img = Image.new("RGB", (200, 200), "white")
        a = np.asarray(img).copy()
        a[40:160, 50:150] = 128
        res = sm.compare(sm.measure(Image.fromarray(a)), ref)
        self.assertFalse(res["ok"])

    def test_character_matches_book_band(self):
        L = m.render_layers(m.baby_dragon(), 300, 366)
        res = m.style_gate(L)
        self.assertTrue(res["ok"], res["fails"])


class DrawingFixesTest(unittest.TestCase):
    def test_sharp_corner_rectangle_stays_inside(self):
        from living_pen.five_books.core_compat import compile_plan_compat, render_plan_cpu
        rect = [[40, 40, 1.0], [140, 40, 1.0], [140, 140, 1.0], [40, 140, 1.0], [40, 40, 1.0]]
        for corners, max_out in (("sharp", 4),):
            plan = compile_plan_compat(width=180, height=180, strokes=[{"points": rect, "width": 2.0, "corners": corners}])
            a = np.asarray(render_plan_cpu(plan).convert("L"), np.float32)
            ink = np.argwhere(a < 200)
            self.assertGreaterEqual(ink[:, 0].min(), 40 - max_out)
            self.assertLessEqual(ink[:, 0].max(), 140 + max_out)
        with self.assertRaises(ValueError):
            compile_plan_compat(strokes=[{"points": rect, "corners": "round"}])

    def test_gag_panels_do_not_overlap(self):
        from living_pen.five_books.cartoon_cinematography_school import gag_storyboard_plan
        from living_pen.five_books.core_compat import render_plan_cpu
        _, plan = gag_storyboard_plan(premise="x")
        a = np.asarray(render_plan_cpu(plan).convert("L"), np.float32)
        gutter = a[60:180, 159:169]          # between panel 1 (x<=156) and 2 (x>=172)
        self.assertGreater(gutter.min(), 200)

    def test_manga_jaw_keeps_cheeks(self):
        from living_pen.five_books.manga_planning_school import stylize_contour
        jaw = [[-1, 0, 1], [-0.8, 0.9, 1], [0, 1.4, 1], [0.8, 0.9, 1], [1, 0, 1]]
        out = np.asarray(stylize_contour(jaw, degree=1))
        # the styled contour must still pass near the cheek points
        for cheek in ((-0.8, 0.9), (0.8, 0.9)):
            self.assertLess(np.min(np.hypot(out[:, 0] - cheek[0], out[:, 1] - cheek[1])), 0.12)


class CLITest(unittest.TestCase):
    def test_write_gate_and_output(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "d.png"
            r = subprocess.run([sys.executable, "rose.py", "pen", "mitch", "stage", "--stage", "silhouette",
                                "--width", "120", "--height", "150", "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 3)
            self.assertFalse(out.exists())
            r = subprocess.run([sys.executable, "rose.py", "pen", "mitch", "stage", "--stage", "silhouette",
                                "--width", "120", "--height", "150", "--out", str(out), "--approve-write"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            with Image.open(out) as im:
                self.assertEqual(im.size, (120, 150))


if __name__ == "__main__":
    unittest.main()
