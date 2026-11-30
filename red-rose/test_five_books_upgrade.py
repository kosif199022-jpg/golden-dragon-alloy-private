"""Comprehensive unit tests for Living Pen V75 Five-Books Upgrade.

Run with:
    python3 -W error::ResourceWarning -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from living_pen.five_books import (
    ALL_CLIPS,
    CAPABILITY_ADAPTERS,
    CameraDirector,
    CurriculumTracker,
    FiveElementsShader,
    blind_contour_exercise,
    cartoon_character_plan,
    cel_shade_ramp,
    circle_and_x_head,
    complementary_swatch_palette,
    contrapposto_rig,
    enhanced_motion_plan,
    fabric_crease_plan,
    gag_storyboard_plan,
    get_daily_exercise,
    get_media_profile,
    graphing_grid_plan,
    hammond_feature_plan,
    joint_architecture_plan,
    locomotion_phase,
    manga_figure_rig,
    minimalist_line_budget,
    pressure_loop_exercise,
    proportion_canon,
    seeking_lines_pass,
    stylize_contour,
    tweak_pose_progression,
    validate_speech_balloon,
    validate_unified_scene_upgrade,
)
from living_pen.five_books.core_compat import render_plan_cpu, safe_write_json, safe_write_png
from living_pen.five_books.upgrade_cli import build_standalone_parser


class TestBook1ShadingMedia(unittest.TestCase):
    def test_five_elements_sphere_deterministic_and_tone_range(self) -> None:
        shader = FiveElementsShader()
        img1, rep1 = shader.render_sphere_study(size=192, media="graphite_2b")
        img2, _ = shader.render_sphere_study(size=192, media="graphite_2b")
        self.assertEqual(img1.size, (192, 192))
        self.assertEqual(img1.tobytes(), img2.tobytes())
        self.assertLess(rep1["value_range"]["min_luma"], 50.0)
        self.assertGreater(rep1["value_range"]["max_luma"], 210.0)
        self.assertEqual(len(rep1["elements"]), 5)

    def test_media_profiles_and_features(self) -> None:
        self.assertGreater(get_media_profile("kneaded_eraser").lift_strength, 0.5)
        self.assertGreater(get_media_profile("watercolor_pencil").wet_spread, 0.5)
        grid = graphing_grid_plan(256, 256, cell_px=64)
        self.assertGreater(grid["stroke_count"], 5)
        for topic in ("nose-3sphere", "lips-m", "eye-catchlight", "hair-band"):
            plan = hammond_feature_plan(topic, width=256, height=256)
            self.assertGreater(plan["stroke_count"], 0)


class TestBook2MangaPlanning(unittest.TestCase):
    def test_circle_and_x_head_and_seeking_lines(self) -> None:
        plan = circle_and_x_head(width=256, height=256, yaw_deg=22.0, jaw_type="home_base", stylization=2, include_seeking=True)
        self.assertEqual(plan["metadata"]["jaw_type"], "home_base")
        self.assertGreaterEqual(plan["stroke_count"], 8)
        img = render_plan_cpu(plan, max_stage=5)
        self.assertEqual(img.size, (256, 256))

    def test_stylize_rig_creases_and_cel_ramp(self) -> None:
        pts = [[i * 10.0, (i % 3) * 8.0, 0.9] for i in range(16)]
        self.assertGreaterEqual(len(stylize_contour(pts, degree=3)), 3)
        self.assertEqual(len(seeking_lines_pass(pts, passes=3)), 3)
        rig = manga_figure_rig("attractive_male", lean_x=0.0)
        self.assertTrue(rig["is_balanced"])
        rig_run = manga_figure_rig("shonen", lean_x=0.38)
        self.assertFalse(rig_run["is_balanced"])
        self.assertGreaterEqual(len(fabric_crease_plan((100, 100), fabric_thickness=0.3)), 2)
        ramp = cel_shade_ramp((180, 60, 70))
        self.assertEqual(ramp["rim_white"], (252, 252, 255))


class TestBook3CartoonCinematography(unittest.TestCase):
    def test_tweak_balloon_storyboard_and_180_rule(self) -> None:
        t0 = tweak_pose_progression(10.0, level=0)
        t2 = tweak_pose_progression(10.0, level=2)
        self.assertGreater(t2["action_line_lean_deg"], t0["action_line_lean_deg"])
        self.assertTrue(validate_speech_balloon("Short punchy line")["valid"])
        self.assertFalse(validate_speech_balloon(" ".join(["word"] * 22))["valid"])

        meta, plan = gag_storyboard_plan(premise="Test gag", setup_line="Wait a second!", punchline="Oops!")
        self.assertEqual(meta["panel_count"], 4)
        img = render_plan_cpu(plan)
        balance = CameraDirector.check_black_mass_balance(img)
        self.assertGreater(balance["total_dark_ratio"], 0.0)

        # Valid 180-degree camera placement (all cameras below y=100)
        ok_cam = CameraDirector.validate_180_rule((0, 100), (200, 100), [(50, 200), (150, 250)])
        self.assertTrue(ok_cam["valid"])
        # Crossing the line violation
        bad_cam = CameraDirector.validate_180_rule((0, 100), (200, 100), [(50, 200), (150, 20)])
        self.assertFalse(bad_cam["valid"])
        self.assertEqual(bad_cam["crossing_shot_indices"], [1])

        c_plan = cartoon_character_plan(animal_proportion_reversal=True)
        self.assertTrue(c_plan["metadata"]["animal_proportion_reversal"])


class TestBook4DailyPracticeCurriculum(unittest.TestCase):
    def test_365_days_capstones_drills_and_tracker(self) -> None:
        self.assertFalse(get_daily_exercise(1)["is_capstone"])
        self.assertTrue(get_daily_exercise(365)["is_capstone"])
        self.assertEqual(blind_contour_exercise()["stroke_count"], 1)
        self.assertEqual(pressure_loop_exercise(loops=4)["stroke_count"], 1)
        budget_plan = minimalist_line_budget([[[0, 0], [10, 10]] for _ in range(20)], budget=8)
        self.assertEqual(budget_plan["stroke_count"], 8)
        sw = complementary_swatch_palette((180, 50, 40), steps=5)
        self.assertEqual(len(sw["swatches"]), 5)

        tracker = CurriculumTracker([1, 2, 365])
        tracker.mark_complete(10)
        self.assertEqual(tracker.summary()["completed_count"], 4)


class TestBook5LifeAnatomyAndMagicInk(unittest.TestCase):
    def test_bammes_canons_contrapposto_and_locomotion(self) -> None:
        male = proportion_canon("adult_male", 480.0)
        child = proportion_canon("infant_4y", 480.0)
        self.assertEqual(male["heads"], 8.0)
        self.assertEqual(child["heads"], 5.5)
        rig, plan = contrapposto_rig(support_leg="right", weight_shift=0.8)
        # Opposing pelvic & shoulder tilts (Bammes contrapposto law)
        self.assertLess(rig["pelvis_tilt_deg"] * rig["shoulder_tilt_deg"], 0.0)
        self.assertGreater(plan["stroke_count"], 6)
        self.assertEqual(locomotion_phase(0.1)["stage"], "contact")
        for j in ("forearm_pronation", "foot_arch", "hand_fan"):
            self.assertGreater(joint_architecture_plan(j)["stroke_count"], 0)

    def test_magic_ink_v2_and_unified_scene_validation(self) -> None:
        for clip in ALL_CLIPS:
            mp = enhanced_motion_plan(clip, seconds=1.0, fps=24)
            self.assertEqual(mp["frames_count"], 24)
        sample_path = ROOT / "living_pen" / "five_books" / "samples" / "sample_five_books_scene.json"
        scene_doc = json.loads(sample_path.read_text(encoding="utf-8"))
        val = validate_unified_scene_upgrade(scene_doc)
        self.assertTrue(val["valid"], msg=val["errors"])


class TestWriteGateSafetyAndCLI(unittest.TestCase):
    def test_write_gate_blocks_without_approve_and_never_overwrites(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.json"
            with self.assertRaises(PermissionError):
                safe_write_json(target, {"ok": True}, approve_write=False)
            rec = safe_write_json(target, {"ok": True}, approve_write=True)
            self.assertEqual(len(rec["sha256"]), 64)
            with self.assertRaises(FileExistsError):
                safe_write_json(target, {"ok": False}, approve_write=True)

            png_target = Path(tmp) / "sphere.png"
            img, _ = FiveElementsShader().render_sphere_study(size=128)
            with self.assertRaises(PermissionError):
                safe_write_png(png_target, img, approve_write=False)
            rec_png = safe_write_png(png_target, img, approve_write=True)
            self.assertEqual(rec_png["width"], 128)

    def test_cli_subcommands_registered(self) -> None:
        parser = build_standalone_parser()
        ns = parser.parse_args(["practice", "--day", "15"])
        self.assertEqual(ns.day, 15)
        self.assertIn("pen.shade", CAPABILITY_ADAPTERS)
        self.assertIn("pen.magic-ink-v2", CAPABILITY_ADAPTERS)


if __name__ == "__main__":
    unittest.main()
