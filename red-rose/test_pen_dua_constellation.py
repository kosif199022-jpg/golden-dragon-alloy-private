import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from living_pen import dua_constellation as dc

FONT = Path(__file__).resolve().parents[1] / "addons/maven-reels/assets/fonts/Lalezar-Regular.ttf"
LATIN = Path(__file__).resolve().parents[1] / "addons/maven-reels/assets/fonts/IBMPlexSansArabic-Regular.ttf"


def job():
    return {"audio": "none", "frames": 60, "fonts": {"line": str(FONT), "latin": str(LATIN)},
            "lines": [{"a": 2, "b": 20, "en": "My Lord, forgive me", "parts": [["w", "ربـي"], ["g", "اغفـر لـي"]]},
                      {"a": 22, "b": 40, "en": "And guide me", "parts": [["g", "واهدنـي"]]}],
            "stars": [{"line": 0, "icon": "droplet"}, {"line": 1, "icon": "compass"}],
            "gather": {"start": 42, "end": 52},
            "title": {"start": 45, "rows": [[["g", "قد جمع"]]]}}


@unittest.skipUnless(FONT.exists() and LATIN.exists(), "fonts not present")
class ConstellationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reel = dc.ConstellationReel(job())

    def test_text_hard_cut_follows_windows(self):
        band = slice(1060, 1200)
        def ink(f):
            return (self.reel.frame(f)[band].astype(int).max(axis=2) > 200).mean()
        self.assertLess(ink(1), .001)          # before the first line
        self.assertGreater(ink(2), .01)        # first frame of the window
        self.assertLess(ink(21), .001)         # the one empty frame between lines

    def test_star_lights_with_its_line(self):
        x, y = map(int, self.reel.pos[1])
        before = self.reel.frame(21)[y - 5:y + 5, x - 5:x + 5].mean()
        after = self.reel.frame(36)[y - 5:y + 5, x - 5:x + 5].mean()
        self.assertGreater(after - before, 60)

    def test_gather_moves_stars_to_centre_and_lifts_sky(self):
        a, b = self.reel.frame(41), self.reel.frame(55)
        cx, cy = dc.CENTER
        self.assertGreater(b[cy - 40:cy + 40, cx - 40:cx + 40].mean(), a[cy - 40:cy + 40, cx - 40:cx + 40].mean() + 40)

    def test_handle_is_owner(self):
        self.assertEqual(job().get("handle", "@elkosif"), "@elkosif")
        f = self.reel.frame(10)[1775:1810, 470:610]
        self.assertGreater((f.max(axis=2) > 120).mean(), .02)

    def test_icons_are_visible(self):
        for k in dc.ICON_COLORS:
            self.assertGreater((dc.icon_sprite(k)[..., 3] > 128).mean(), .03, k)

    def test_render_needs_approval_and_never_overwrites(self):
        with self.assertRaises(PermissionError):
            dc.render(job(), "x.mp4", approved=False)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as t:
            with self.assertRaises(FileExistsError):
                dc.render(job(), t.name, approved=True)

    def test_overshoot_settles(self):
        self.assertAlmostEqual(dc.overshoot(1.0), 1.0)
        self.assertGreater(max(dc.overshoot(t / 20) for t in range(21)), 1.05)


if __name__ == "__main__":
    unittest.main()
