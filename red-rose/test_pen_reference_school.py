import unittest
from PIL import Image
from living_pen.reference_school import reference_palette,synthesize_ratios


class ReferenceSchool(unittest.TestCase):
    def test_palette(self):
        p=reference_palette(Image.new("RGB",(32,32),(80,40,20)))
        self.assertEqual(p,[{"rgb":[80,40,20],"fraction":1.0}])

    def test_ratios(self):
        self.assertAlmostEqual(synthesize_ratios([{"eye":.2},{"eye":.4}])["eye"],.3)
        with self.assertRaises(ValueError): synthesize_ratios([{"eye":.2},{"nose":.4}])
        with self.assertRaises(ValueError): synthesize_ratios([{"eye":.2},{"eye":.4}],[0,0])
