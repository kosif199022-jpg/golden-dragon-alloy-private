import copy
import tempfile
import unittest
from pathlib import Path
from living_pen import learning_library as lib, learning_units as units

class LearningLibraryTests(unittest.TestCase):
    def test_permission(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(PermissionError):
                lib.remember(d, units.TOON)
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_dedup_and_revision(self):
        with tempfile.TemporaryDirectory() as d:
            a = lib.remember(d, units.TOON, True)
            b = lib.remember(d, units.TOON, True)
            self.assertTrue(a["added"])
            self.assertFalse(b["added"])
            self.assertEqual(a["sha256"], b["sha256"])
            card = copy.deepcopy(units.TOON)
            card["goal"] += " 2"
            c = lib.remember(d, card, True)
            self.assertNotEqual(a["sha256"], c["sha256"])
            self.assertEqual(len(lib.catalog(d)), 2)
            self.assertEqual(lib.load(d, a["sha256"]), units.TOON)

    def test_corruption_and_path(self):
        with tempfile.TemporaryDirectory() as d:
            a = lib.remember(d, units.TOON, True)
            p = Path(d) / (a["sha256"] + ".json")
            p.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                lib.load(d, a["sha256"])
            with self.assertRaises(ValueError):
                lib.load(d, "../outside")

    def test_replay(self):
        with tempfile.TemporaryDirectory() as d:
            a = lib.remember(d, units.TOON, True)
            card = lib.load(d, a["sha256"])
            for variant in range(3):
                self.assertEqual(units.model(card, variant), units.model(units.TOON, variant))

if __name__ == "__main__":
    unittest.main()
