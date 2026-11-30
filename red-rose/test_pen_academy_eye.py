import unittest
import math
from living_pen.academy import eye_spec
from living_pen.render import render_spec, png_bytes


class EyeLesson(unittest.TestCase):
    def test_progression(self):
        counts=[len(eye_spec(i)["strokes"]) for i in range(1,7)]
        self.assertEqual(counts,[1,2,3,7,8,15])

    def test_geometry_and_timing(self):
        for gaze in (-.08,0,.08):
            rows=eye_spec(gaze=gaze)["strokes"]
            self.assertEqual(rows[0]["points"][0],rows[1]["points"][0])
            self.assertAlmostEqual(rows[0]["points"][-1][1],rows[1]["points"][-1][1])
            for row in rows[2:7]:
                self.assertEqual(row["points"][0],row["points"][-1])
                for px,py in row["points"]:
                    x,y=(px-256)/340,(py-256)/340
                    aperture=math.sin(math.pi*(x+.5))
                    self.assertGreaterEqual(y,-.28*aperture)
                    self.assertLessEqual(y,.24*aperture)
            for a,b in zip(rows,rows[1:]):
                self.assertAlmostEqual(a["start_time"]+a["duration"],b["start_time"])

    def test_invalid(self):
        for s in (0,7,True,2.5):
            with self.assertRaises(ValueError): eye_spec(s)
        for g in (float("nan"),.09,True,"0"):
            with self.assertRaises(ValueError): eye_spec(gaze=g)

    def test_render(self):
        spec=eye_spec()
        a=render_spec(spec)
        self.assertEqual(a.shape,(512,512,3))
        self.assertGreater(int((a[:,:,0]<150).sum()),500)
        self.assertEqual(png_bytes(a),png_bytes(render_spec(spec)))


if __name__=="__main__":
    unittest.main()
