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
                self.assertTrue(L["exercise"] in bx.NATIVE or L["exercise"] in bx.EXISTING, L["exercise"])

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
        for name in bx.NATIVE:
            spec, report = bx.exercise(name)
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
