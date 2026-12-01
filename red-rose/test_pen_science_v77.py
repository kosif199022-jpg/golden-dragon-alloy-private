import json, math, subprocess, sys, unittest
from pathlib import Path
import numpy as np
from living_pen import science
from living_pen.science import (integrators as I, verlet_rope as V, ik, gait, rain, optics as O, curves as C,
                                randomness as R, ink_fluid as F, space3d as S)

HERE = Path(__file__).resolve().parent


class ScienceSelftests(unittest.TestCase):
    def test_every_module_selftest(self):
        r = science.selftest()
        bad = {k: v for k, v in r.items() if isinstance(v, dict) and "ok" in v and not v["ok"]}
        self.assertTrue(r["all_ok"], bad)

    def test_lessons_point_to_real_functions(self):
        data = science.lessons()
        self.assertGreaterEqual(len(data["lessons"]), 39)
        ids = [l["id"] for l in data["lessons"]]
        self.assertEqual(len(ids), len(set(ids)))
        for l in data["lessons"]:
            for key in ("equation", "source", "pen_use", "critic", "measured_by"):
                self.assertTrue(l[key].strip(), (l["id"], key))
            mod = __import__(f"living_pen.science.{l['module']}", fromlist=["x"])
            first = l["function"].split("/")[0].strip().split(".")[0]
            self.assertTrue(hasattr(mod, first), (l["id"], first))

    def test_cli(self):
        out = subprocess.run([sys.executable, "rose.py", "pen-science", "lesson", "S13"], cwd=HERE,
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)["module"], "gait")


class Integrators(unittest.TestCase):
    def test_critically_damped_no_overshoot(self):
        x, v = np.array([1.0]), np.array([0.0])
        xs = []
        for _ in range(240):
            x, v = I.critically_damped_follow(x, v, np.array([0.0]), 0.2, 1 / 60)
            xs.append(x[0])
        self.assertTrue(min(xs) >= -1e-12)
        x, v = I.critically_damped_follow(np.array([1.0]), np.array([0.0]), np.array([0.0]), 0.2, 0.2)
        self.assertAlmostEqual(x[0], 0.5, places=6)

    def test_stable_dt(self):
        self.assertAlmostEqual(I.stable_dt(10.0, 1.0), 0.2)
        with self.assertRaises(ValueError):
            I.stable_dt(0)


class Strands(unittest.TestCase):
    def test_root_follows_head(self):
        s = V.Strand((0, 0), n=8, length=0.4)
        for k in range(60):
            head = np.array([0.01 * k, 0.0])
            s.pin(0, head)
            s.step(1 / 60)
            if k == 8:  # while the head is starting to move, the tip lags behind it
                self.assertLess(s.p[-1][0], s.p[0][0] - 0.02)
        self.assertTrue(np.allclose(s.p[0], [0.59, 0.0]))

    def test_deterministic(self):
        a, b = V.Strand((0, 0)), V.Strand((0, 0))
        for _ in range(30):
            a.step(1 / 60, wind=(3, 0))
            b.step(1 / 60, wind=(3, 0))
        self.assertTrue(np.array_equal(a.p, b.p))


class IK(unittest.TestCase):
    def test_bend_side(self):
        j_ccw, _ = ik.two_bone((0, 0), (0, -0.7), 0.45, 0.42, bend=1)
        j_cw, _ = ik.two_bone((0, 0), (0, -0.7), 0.45, 0.42, bend=-1)
        self.assertGreater(j_ccw[0], 0)
        self.assertLess(j_cw[0], 0)

    def test_unreachable_is_straight_toward_target(self):
        j, e = ik.two_bone((0, 0), (0, -5), 0.45, 0.42)
        self.assertAlmostEqual(np.linalg.norm(e), 0.87, places=9)
        self.assertAlmostEqual(e[0], 0, places=6)


class Gait(unittest.TestCase):
    def test_min_jerk_boundary(self):
        h = 1e-6
        self.assertEqual(gait.min_jerk(0), 0)
        self.assertEqual(gait.min_jerk(1), 1)
        self.assertLess(abs(gait.min_jerk(h) / h), 1e-6)
        self.assertLess(abs((1 - gait.min_jerk(1 - h)) / h), 1e-6)

    def test_stride_matches_speed(self):
        w = gait.WalkCycle(speed=1.2, cadence=1.8)
        self.assertAlmostEqual(w.stride, 1.2 * 2 / 1.8)
        a = w.foot(0.0, 0)[0]
        b = w.foot(w.period, 0)[0]
        self.assertAlmostEqual(b[0] - a[0], w.stride)

    def test_rejects_running_stance(self):
        with self.assertRaises(ValueError):
            gait.WalkCycle(stance=0.4)


class Rain(unittest.TestCase):
    def test_bigger_drops_fall_faster(self):
        v = rain.terminal_velocity([0.5, 1, 2, 4])
        self.assertTrue(np.all(np.diff(v) > 0))
        self.assertAlmostEqual(float(rain.terminal_velocity(2.0)), 6.55, places=2)

    def test_ripple_front(self):
        r = np.linspace(0, 0.5, 2001)
        h = rain.ripple(r, 1.0)
        self.assertAlmostEqual(r[np.argmax(h)], 0.25, places=2)
        self.assertEqual(float(np.abs(rain.ripple(r, -0.1)).max()), 0.0)


class Optics(unittest.TestCase):
    def test_grazing_reflects_more(self):
        self.assertLess(O.fresnel_exact(1.0), O.fresnel_exact(0.2))
        self.assertAlmostEqual(O.fresnel_exact(0.0), 1.0)

    def test_wet_street_reflection_brightens_below(self):
        img = np.zeros((40, 30, 3))
        img[5:10, 12:18] = 1.0  # a lamp above the horizon
        out = O.wet_street_reflection(img, 20, wetness=1.0, view_cos=0.05)
        self.assertGreater(out[20:, 12:18].mean(), 0.05)
        self.assertTrue(np.array_equal(out[:20], img[:20]))

    def test_reflect_unit(self):
        r = O.reflect([1, -1, 0], [0, 1, 0])
        self.assertTrue(np.allclose(r, np.array([1, 1, 0]) / math.sqrt(2)))


class Curves(unittest.TestCase):
    def test_catmull_rom_interpolates(self):
        pts = np.array([[0, 0], [1, 2], [3, 1], [4, 3]], float)
        c = C.catmull_rom(pts, 8)
        for p in pts:
            self.assertLess(np.min(np.linalg.norm(c - p, axis=1)), 1e-9)


class Randomness(unittest.TestCase):
    def test_tremor_small_and_seeded(self):
        line = np.stack([np.linspace(0, 200, 300), np.zeros(300)], 1)
        a = R.tremor(line, 0.6, seed=4)
        self.assertLessEqual(np.abs(a[:, 1]).max(), 0.6)
        self.assertTrue(np.array_equal(a, R.tremor(line, 0.6, seed=4)))


class Ink(unittest.TestCase):
    def test_edge_darkening(self):
        t = F.InkTank(48)
        t.drop(24, 24, 5)
        e = t.edge_darkening()
        ring = e[24, 24 + 5] - t.ink[24, 24 + 5]
        centre = e[24, 24] - t.ink[24, 24]
        self.assertGreater(ring, centre)


class Space(unittest.TestCase):
    def test_slerp_unit(self):
        q0, q1 = S.quat_axis_angle([1, 0, 0], 0.3), S.quat_axis_angle([0, 1, 1], 2.5)
        for t in np.linspace(0, 1, 9):
            self.assertAlmostEqual(np.linalg.norm(S.slerp(q0, q1, t)), 1.0, places=12)


if __name__ == "__main__":
    unittest.main()
