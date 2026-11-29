import unittest
from PIL import Image,ImageDraw
from living_pen.training_school import exercise_spec,observation_plan,measure_landmarks
from living_pen.render import render_spec


class TrainingSchool(unittest.TestCase):
    def test_exercises(self):
        for name in ("box","gesture","line-control"):
            art=render_spec(exercise_spec(name))
            self.assertEqual(art.shape,(512,512,3))
            self.assertGreater(int((art[:,:,0]<150).sum()),50)

    def test_landmark_ruler(self):
        d=measure_landmarks(101,201,{"a":[0,0],"b":[.3,.2]})
        self.assertEqual(d["pairs"][0]["distance_px"],50)
        self.assertAlmostEqual(d["pairs"][0]["angle_deg"],53.13010235415598)

    def test_inversion(self):
        im=Image.new("RGB",(100,100),"white")
        ImageDraw.Draw(im).rectangle((10,10,25,30),fill="black")
        a=observation_plan(im)
        b=observation_plan(im,True)
        self.assertLess(max(p[0] for s in a["strokes"] for p in s["points"]),.5)
        self.assertGreater(min(p[0] for s in b["strokes"] for p in s["points"]),.5)
