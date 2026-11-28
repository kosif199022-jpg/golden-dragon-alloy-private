import unittest
from living_pen.delta_school import delta_plan,quickdraw_steps
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec


class DeltaSchool(unittest.TestCase):
    def test_house(self):
        s=[[-50,0,0],[100,0,1],[0,80,1],[-100,0,1],[0,-80,1],[50,-50,1],[50,50,1]]
        p=delta_plan(s,201,201,[100,70])
        spec=compile_plan(**p)
        self.assertEqual(len(spec["strokes"]),6)
        self.assertEqual(spec["strokes"][0]["points"],[[50,70],[150,70]])
        self.assertGreater(int((render_spec(spec)[:,:,0]<150).sum()),100)

    def test_source_order_and_pen_lift(self):
        s=quickdraw_steps([[[0,10],[0,0],[0,100]],[[0,10],[20,20],[200,300]]],101,101,10)
        self.assertEqual([x[2] for x in s],[0,1,0,1])
        p=delta_plan(s,101,101,[0,0])
        self.assertEqual(len(p["strokes"]),2)
        self.assertGreater(p["strokes"][1]["points"][0][1],p["strokes"][0]["points"][0][1])

    def test_invalid(self):
        for s in ([[1,1,True]],[[500,0,1]],[[1,1,0]]):
            with self.assertRaises(ValueError): delta_plan(s,101,101)
