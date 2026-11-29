import unittest
from living_pen.motion_school import motion_plan
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec


class MotionSchool(unittest.TestCase):
    def test_square(self):
        p=motion_plan([["امشي",30],["لف",90]]*4,101,101,[20,20])
        s=compile_plan(**p)["strokes"]
        self.assertEqual(len(s),4)
        self.assertAlmostEqual(s[-1]["points"][-1][0],20)
        self.assertAlmostEqual(s[-1]["points"][-1][1],20)
        self.assertGreater(int((render_spec(compile_plan(**p))[:,:,0]<150).sum()),100)

    def test_lift_and_color(self):
        p=motion_plan([["up"],["move",10],["down"],["color",[120,20,10]],["move",20]],101,101,[10,20])
        s=compile_plan(**p)["strokes"]
        self.assertEqual(len(s),1)
        self.assertEqual(s[0]["points"],[[20,20],[40,20]])
        self.assertEqual(s[0]["pigment"],[120,20,10])

    def test_invalid(self):
        for c in ([["move",200]],[["eval","code"]],[["turn",True]],[["up"],["move",5]]):
            with self.assertRaises(ValueError): motion_plan(c,101,101)
