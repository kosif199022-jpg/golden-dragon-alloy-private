import unittest
from xml.etree import ElementTree as ET
from PIL import Image,ImageDraw
import numpy as np
from living_pen.centerline_school import centerline_plan
from living_pen.vector_preview import vector_preview
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec
from living_pen.trace_school import trace_plan
from living_pen.description_training import compare_render


class CenterlineVectorTests(unittest.TestCase):
    def test_line_and_vector(self):
        im=Image.new("RGB",(96,96),(250,245,233))
        ImageDraw.Draw(im).line((12,48,84,48),fill=(25,20,18),width=7)
        p=centerline_plan(im,segment=8)
        self.assertEqual(p,centerline_plan(im,segment=8))
        a=render_spec(compile_plan(**p))
        b=render_spec(compile_plan(**trace_plan(im)))
        self.assertGreater(compare_render(np.asarray(im),a)["score"],compare_render(np.asarray(im),b)["score"])
        svg=vector_preview(p)
        self.assertEqual(svg,vector_preview(p))
        root=ET.fromstring(svg)
        ns={"s":"http://www.w3.org/2000/svg"}
        self.assertEqual(len(root.findall("s:g",ns)),len(p["strokes"]))
        self.assertTrue(root.findall(".//s:polygon",ns))

    def test_blank(self):
        with self.assertRaises(ValueError): centerline_plan(Image.new("RGB",(64,64),"white"))
