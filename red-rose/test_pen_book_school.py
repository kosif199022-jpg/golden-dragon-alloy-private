import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from living_pen import book_school as bs
from living_pen import book_exercises as bx
from living_pen.render import render_spec

HERE = Path(__file__).resolve().parent


class BookSchoolTests(unittest.TestCase):
    def test_curriculum_valid(self):
        self.assertTrue(bs.validate_lessons())
        self.assertGreaterEqual(len(bs.LESSONS), 60)
        self.assertEqual(sorted(bs.syllabus()), sorted(bs.LESSON_BY_ID))
        used = {s["book"] for L in bs.LESSONS for s in L["sources"] if s["book"] in bs.BOOKS}
        self.assertEqual(used, set(bs.BOOKS))  # every uploaded book teaches something

    def test_prereqs_come_first(self):
        order = {lid: i for i, lid in enumerate(bs.syllabus())}
        for L in bs.LESSONS:
            for p in L["prereq"]:
                self.assertLess(order[p], order[L["id"]])

    def test_no_book_text_only_paraphrase(self):
        # lessons carry page refs and short original text, never long excerpts
        for L in bs.LESSONS:
            for k in ("principle_ar", "practice_ar", "check_ar", "critic_ar"):
                self.assertLessEqual(len(L[k]), 600)
            self.assertTrue(all(set(s["pages"]) <= set("0123456789 ,-") for s in L["sources"] if s["book"] in bs.BOOKS))

    def test_every_exercise_is_served(self):
        for L in bs.LESSONS:
            if L["exercise"]:
                self.assertTrue(L["exercise"] in bx.all_exercises() or L["exercise"] in bx.EXISTING, L["exercise"])

    def test_routing(self):
        self.assertEqual(bs.lessons_for("ارسم بنت واقفة وقفة مرتاحة")[0]["id"], "FIG-07")
        self.assertEqual(bs.lessons_for("ظلل كورة")[0]["id"], "VAL-01")
        self.assertEqual(bs.lessons_for("draw a ball bouncing")[0]["id"], "ANI-01")
        self.assertEqual([h["id"] for h in bs.lessons_for("zzz")], ["OBS-01", "FRM-01", "VAL-01", "CMP-01"])
        with self.assertRaises(ValueError):
            bs.lessons_for("   ")

    def test_normalize_arabic(self):
        self.assertEqual(bs.normalize("أَحمـــد"), bs.normalize("احمد"))


class BookExerciseTests(unittest.TestCase):
    def test_all_render(self):
        for name in bx.all_exercises():
            spec, report = bx.exercise(name)
            if isinstance(spec, dict) and "raster" in spec:      # form painter exercises paint pixels directly
                self.assertIn(report["lesson"], bs.LESSON_BY_ID)
                self.assertTrue((bx.exercise(name)[0]["raster"] == spec["raster"]).all(), name)
                continue
            img = render_spec(spec)
            self.assertEqual(img.shape, (512, 512, 3), name)
            self.assertGreater(int((img.sum(axis=2) < 300).sum()), 100, name)
            self.assertIn(report["lesson"], bs.LESSON_BY_ID)
            self.assertEqual(bx.exercise(name)[0], spec)  # deterministic

    def test_measurements(self):
        _, r = bx.head_proportions()
        self.assertAlmostEqual(r["eye_line_ratio"], .5)
        self.assertEqual(len(set(r["thirds"])), 1)
        for fn in (bx.contrapposto, bx.balance_line):
            _, r = fn()
            self.assertTrue(r["tilts_opposite"]); self.assertTrue(r["plumb_inside_support"])
            self.assertFalse(any(r["twins"].values()))
        _, r = bx.bouncing_ball()
        self.assertLess(r["area_max_deviation"], 1e-9)
        _, r = bx.spacing_chart()
        self.assertGreater(r["middle_gap_over_end_gap"], 5)
        _, r = bx.tapered_strokes()
        self.assertTrue(r["all_strokes_tapered"])

    def test_twins_check(self):
        arm = [(.4, .2), (.3, .35), (.32, .5)]
        mirror = [(1 - x, y) for x, y in arm]
        self.assertEqual(bx.twins_check({"arm": (arm, mirror)}), {"arm": True})
        self.assertEqual(bx.twins_check({"arm": (arm, [(.6, .2), (.75, .3), (.8, .2)])}), {"arm": False})
        with self.assertRaises(ValueError):
            bx.twins_check({"arm": (arm, arm[:2])})

    def test_silhouette_check(self):
        import numpy as np
        img = np.full((50, 50, 3), (250, 245, 233), np.uint8)
        self.assertFalse(bx.silhouette_check(img)["ok"])
        img[10:20, 10:40] = 0
        self.assertEqual(bx.silhouette_check(img)["ink_fraction_of_box"], 1.0)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            bx.exercise("nope")
        with self.assertRaises(ValueError):
            bx.spacing_chart(2)


class SchoolCliTests(unittest.TestCase):
    def run_cli(self, *args, env=None):
        p = subprocess.run([sys.executable, str(HERE / "rose.py"), "pen", *args], cwd=HERE,
                           capture_output=True, text=True, env=env, timeout=120)
        return p.returncode, json.loads(p.stdout)

    def test_draw_requires_approval_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "x.png")
            code, res = self.run_cli("school", "draw", "bouncing-ball", "--out", out)
            self.assertEqual(code, 3); self.assertFalse(os.path.exists(out))
            code, res = self.run_cli("school", "draw", "bouncing-ball", "--out", out, "--approve-write")
            self.assertEqual(code, 0); self.assertTrue(res["ok"]); self.assertTrue(os.path.exists(out))
            code, res = self.run_cli("school", "draw", "bouncing-ball", "--out", out, "--approve-write")
            self.assertEqual(code, 1); self.assertFalse(res["ok"])

    def test_show(self):
        code, res = self.run_cli("school", "show", "FIG-07")
        self.assertEqual(code, 0); self.assertEqual(res["lesson"]["id"], "FIG-07")



class ThirdBatchTests(unittest.TestCase):
    def test_new_books_teach_and_validate(self):
        self.assertTrue(bs.validate_lessons())
        self.assertGreaterEqual(len(bs.LESSONS), 180)
        for book in ("enc", "hirata", "bible"):
            self.assertGreaterEqual(sum(any(s["book"] == book for s in L["sources"]) for L in bs.LESSONS), 8)
        ids = [r["id"] for r in bs.lessons_for("وش دهشة وايد ماسك بوكيه ورد")]
        self.assertIn("CAR-17", ids)
        self.assertIn("CAR-12", ids)

    def test_surprise_keeps_mouth_smaller_than_eye(self):
        from living_pen import cartoon_devices as cd
        s0, s1 = cd.surprise(0), cd.surprise(1)
        self.assertGreater(s1["eye_open"], s0["eye_open"])
        self.assertLess(s1["pupil_scale"], 1)
        self.assertGreater(s1["pupil_converge"], 0)
        self.assertLess(s1["mouth_radius"], s1["eye_open"])
        self.assertFalse(s1["teeth"])
        with self.assertRaises(ValueError):
            cd.surprise(1.5)

    def test_action_lines_never_touch_the_form(self):
        import math
        from living_pen import cartoon_devices as cd
        lines = cd.action_lines((100, 100), 40, 70, 12)
        self.assertEqual(len(lines), 12)
        lengths = set()
        for a, b in lines:
            self.assertGreater(math.dist(a, (100, 100)), 40)
            self.assertLessEqual(math.dist(b, (100, 100)), 70 * 1.2)
            lengths.add(round(math.dist(a, b), 2))
        self.assertGreater(len(lengths), 6)
        self.assertEqual(lines, cd.action_lines((100, 100), 40, 70, 12))
        with self.assertRaises(ValueError):
            cd.action_lines((0, 0), 50, 40)

    def test_heart_splash_and_grip_geometry(self):
        from living_pen import cartoon_devices as cd
        h = cd.heart(0, 0, 32)
        xs, ys = [p[0] for p in h], [p[1] for p in h]
        self.assertAlmostEqual(max(xs), -min(xs), places=6)
        self.assertGreater(max(ys), 0)                      # the point is below the centre (y grows downward)
        self.assertLess(abs(xs[ys.index(max(ys))]), 1e-6)
        arcs, alpha = cd.splash(10, 50, 8, .5)
        self.assertEqual(len(arcs), 3)
        self.assertTrue(all(p[1] <= 50 for arc in arcs for p in arc))   # nothing below the ground
        self.assertAlmostEqual(alpha, .5)
        g = cd.grip((0, 0), (0, 1), 20)
        self.assertEqual(len(g), 4)
        self.assertTrue(all(a[0] == 0 for a in g))          # fingers step along the stem
        self.assertGreater(g[0][2], g[-1][2])               # and taper toward the little finger
        self.assertGreater(g[0][2], 10)                     # each finger spans past the stem's half width

    def test_focus_wash_raises_focus_score(self):
        import numpy as np
        from living_pen import cartoon_devices as cd
        rng = np.random.default_rng(1)
        img = rng.random((120, 90, 3)).astype(np.float32)
        box = (30, 40, 60, 80)
        before = cd.focus_score(img, box)
        washed = cd.focus_wash(img, (45, 60), (18, 24), .6)
        self.assertGreater(cd.focus_score(washed, box), before * 1.08)
        self.assertTrue(np.allclose(washed[60, 45], img[60, 45]))      # the subject itself is untouched
        with self.assertRaises(ValueError):
            cd.focus_score(img, (0, 0, 90, 120))


class ToonGuideTests(unittest.TestCase):
    def test_lessons(self):
        self.assertTrue(bs.validate_lessons())
        self.assertGreaterEqual(len(bs.LESSONS), 190)
        self.assertIn("STY-22", [r["id"] for r in bs.lessons_for("تشطيب سل قديم و grain")])

    def test_ink_polygon_swells_and_tapers(self):
        import math
        from living_pen import toon_ink as ti
        pts = [(0, 0), (40, 10), (90, 0), (140, 20)]
        poly = ti.ink_polygon(pts, 6, seed=3)
        self.assertEqual(poly, ti.ink_polygon(pts, 6, seed=3))
        self.assertNotEqual(poly, ti.ink_polygon(pts, 6, seed=4))
        n = len(poly) // 2
        widths = [math.dist(poly[i], poly[-1 - i]) for i in range(n)]
        self.assertLess(widths[0], .5)                         # pointed ends
        self.assertLess(widths[-1], .5)
        mid = widths[n // 4: 3 * n // 4]
        self.assertGreater(max(mid) / min(mid), 1.25)          # pressure swell, not an even line
        self.assertLess(max(widths), 6 * 1.6)
        with self.assertRaises(ValueError):
            ti.ink_polygon([(0, 0), (0, 0)], 3)

    def test_tick_rows_are_short(self):
        import math
        from living_pen import toon_ink as ti
        ticks = ti.tick_row((0, 0), (100, 0), 6, 4, seed=1)
        self.assertEqual(len(ticks), 17)
        self.assertTrue(all(math.dist(a, b) <= 4 * 1.26 for a, b in ticks))

    def test_finish(self):
        import numpy as np
        from living_pen import toon_ink as ti
        img = np.zeros((96, 64, 3), np.float32)
        img[:, 32:] = .8
        img[40:56, 10:20] = [.85, .15, .15]
        out = ti.old_cartoon_finish(img, frame=5)
        self.assertTrue(np.array_equal(out, ti.old_cartoon_finish(img, frame=5)))
        dark = out[48, 4]
        self.assertGreater(dark.max(), .02)                   # blacks lifted
        self.assertGreater(dark[0], dark[2])                  # toward brown, not navy
        lum = out @ np.array([.299, .587, .114], np.float32)
        self.assertGreater(lum[48, 34], lum[48, 50] + .005)   # pale rim beside the edge (unsharp)
        g = out[60:90, 40:60]
        self.assertLess(float(np.abs(g[..., 0] - g[..., 1] - (g[..., 0] - g[..., 1]).mean()).max()), .02)  # grain is luma only
        with self.assertRaises(ValueError):
            ti.old_cartoon_finish(img[..., 0])

    def test_caption_alpha(self):
        from living_pen import toon_ink as ti
        self.assertEqual([ti.caption_alpha(f, 10, 20) for f in (9, 10, 12, 13, 19, 20)], [0, .45, .45, 1, 1, 0])


class FigureCanonTests(unittest.TestCase):
    def test_lessons(self):
        self.assertTrue(bs.validate_lessons())
        self.assertGreaterEqual(len(bs.LESSONS), 198)
        self.assertIn("ANI-24", [r["id"] for r in bs.lessons_for("خط الحركة line of action")])

    def test_landmarks_real_quarters(self):
        from living_pen import figure_canon as F
        m = F.landmarks(800, 8, "male")
        self.assertAlmostEqual(m["chin"], 100)
        self.assertAlmostEqual(m["crotch"], 400)
        self.assertAlmostEqual(m["knee"], 600)
        self.assertAlmostEqual(m["shoulder_width"], 200)
        f = F.landmarks(800, 8, "female")
        self.assertGreater(f["hip_width"], f["shoulder_width"])
        with self.assertRaises(ValueError):
            F.landmarks(800, 12)

    def test_head_lines(self):
        from living_pen import figure_canon as F
        r = F.head_lines(0, 100, 80)
        self.assertAlmostEqual(r["eye"], 50)
        self.assertAlmostEqual(r["eye_width"], 16)
        self.assertLess(F.head_lines(0, 100, 80, "adult_cartoon")["eye"], 50)
        self.assertGreater(F.head_lines(0, 100, 80, "cute")["eye"], 50)
        self.assertLess(r["ear_top"], r["ear_bottom"])

    def test_line_of_action(self):
        from living_pen import figure_canon as F
        self.assertEqual(F.line_of_action([(0, 0), (0, 50), (0, 100)])["kind"], "straight")
        self.assertEqual(F.line_of_action([(0, 0), (12, 40), (14, 60), (0, 100)])["kind"], "C")
        self.assertEqual(F.line_of_action([(0, 0), (8, 25), (0, 50), (-8, 75), (0, 100)])["kind"], "S")

    def test_balance_twins_shape(self):
        from living_pen import figure_canon as F
        self.assertTrue(F.balance((5, 0), [0, 10])["inside"])
        self.assertFalse(F.balance((30, 0), [0, 10])["inside"])
        self.assertTrue(F.twins([(-10, 0), (-12, 50), (-12, 100)], [(10, 0), (12, 50), (12, 100)]))
        self.assertFalse(F.twins([(-10, 0), (-12, 50), (-12, 100)], [(10, 0), (25, 45), (20, 90)]))
        import math
        circle = [(math.cos(a), math.sin(a)) for a in [i * math.tau / 32 for i in range(32)]]
        self.assertEqual(F.shape_language(circle)["kind"], "round")
        self.assertEqual(F.shape_language([(0, 0), (10, 0), (10, 10), (0, 10)])["kind"], "square")
        self.assertEqual(F.shape_language([(0, 0), (10, 0), (5, 30)])["kind"], "pointed")

    def test_report(self):
        from living_pen import figure_canon as F
        r = F.proportion_report({"crown": 0, "chin": 100, "sole": 600, "crotch": 330}, "stylized")
        self.assertEqual(r["reads_as"], "stylized")
        self.assertAlmostEqual(r["heads"], 6.0)

if __name__ == "__main__":
    unittest.main()


class KitLessonTests(unittest.TestCase):
    def test_kits_cited_and_style_track(self):
        kits = {s["book"] for L in bs.LESSONS for s in L["sources"] if s["book"].startswith("kit:")}
        self.assertGreaterEqual(len(kits), 10)
        self.assertTrue(kits <= set(bs.KITS))
        self.assertGreaterEqual(sum(L["track"] == "style" for L in bs.LESSONS), 13)
        self.assertEqual(bs.lesson_card("STY-03")["sources"][0]["title"], bs.KITS["kit:islamic-2d"])

    def test_kit_routing(self):
        self.assertEqual(bs.lessons_for("ريل دعاء فيه قصة صحابي")[0]["id"], "STY-03")
        self.assertEqual(bs.lessons_for("دايرة حمرا على كلمة")[0]["id"], "STY-04")
        self.assertEqual(bs.lessons_for("شخصية بترمش")[0]["id"], "STY-08")

    def test_kit_measurements(self):
        _, r = bx.expression_sheet(); self.assertTrue(r["all_distinct"])
        _, r = bx.speech_balloons(); self.assertTrue(r["tails_point_at_speaker"])
        _, r = bx.shoulder_girdle(); self.assertTrue(r["shoulder_crest_rises"])
        self.assertAlmostEqual(bx.girdle_pose(120)["scapular_rotation_deg"], 30)
        _, r = bx.hand_annotation()
        self.assertTrue(8 <= r["frames"] <= 15 and r["underline_starts_right"] and r["max_relative_jitter"] < .04)
        _, r = bx.line_boil(); self.assertTrue(r["frames_differ"]); self.assertLess(r["max_deviation"], .01)
        _, r = bx.spring_curves(); s = r["springs"]
        self.assertGreater(s["playful"]["overshoot"], .05); self.assertLessEqual(s["heavy"]["overshoot"], .001)
        self.assertLess(s["snappy"]["t95"], s["heavy"]["t95"])
        self.assertAlmostEqual(bx.pop_scale(.6), 1.05); self.assertAlmostEqual(bx.pop_scale(1), 1.0)
        _, r = bx.view_angle(); self.assertTrue(r["views_match"])
        self.assertEqual(bx.view_for_angle(0, 100)["view"], "side")
        self.assertEqual(bx.view_for_angle(10, 200)["view"], "back")
        _, r = bx.idle_schedule_sheet(); self.assertTrue(r["no_frame_zero"] and r["no_shared_frames"])
        bad = bx.staging_check([{"name": "a", "x": .2}, {"name": "b", "x": .25}], [.15], .1)
        self.assertFalse(bad["ok"])
        _, r = bx.staging_sheet(); self.assertTrue(r["ok"])
        with self.assertRaises(ValueError):
            bx.speed_lines("zigzag")
        with self.assertRaises(ValueError):
            bx.annotation_path(frames=30)

    def test_analysis_tools(self):
        import numpy as np
        img = np.zeros((40, 50, 3), np.uint8); img[:, :25] = (200, 40, 40); img[:, 25:] = (30, 60, 200)
        pal = bx.palette(img, 2)["swatches"]
        self.assertEqual({tuple(s["rgb"]) for s in pal}, {(200, 40, 40), (30, 60, 200)})
        grad = np.tile(np.linspace(0, 255, 100, dtype=np.uint8), (10, 1))
        arr, rep = bx.value_map(grad, 5)
        self.assertEqual(arr.shape, (10, 100, 3)); self.assertEqual(len(rep["share"]), 5)
        self.assertLess(int(arr[0, 0, 0]), int(arr[0, -1, 0]))  # dark input -> dark band


class AlgorithmTests(unittest.TestCase):
    def setUp(self):
        from living_pen import book_algorithms as A
        self.A = A

    def test_ik(self):
        r = self.A.solve_2bone_ik((0, 0), (1.2, .5), 1, 1)
        self.assertTrue(r["reached"])
        import math
        self.assertAlmostEqual(math.dist((0, 0), r["joint"]), 1, places=6)
        self.assertAlmostEqual(math.dist(r["joint"], (1.2, .5)), 1, places=6)
        far = self.A.solve_2bone_ik((0, 0), (5, 0), 1, 1)
        self.assertFalse(far["reached"]); self.assertAlmostEqual(far["end"][0], 2, places=5)
        with self.assertRaises(ValueError):
            self.A.solve_2bone_ik((0, 0), (1, 0), 0, 1)

    def test_balance_and_mass(self):
        self.assertAlmostEqual(sum(self.A.SEGMENT_MASS.values()) + sum(
            self.A.SEGMENT_MASS[k] for k in ("upper_arm", "forearm", "hand", "thigh", "shank", "foot")), 1, places=3)
        for kind in ("contrapposto", "balance"):
            self.assertTrue(self.A.balance_check(bx._stick_pose(kind))["balanced"], kind)
        P = dict(bx._stick_pose("balance"), support=(.3, .92))
        self.assertFalse(self.A.balance_check(P)["balanced"])

    def test_expression_blend(self):
        self.assertEqual(self.A.blend_expression({"anger": 1}), self.A.MOOD_VECTORS["anger"])
        mid = self.A.blend_expression({"neutral": 1, "anger": 1})
        self.assertAlmostEqual(mid[0], -.0175)
        with self.assertRaises(ValueError):
            self.A.blend_expression({"rage": 1})

    def test_rdp_and_ou(self):
        line = [(i / 10, 0) for i in range(11)]
        self.assertEqual(self.A.rdp(line, .01), [(0, 0), (1, 0)])
        _, r = bx.exercise("simplify-degrees")
        pts = [d["points"] for d in r["degrees"]]
        self.assertEqual(pts, sorted(pts, reverse=True))
        wander = self.A.ou_seeking_line(line, sigma=.01, seed=2)
        self.assertLess(max(abs(y) for _, y in wander), .1)

    def test_180_rule(self):
        r = self.A.line_of_action((0, 0), (1, 0), [(.5, 1), (.2, .5), (.5, -1)])
        self.assertEqual(r["crossing_shots"], [2]); self.assertEqual(r["repaired"][2], (.5, 1))
        self.assertTrue(self.A.line_of_action((0, 0), (1, 0), [(.5, 1), (.9, 2)])["valid"])
        with self.assertRaises(ValueError):
            self.A.line_of_action((0, 0), (0, 0), [(1, 1)])

    def test_darks_and_quadrants(self):
        r = self.A.complementary_darks([200, 60, 40])
        self.assertTrue(r["never_pure_black"])
        lum = [sum(c) for c in r["darks"]]
        self.assertEqual(lum, sorted(lum, reverse=True))
        import numpy as np
        img = np.full((20, 20, 3), 255, np.uint8); img[:10, :10] = 0
        q = self.A.quadrant_mass(img)
        self.assertEqual(q["quadrants"][0], 1.0); self.assertEqual(q["balance"], 0.0)

    def test_reference_hatching_follows_value(self):
        import numpy as np
        yy, xx = np.mgrid[0:120, 0:120] / 120.
        u, v = (xx - .5) / .36, (yy - .5) / .36
        q = u * u + v * v; w = np.sqrt(np.clip(1 - q, 0, 1))
        img = np.where(q < 1, 30 + 215 * np.clip(-.55 * u - .6 * v + .58 * w, 0, 1), 240).astype(np.uint8)
        spec, r = self.A.reference_hatching(img)
        self.assertGreater(r["strokes"], 50)
        out = render_spec(spec)
        lit = out[160:200, 160:200].mean(); dark = out[310:350, 310:350].mean()   # lit upper-left vs shadow side
        self.assertGreater(lit, dark)
        with self.assertRaises(ValueError):
            self.A.reference_hatching(np.full((40, 40), 200, np.uint8))


class DeepReadTests(unittest.TestCase):
    """Third pass over the books: dialogue sync, stagger, growth, contact shadow, eye pairs."""
    from living_pen import book_deep as D

    def test_new_tracks_and_lessons(self):
        for lid in ("ANI-18", "FIG-21", "STO-02", "NAT-04", "FRM-10", "CMP-08"):
            self.assertIn(lid, bs.LESSON_BY_ID)
        self.assertIn("story", bs.TRACKS); self.assertIn("nature", bs.TRACKS)
        self.assertGreaterEqual(len(bs.LESSONS), 130)
        self.assertEqual(bs.lessons_for("ليب سينك لشخصية بتتكلم")[0]["id"], "ANI-18")

    def test_lip_sync_rules(self):
        r = self.D.lip_sync_schedule([(0, "m"), (0.02, "a"), (0.3, "o"), (0.5, "p"), (0.52, "e")], 24, "strong")
        closed = [k for k in r["keys"] if k["shape"] == "closed"]
        self.assertEqual(closed[0]["frame"], 0)                       # on the sound, not ahead
        self.assertGreaterEqual(r["min_closed_hold"], 2)
        self.assertTrue(all(a["for_frame"] - a["frame"] <= 5 for a in r["body_accents"]))
        self.assertEqual(r["body_accents"][1], {"frame": 2, "for_frame": 7})
        self.assertTrue(r["end_keeps_last_shape"])
        with self.assertRaises(ValueError):
            self.D.lip_sync_schedule([(0, "q")])
        with self.assertRaises(ValueError):
            self.D.lip_sync_schedule([(0, "a")], strength="loud")

    def test_stagger_and_vibration(self):
        self.assertEqual(self.D.stagger_sequence(4, 9), [4, 5, 4, 5, 6, 5, 6, 7, 6, 7, 8, 7, 8, 9])
        pts, gap = self.D.vibration_positions(10, .4, .02)
        self.assertGreater(gap, .01)
        self.assertGreater(pts[-1][0], pts[0][0])
        with self.assertRaises(ValueError):
            self.D.stagger_sequence(4, 5)

    def test_growth_factors(self):
        a, b = self.D.growth_proportions(0), self.D.growth_proportions(1)
        self.assertAlmostEqual(b["head"] / a["head"], 2); self.assertAlmostEqual(b["torso"] / a["torso"], 3)
        self.assertAlmostEqual(b["arms"] / a["arms"], 4); self.assertAlmostEqual(b["legs"] / a["legs"], 5)
        self.assertAlmostEqual(a["heads_tall"], 4, places=1)
        self.assertGreater(b["heads_tall"], 6.5); self.assertEqual(b["eye_axis_from_top"], .5)

    def test_shadow_and_eyes(self):
        lo, hi = self.D.contact_shadow(.3, 0), self.D.contact_shadow(.3, .4)
        self.assertGreater(lo["width"], hi["width"]); self.assertGreater(lo["opacity"], hi["opacity"])
        self.assertEqual(hi["x"], .3)
        for tilt in (-35, 0, 12):
            self.assertAlmostEqual(self.D.eye_pair(.5, .5, tilt, .2)["angle_to_axis_deg"], 90)
        for name in ("lip-sync", "stagger-vibration", "age-growth", "contact-shadow", "eye-pair-tilt"):
            _, r = bx.exercise(name)
            self.assertIn(r["lesson"], bs.LESSON_BY_ID)


class MediaV78Tests(unittest.TestCase):
    """V78 ideas rebuilt natively: Kubelka-Munk, bristle brush, Verlet chain, SDF values, balloon words."""
    from living_pen import book_media as M

    def test_km_round_trip_and_darks(self):
        import numpy as np
        r = np.array([.2, .5, .8])
        self.assertTrue(np.allclose(self.M.reflect(self.M.ks(r)), r, atol=1e-9))
        mid = self.M.km_mix({"ultramarine": .5, "burnt_sienna": .5})["rgb"]
        a, b = self.M.km_mix({"ultramarine": 1})["rgb"], self.M.km_mix({"burnt_sienna": 1})["rgb"]
        self.assertLess(sum(mid), sum((x + y) / 2 for x, y in zip(a, b)))
        with self.assertRaises(ValueError):
            self.M.km_mix({"unobtainium": 1})

    def test_bristle_dry_brush(self):
        out, r = self.M.bristle_stroke([(10, 40, 1), (380, 40, .8)], 80, 400)
        self.assertGreater(r["dry_skips"], 0)
        self.assertGreater(out[:, 10:60].mean(), out[:, 330:380].mean())   # full at the start, dry at the end

    def test_verlet_and_balloon(self):
        ch = self.M.VerletChain((0, 0), links=8, length=10)
        for _ in range(40):
            ch.step(wind=.3, collider=((5, 40), 12))
        self.assertLess(ch.stretch(), .05)
        self.assertFalse(self.M.balloon_ok(" ".join(["kalam"] * 19))["ok"])
        self.assertTrue(self.M.balloon_ok("ana gay")["better"])

    def test_sdf_five_values(self):
        _, r = bx.exercise("sdf-five-values")
        self.assertTrue(r["all_five"])
        for name in ("km-darks", "verlet-hair"):
            self.assertIn(bx.exercise(name)[1]["lesson"], bs.LESSON_BY_ID)


class FormPainterTests(unittest.TestCase):
    """Workshop 2026-11-30: how the pen reached the Disney-style lake girl (forms, Disney eye, measuring, layers)."""
    from living_pen import form_painter as F

    def test_form_sphere_is_volume_not_line(self):
        _, r = bx.exercise("form-sphere")
        self.assertTrue(r["forms_not_lines"])
        self.assertGreater(r["lit"], r["shadow"] + .12)
        self.assertGreater(r["darkest_inside"], .2)          # no black outline inside the form

    def test_disney_eye_construction(self):
        spec, r = bx.exercise("disney-eye")
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["lid_covers_iris_top"])
        self.assertEqual(spec["raster"].ndim, 3)
        cv = self.F.FormCanvas(120, 90, 1.0, bg="#F2B48E")
        closed = self.F.disney_eye(cv, [(14, 50), (40, 24), (82, 26), (100, 52)], [(100, 52), (60, 75), (14, 50)],
                                   iris=(60, 39), r=21, blink=1.0)
        self.assertFalse(closed["open"])

    def test_measure_tools(self):
        from PIL import Image
        ref = Image.new("RGB", (200, 200), (90, 120, 150))
        g = self.F.ref_grid(ref, (0, 0, 200, 200), step=50, scale=1)
        self.assertEqual(g.size, (200, 200))
        self.assertEqual(g.getpixel((100, 125)), (255, 0, 0))   # x=100 line is the red hundred line
        cv = self.F.FormCanvas(200, 200, 1.0, bg="#000000")
        cv.flat(self.F.ellipse(100, 100, 40, 40), "#FFFFFF")
        ov, rep = self.F.silhouette_overlay(Image.fromarray(cv.array()), (0, 0, 0), ref)
        self.assertGreater(rep["coverage"], .1)
        self.assertEqual(ov.getpixel((60, 100))[0], 255)

    def test_method_and_lessons_wired(self):
        self.assertEqual([s["step"] for s in self.F.METHOD][:2], ["measure", "forms"])
        for lid in ("VAL-16", "CAR-10", "CAR-11", "ANI-19", "OBS-09", "CMP-09", "FRM-14"):
            self.assertIn(lid, bs.LESSON_BY_ID)
        self.assertEqual(bs.LESSON_BY_ID["CAR-10"]["exercise"], "disney-eye")
        self.assertIn("kit:workshop-lake-girl", bs.KITS)

    def test_cli_draws_raster_exercise(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "eye.png")
            p = subprocess.run([sys.executable, str(HERE / "rose.py"), "pen", "school", "draw", "disney-eye", "--out", out,
                                "--approve-write"], cwd=HERE, capture_output=True, text=True, timeout=120)
            res = json.loads(p.stdout)
            self.assertTrue(res["ok"]); self.assertTrue(res["report"]["ok"]); self.assertTrue(os.path.exists(out))


class CharacterSheetTests(unittest.TestCase):
    """Model sheet measured from a reference, and likeness scoring of a drawing against it."""
    from living_pen import character_sheet as CS

    def test_sheet_and_likeness(self):
        from PIL import Image
        ref = Image.new("RGB", (100, 200), (110, 20, 30))
        ref.paste((230, 160, 130), (40, 10, 60, 40))
        sheet = self.CS.make_sheet("t", [ref], {"coat": [(0, (10, 100, 90, 190))], "skin": [(0, (42, 12, 58, 38))]},
                                   {"head_top": (50, 10), "chin": (50, 40), "feet": (50, 220), "eye_l": (45, 25), "eye_r": (55, 25)})
        self.assertEqual(sheet["parts"]["coat"]["hex"], "#6E141E")
        self.assertEqual(sheet["proportions"]["heads_tall"], 7.0)
        good = self.CS.likeness(sheet, ref, {"coat": (10, 100, 90, 190), "skin": (42, 12, 58, 38)})
        self.assertTrue(good["ok"])
        bad = self.CS.likeness(sheet, Image.new("RGB", (100, 200), (40, 40, 160)), {"coat": (10, 100, 90, 190)})
        self.assertFalse(bad["ok"]); self.assertEqual(bad["worst"], "coat")
        self.assertLess(self.CS.delta_e((255, 255, 255), (254, 254, 254)), 1)
        with self.assertRaises(ValueError):
            self.CS.likeness(sheet, ref, {"hat": (0, 0, 5, 5)})

    def test_eye_scales_down(self):
        from living_pen import form_painter as F
        cv = F.FormCanvas(60, 40, 2.0, bg="#F2B48E")
        rep = F.disney_eye(cv, [(8, 22), (18, 14), (30, 12), (42, 16), (50, 24)], [(50, 24), (40, 30), (28, 32), (16, 29), (8, 22)],
                           (29, 19), 7, flicks=0)
        self.assertTrue(rep["open"])
