import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from living_pen import language_lab as lab
from living_pen.channel_scene import CHANNEL_MAP, ChannelScene, collect_channels, export, verify_receipt

HERE = Path(__file__).resolve().parent


def _ref_receipt(lesson, n=48):
    """A receipt carrying the reference curve (only for renderer unit tests)."""
    values = lab.reference_curve(lesson, n)
    language, _, _, channel, *_ = lab.LESSONS[lesson]
    r = {"schema": "living-pen.native-lesson.v1", "lesson": lesson, "language": language, "channel": channel,
         "values": values, "native_execution": True, "fallback": False, "principle": lab.DISNEY_PRINCIPLE[lesson],
         "parity_max_abs_error": 0.0}
    r["curve_sha256"] = lab._sha(json.dumps(values, separators=(",", ":")).encode())
    return r


def _ref_channels(n=48):
    return {ch: _ref_receipt(lesson, n) for ch, (lesson, _, _) in CHANNEL_MAP.items()}


class TemplateTests(unittest.TestCase):
    def test_placeholder_only_replaces_standalone_token(self):
        # Regression: str.replace("N", ...) used to corrupt NaN / INFINITY / println.
        out = lab._instantiate("x=N; NaN INFINITY N_MAX println(N)", 72)
        self.assertEqual(out, "x=72; NaN INFINITY N_MAX println(72)")

    def test_all_templates_have_a_count_token(self):
        for name, row in lab.LESSONS.items():
            self.assertNotEqual(lab._instantiate(row[-1], 99), row[-1], name)

    def test_every_lesson_has_reference_and_principle(self):
        self.assertEqual(set(lab.LESSONS), set(lab.REFERENCE))
        self.assertEqual(set(lab.LESSONS), set(lab.DISNEY_PRINCIPLE))
        self.assertEqual({r["channel"] for r in lab.curriculum()}, set(CHANNEL_MAP))

    def test_reference_curves_are_bounded_and_not_flat(self):
        for name, row in lab.LESSONS.items():
            lab.validate(lab.reference_curve(name, 72), 72, row[4], row[5])

    def test_squash_preserves_disney_shape(self):
        v = lab.reference_curve("squash", 300)
        self.assertAlmostEqual(min(v), -1.0, places=3)   # full squash at contact
        self.assertGreater(max(v), .5)                    # stretch in flight

    def test_anticipation_dips_before_action(self):
        v = lab.reference_curve("anticipate", 200)
        first_low = min(range(200), key=lambda i: v[i])
        self.assertLess(v[first_low], -.3)
        self.assertLess(first_low, 60)
        self.assertAlmostEqual(v[-1], 1.0, places=6)


@unittest.skipUnless(all(shutil.which(x) for x in ("gcc", "g++", "rustc", "bun")), "compilers not installed")
class NativeParityTests(unittest.TestCase):
    def test_new_compiled_lessons_match_reference(self):
        for name in ("squash", "overlap", "anticipate", "ease"):
            r = lab.run_lesson(name, 64)
            self.assertTrue(r["native_execution"])
            self.assertLess(r["parity_max_abs_error"], lab.PARITY_TOL, name)

    def test_disagreeing_runtime_fails_closed(self):
        with patch.dict(lab.REFERENCE, {"ease": lambda q: 1 - q}):
            with self.assertRaises(ValueError):
                lab.run_lesson("ease", 32)


class ReceiptTests(unittest.TestCase):
    def test_tampered_receipt_rejected(self):
        r = _ref_receipt("blink")
        r["values"][5] += .2
        with self.assertRaises(ValueError):
            verify_receipt(r, "blink")

    def test_rehashed_but_wrong_curve_rejected(self):
        r = _ref_receipt("blink")
        r["values"] = [1 - x for x in r["values"]]
        r["curve_sha256"] = lab._sha(json.dumps(r["values"], separators=(",", ":")).encode())
        with self.assertRaises(ValueError):
            verify_receipt(r, "blink")

    def test_fallback_receipt_rejected(self):
        r = _ref_receipt("cast"); r["fallback"] = True
        with self.assertRaises(ValueError):
            verify_receipt(r, "cast")

    def test_missing_runtime_fails_closed_unless_allowed(self):
        with tempfile.TemporaryDirectory() as td:
            with patch("living_pen.language_lab.shutil.which", return_value=None):
                with self.assertRaises(RuntimeError):
                    collect_channels(32, None)
                chans, missing = collect_channels(32, None, allow_missing=True)
        self.assertEqual(list(chans), ["camera.emphasis"])   # Python runs via sys.executable
        self.assertEqual(len(missing), 8)

    def test_saved_receipts_are_used(self):
        with tempfile.TemporaryDirectory() as td:
            for ch, (lesson, _, _) in CHANNEL_MAP.items():
                Path(td, lesson + ".json").write_text(json.dumps(_ref_receipt(lesson)), encoding="utf-8")
            with patch("living_pen.channel_scene.run_lesson", side_effect=AssertionError("must not run")):
                chans, missing = collect_channels(48, td, run_missing=True)
        self.assertEqual(set(chans), set(CHANNEL_MAP)); self.assertEqual(missing, [])


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = ChannelScene(_ref_channels(48), frames=48, fps=24)

    def test_frame_shape_and_determinism(self):
        a = self.scene.render(10); b = self.scene.render(10)
        self.assertEqual(a.shape, (640, 360, 3)); self.assertTrue(np.array_equal(a, b))

    def test_area_preserved_by_squash(self):
        for f in range(48):
            p = self.scene.pose(f)
            self.assertAlmostEqual(p["rx"] * p["ry"], 34 * 38, places=6)

    def test_every_channel_visibly_changes_the_shot(self):
        effects = self.scene.ablation(samples=6)
        self.assertEqual(set(effects), set(CHANNEL_MAP))
        for ch, d in effects.items():
            self.assertGreater(d, .02, ch)

    def test_muting_everything_freezes_character_pose(self):
        muted = tuple(CHANNEL_MAP)
        p0, p1 = self.scene.pose(3, muted), self.scene.pose(30, muted)
        self.assertEqual((p0["x"], p0["rx"], p0["blink"]), (p1["x"], p1["rx"], p1["blink"]))

    def test_bounds(self):
        for kw in ({"frames": 10}, {"fps": 7}, {"size": "4k"}):
            with self.assertRaises(ValueError):
                ChannelScene(_ref_channels(48), **{"frames": 48, **kw})
        with self.assertRaises(ValueError):
            self.scene.render(48)

    def test_write_requires_approval_and_new_file(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(PermissionError):
                export(self.scene, Path(td, "a.png"))
            Path(td, "b.png").write_bytes(b"x")
            with self.assertRaises(ValueError):
                export(self.scene, Path(td, "b.png"), approved=True, ablation=False)
            self.assertEqual(Path(td, "b.png").read_bytes(), b"x")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg required")
    def test_mp4_export_with_qa(self):
        with tempfile.TemporaryDirectory() as td:
            r = export(self.scene, Path(td, "shot.mp4"), approved=True, ablation=False)
            self.assertEqual((r["frames"], r["width"], r["height"], r["fps"]), (48, 360, 640, 24))
            self.assertEqual(len(r["channels"]), 9)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
class CliTests(unittest.TestCase):
    def test_cli_png_and_refusal(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td, "still.png")
            run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", str(HERE / "rose.py"), "pen", "channel-scene",
                                             "--out", str(out), "--frames", "24", "--allow-missing", *a],
                                            capture_output=True, text=True, timeout=600)
            denied = run()
            self.assertEqual(denied.returncode, 3); self.assertFalse(out.exists())
            ok = run("--approve-write")
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertTrue(json.loads(ok.stdout)["ok"]); self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
