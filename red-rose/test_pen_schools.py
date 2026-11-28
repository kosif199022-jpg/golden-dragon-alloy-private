import unittest
import numpy as np
from PIL import Image, ImageDraw
from living_pen.trace_school import trace_plan,dotted_guide,measure_plan,examine
from living_pen.description_plan import compile_plan
from living_pen.construction_school import TOPICS,lesson_plan,construction_spec
from living_pen.render import render_spec,png_bytes


class Schools(unittest.TestCase):
    def test_trace_and_independent_guide(self):
        im=Image.new("RGB",(100,100),"white")
        ImageDraw.Draw(im).ellipse((20,25,80,75),outline="black",width=3)
        plan=trace_plan(im)
        self.assertEqual(plan,trace_plan(im))
        guide=dotted_guide(plan)
        self.assertEqual(guide.mode,"RGBA")
        self.assertEqual(guide.getpixel((0,0))[3],0)
        art=render_spec(compile_plan(**plan))
        self.assertGreater(examine(plan,art)["point_coverage"],.9)
        self.assertGreater(measure_plan(plan)["polyline_length_px"],100)
        self.assertEqual(png_bytes(art),png_bytes(render_spec(compile_plan(**plan))))

    def test_empty_and_bounds(self):
        with self.assertRaises(ValueError): trace_plan(Image.new("RGB",(64,64),"white"))
        with self.assertRaises(ValueError): trace_plan(Image.new("RGB",(64,64),"white"),spacing=0)

    def test_construction(self):
        for topic in TOPICS:
            a=lesson_plan(topic,1)["strokes"]
            b=lesson_plan(topic,6)["strokes"]
            self.assertEqual(a,b[:len(a)])
            image=render_spec(construction_spec(topic))
            self.assertEqual(image.shape,(512,512,3))
            self.assertGreater(np.count_nonzero(image[:,:,0]<160),30)
