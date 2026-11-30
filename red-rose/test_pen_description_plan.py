import unittest
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec


class TeacherPlan(unittest.TestCase):
    def test_absolute_and_relative(self):
        spec=compile_plan(101,201,{"eye":[.4,.5]},[
            {"points":[[.4,.5],[.6,.5]]},
            {"anchor":"eye","points":[[0,0],[.2,0]],"rgb":[80,40,20]}])
        for p,q in zip(spec["strokes"][0]["points"],spec["strokes"][1]["points"]):
            for x,y in zip(p,q): self.assertAlmostEqual(x,y)
        self.assertEqual(spec["strokes"][0]["points"],[[40,100],[60,100]])
        self.assertEqual(spec["strokes"][1]["start_time"],1)
        self.assertEqual(render_spec(spec).shape,(201,101,3))

    def test_rejects_bad_constraints(self):
        for stroke in ({"anchor":"missing","points":[[0,0],[.1,0]]},
                       {"anchor":"a","points":[[0,0],[.9,0]]},
                       {"points":[[.2,.2],[.2,.2]]},
                       {"points":[[0,0],[1,1]],"pressure":2}):
            with self.assertRaises(ValueError):
                compile_plan(101,101,{"a":[.5,.5]},[stroke])
