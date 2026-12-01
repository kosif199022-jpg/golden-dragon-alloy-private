import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

try:
    import cv2  # noqa: F401
    HAVE_CV2 = True
except ImportError:
    HAVE_CV2 = False


def _synthetic(h=280, w=160):
    """Original test card: grey sky, dark figure, crimson dress, skin-tone face."""
    img = np.full((h, w, 3), 200, np.uint8)
    img[150:270, 40:120] = (40, 40, 48)       # dark body
    img[190:270, 50:110] = (170, 20, 40)      # crimson dress
    img[110:150, 60:100] = (230, 170, 140)    # skin
    img[20:60, 100:140] = (250, 250, 235)     # moon
    return img


@unittest.skipUnless(HAVE_CV2, "opencv required")
class InkWashTests(unittest.TestCase):
    def test_layers_accent_and_coverage(self):
        from living_pen.ink_wash import InkScene
        sc = InkScene(_synthetic(), 180, 320, seed=1)
        self.assertGreater(sc.total_marks, 0)
        self.assertGreater(float(sc.accent[200:300, 80:120].mean()), .2)   # crimson dress gets accent
        H, W = sc.H, sc.W
        face = sc.accent[int(H * .43):int(H * .5), int(W * .42):int(W * .58)]
        self.assertLess(float(face.mean()), .05)                            # skin is not accent
        sc.draw_until(1.0)
        cov = sc.coverage()
        self.assertAlmostEqual(sum(cov.values()), 1.0, places=2)
        self.assertGreater(cov["paper"], .3)

    def test_drawing_is_monotonic_and_deterministic(self):
        from living_pen.ink_wash import InkScene
        a, b = InkScene(_synthetic(), 180, 320, seed=2), InkScene(_synthetic(), 180, 320, seed=2)
        a.draw_until(.5); b.draw_until(.5)
        self.assertTrue(np.array_equal(a.lines, b.lines))
        with self.assertRaises(ValueError):
            a.draw_until(.2)
        before = a.lines[..., 0].sum(); a.draw_until(1.0)
        self.assertGreater(a.lines[..., 0].sum(), before)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg required")
    def test_film_beat_grid_and_write_gate(self):
        from PIL import Image
        from living_pen.ink_film import render
        with tempfile.TemporaryDirectory() as td:
            paths = []
            for k in range(2):
                p = Path(td, f"s{k}.png"); Image.fromarray(np.roll(_synthetic(), k * 20, 1)).save(p); paths.append(str(p))
            plan = dict(images=paths, beat=.5, beats_per_scene=2, width=180, height=320, fps=24)
            with self.assertRaises(PermissionError):
                render(plan, Path(td, "a.mp4"))
            r = render(plan, Path(td, "a.mp4"), approved=True)
            self.assertEqual(r["frames"], 48)                      # 2 scenes x 2 beats x 0.5 s x 24 fps
            self.assertEqual(r["scene_frames"], [24, 24])
            with self.assertRaises(ValueError):
                render(plan, Path(td, "a.mp4"), approved=True)     # never overwrite


if __name__ == "__main__":
    unittest.main()
