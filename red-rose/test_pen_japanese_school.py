import json
import unittest
from pathlib import Path
from living_pen.japanese_school import expand, japanese_plan
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec, png_bytes

class JapanesePenTests(unittest.TestCase):
    def test_square(self):
        self.assertEqual(expand([["繰り返す",4,[["歩く",20],["右回り",90]]]]),
                         [["move",20],["turn",90]]*4)
    def test_mixed_language(self):
        self.assertEqual(expand([["لون",[1,2,3]],["左回り",30],["امشي",10]]),
                         [["color",[1,2,3]],["turn",-30],["move",10]])
    def test_nested(self):
        self.assertEqual(expand([["繰り返す",2,[["繰り返す",3,[["進む",5]]]]]]),
                         [["move",5]]*6)
    def test_invalid(self):
        for x in ([["repeat",65,[["move",1]]]], [["unknown",1]],
                  [["repeat",64,[["repeat",64,[["move",1]]]]]],
                  [["left",float("nan")]], [["up",1]]):
            with self.subTest(x=x), self.assertRaises(ValueError):
                expand(x)
    def test_rosette(self):
        sample=json.loads((Path(__file__).parent/"living_pen"/"sample_japanese_rosette.json").read_text(encoding="utf-8"))
        p=compile_plan(**japanese_plan(**sample))
        self.assertEqual(len(p["strokes"]),96)
        self.assertEqual(len(expand(sample["commands"])),232)
        self.assertEqual(png_bytes(render_spec(p)),png_bytes(render_spec(p)))
