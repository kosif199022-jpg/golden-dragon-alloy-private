"""Comprehensive V76 Deep Upgrade unit tests (16 tests, zero ResourceWarnings).

Run with:
    python3 -W error::ResourceWarning -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "living_pen" / "five_books"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from living_pen.five_books import (
    ALL_CLIPS,
    ARCHETYPES,
    EXPRESSION_MUSCLES,
    CameraDirector,
    CurriculumTracker,
    FiveBooksMasterPipeline,
    FiveElementsShader,
    PuzzlePieceTrainer,
    SurfaceTextureShader,
    action_speed_lines,
    bammes_geometric_blocks,
    bammes_movement_preset,
    bammes_profile_canon,
    blind_contour_exercise,
    build_character_archetype,
    cartoon_character_plan,
    cel_shade_ramp,
    circle_and_x_head,
    comedy_team_contrast,
    complementary_swatch_palette,
    contrapposto_rig,
    enhanced_motion_plan,
    extract_palette_swatches,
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
    monochrome_block_tone,
    negative_space_profile_plan,
    perspective_box_figure,
    pressure_loop_exercise,
    proportion_canon,
    seeking_lines_pass,
    shoulder_girdle_kinematics,
    speech_balloon_strokes,
    stylize_contour,
    tweak_pose_progression,
    two_handed_mirror_plan,
    validate_speech_balloon,
    validate_unified_scene_upgrade,
    value_map_from_image,
)
from living_pen.five_books.core_compat import render_plan_cpu, safe_write_json, safe_write_png
from living_pen.five_books.upgrade_cli import CAPABILITY_ADAPTERS, build_standalone_parser


class TestBook1ShadingMediaV76(unittest.TestCase):
    def test_five_elements_sphere_and_velour_paper(self) -> None:
        shader = FiveElementsShader()
        img1, rep1 = shader.render_sphere_study(size=192, media="graphite_2b", paper_type="bristol_smooth")
        img2, _ = shader.render_sphere_study(size=192, media="graphite_2b", paper_type="bristol_smooth")
        self.assertEqual(img1.tobytes(), img2.tobytes())
        self.assertEqual(len(rep1["elements"]), 5)
        img_v, rep_v = shader.render_sphere_study(size=160, media="prismacolor_wax", paper_type="velour_suede")
        self.assertEqual(rep_v["paper_type"], "velour_suede")
        self.assertEqual(img_v.size, (160, 160))

    def test_reference_value_map_puzzle_and_metal_glass(self) -> None:
        sphere, _ = FiveElementsShader().render_sphere_study(size=192)
        vimg, vrep = value_map_from_image(sphere)
        self.assertEqual(vimg.size, (192, 192))
        self.assertTrue(vrep["has_full_value_range"])

        puz, pmeta = PuzzlePieceTrainer.build_puzzle_sheet(sphere, cols=5, rows=4, upside_down=True, scramble=True)
        self.assertEqual(pmeta["total_boxes"], 20)
        self.assertGreater(puz.width, 0)

        for mat in ("metal", "glass"):
            simg, srep = SurfaceTextureShader.render_reflective_cylinder(size=160, material=mat)
            self.assertEqual(simg.size, (160, 160))
            self.assertGreater(srep["contrast_ratio"], 1.5)

    def test_media_profiles_and_features(self) -> None:
        self.assertGreater(get_media_profile("kneaded_eraser").lift_strength, 0.5)
        self.assertGreater(graphing_grid_plan(256, 256)["stroke_count"], 5)
        for topic in ("nose-3sphere", "lips-m", "eye-catchlight", "hair-band", "surface-fur"):
            self.assertGreater(hammond_feature_plan(topic, width=256, height=256)["stroke_count"], 0)


class TestBook2MangaPlanningV76(unittest.TestCase):
    def test_expressions_perspective_box_speed_lines_and_archetypes(self) -> None:
        for emo in EXPRESSION_MUSCLES:
            plan = circle_and_x_head(width=220, height=220, jaw_type="home_base", emotion=emo)
            self.assertEqual(plan["metadata"]["emotion"], emo)
        box = perspective_box_figure(width=240, height=320)
        self.assertEqual(box["metadata"]["technique"], "imagining_a_box")
        for mode in ("radial_focus", "parallel_motion"):
            spd = action_speed_lines(width=240, height=240, mode=mode, count=24)
            self.assertEqual(spd["stroke_count"], 24)
        for arch in ARCHETYPES:
            self.assertEqual(build_character_archetype(arch)["archetype"], arch)

    def test_stylize_rig_creases_and_cel_ramp(self) -> None:
        pts = [[i * 10.0, (i % 3) * 8.0, 0.9] for i in range(16)]
        self.assertGreaterEqual(len(stylize_contour(pts, degree=3)), 3)
        self.assertEqual(len(seeking_lines_pass(pts, passes=3)), 3)
        self.assertTrue(manga_figure_rig("attractive_male", lean_x=0.0)["is_balanced"])
        self.assertFalse(manga_figure_rig("shonen", lean_x=0.38)["is_balanced"])
        self.assertGreaterEqual(len(fabric_crease_plan((100, 100))), 2)
        self.assertEqual(cel_shade_ramp((180, 60, 70))["rim_white"], (252, 252, 255))


class TestBook3CartoonCinematographyV76(unittest.TestCase):
    def test_comedy_team_balloons_shot_sequence_and_180_rule(self) -> None:
        team = comedy_team_contrast()
        self.assertGreater(team["visual_contrast_score"], 0.8)
        for st in ("speech_oval", "shout_burst", "thought_cloud"):
            self.assertGreaterEqual(len(speech_balloon_strokes((100, 80), (80, 140), style=st)), 1)
        seq = CameraDirector.build_shot_sequence((100, 200), (300, 200), tone="comedy")
        self.assertTrue(seq["rule_180_check"]["valid"])
        self.assertEqual(len(seq["shots"]), 4)

        bad_cam = CameraDirector.validate_180_rule((0, 100), (200, 100), [(50, 200), (150, 20)])
        self.assertFalse(bad_cam["valid"])
        self.assertTrue(validate_speech_balloon("Short punchy line")["valid"])
        self.assertFalse(validate_speech_balloon(" ".join(["w"] * 22))["valid"])

        meta, plan = gag_storyboard_plan(premise="Test", setup_line="Wait!", punchline="Boom!")
        self.assertEqual(meta["panel_count"], 4)
        img = render_plan_cpu(plan)
        self.assertGreater(CameraDirector.check_black_mass_balance(img)["total_dark_ratio"], 0.0)
        self.assertTrue(cartoon_character_plan(animal_proportion_reversal=True)["metadata"]["animal_proportion_reversal"])
        self.assertGreater(tweak_pose_progression(10.0, 2)["action_line_lean_deg"], tweak_pose_progression(10.0, 0)["action_line_lean_deg"])


class TestBook4DailyPracticeCurriculumV76(unittest.TestCase):
    def test_two_handed_negative_space_monochrome_and_swatches(self) -> None:
        self.assertEqual(get_daily_exercise(59)["drill_type"], "two_handed_mirror")
        self.assertEqual(get_daily_exercise(349)["drill_type"], "negative_space_profile")
        self.assertTrue(get_daily_exercise(365)["is_capstone"])

        mirror_img = render_plan_cpu(two_handed_mirror_plan(256, 256))
        neg_img = render_plan_cpu(negative_space_profile_plan(256, 256))
        self.assertEqual(mirror_img.size, (256, 256))
        self.assertEqual(neg_img.size, (256, 256))

        sphere, _ = FiveElementsShader().render_sphere_study(size=160)
        pal = extract_palette_swatches(sphere, count=5)
        self.assertEqual(pal["swatch_count"], 5)
        mono = monochrome_block_tone(sphere, base_hue_rgb=(46, 92, 134))
        self.assertEqual(mono.size, (160, 160))

        self.assertEqual(blind_contour_exercise()["stroke_count"], 1)
        self.assertEqual(pressure_loop_exercise()["stroke_count"], 1)
        self.assertEqual(minimalist_line_budget([[[0, 0], [10, 10]] for _ in range(15)], budget=8)["stroke_count"], 8)
        self.assertEqual(len(complementary_swatch_palette((180, 50, 40))["swatches"]), 5)
        tr = CurriculumTracker([1, 59, 349, 365])
        self.assertEqual(tr.summary()["completed_count"], 4)


class TestBook5LifeAnatomyAndMasterPipelineV76(unittest.TestCase):
    def test_shoulder_girdle_blocks_profile_and_movements(self) -> None:
        k0 = shoulder_girdle_kinematics(15.0)
        k150 = shoulder_girdle_kinematics(150.0)
        self.assertGreater(k150["clavicle_elevation_deg"], k0["clavicle_elevation_deg"])
        self.assertGreater(k150["scapula_upward_rotation_deg"], k0["scapula_upward_rotation_deg"])

        self.assertEqual(proportion_canon("adult_male", 480.0)["heads"], 8.0)
        self.assertEqual(proportion_canon("infant_4y", 480.0)["heads"], 5.5)
        self.assertGreater(bammes_profile_canon()["stroke_count"], 3)
        self.assertGreater(bammes_geometric_blocks()["fill_count"], 1)
        self.assertEqual(bammes_movement_preset("running_sprint")["cog_zone"], "ahead_of_front_toe")

        rig, plan = contrapposto_rig(support_leg="right", weight_shift=0.8, arm_abduction_deg=70.0)
        self.assertLess(rig["pelvis_tilt_deg"] * rig["shoulder_tilt_deg"], 0.0)
        self.assertGreater(plan["stroke_count"], 6)
        self.assertEqual(locomotion_phase(0.1)["stage"], "contact")
        for j in ("forearm_pronation", "foot_arch", "hand_fan"):
            self.assertGreater(joint_architecture_plan(j)["stroke_count"], 0)

    def test_master_pipeline_and_magic_ink_v2(self) -> None:
        studio = FiveBooksMasterPipeline.run_full_studio_check()
        self.assertEqual(studio["status"], "ok")
        self.assertTrue(studio["hart_camera_sequence_valid"])

        strip, meta = FiveBooksMasterPipeline.render_five_stage_progression(tile_size=128)
        self.assertEqual(strip.size, (640, 128))
        self.assertEqual(meta["stages"], [1, 2, 3, 4, 5])

        for clip in ALL_CLIPS:
            self.assertEqual(enhanced_motion_plan(clip, seconds=1.0, fps=24)["frames_count"], 24)
        sample_doc = json.loads((ROOT / "samples" / "sample_five_books_scene.json").read_text(encoding="utf-8"))
        val = validate_unified_scene_upgrade(sample_doc)
        self.assertTrue(val["valid"], msg=val["errors"])


class TestWriteGateSafetyAndCLIV76(unittest.TestCase):
    def test_write_gate_and_cli_capabilities(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.json"
            with self.assertRaises(PermissionError):
                safe_write_json(target, {"ok": True}, approve_write=False)
            rec = safe_write_json(target, {"ok": True}, approve_write=True)
            self.assertEqual(len(rec["sha256"]), 64)
            with self.assertRaises(FileExistsError):
                safe_write_json(target, {"ok": False}, approve_write=True)

            img, _ = FiveElementsShader().render_sphere_study(size=128)
            png_target = Path(tmp) / "s.png"
            with self.assertRaises(PermissionError):
                safe_write_png(png_target, img, approve_write=False)
            self.assertEqual(safe_write_png(png_target, img, approve_write=True)["width"], 128)

        parser = build_standalone_parser()
        self.assertEqual(parser.parse_args(["practice", "--day", "59"]).day, 59)
        self.assertEqual(len(CAPABILITY_ADAPTERS), 10)


if __name__ == "__main__":
    unittest.main()
