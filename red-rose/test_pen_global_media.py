import unittest
import numpy as np
from living_pen.global_media import diffuse, pigment_field, render_media, MEDIA
from living_pen.strokes import Stroke

class TestGlobalMedia(unittest.TestCase):
    def test_mass_conserved_even_at_edge(self):
        a=np.zeros((31,27)); a[0,0]=1; a[14,13]=3
        b=diffuse(a,.25,16)
        self.assertAlmostEqual(float(b.sum()),4.,places=12)
        self.assertTrue((b>=0).all())
        self.assertLess(b.max(),a.max())

    def test_unstable_or_invalid_rejected(self):
        for rate in (-.1,.251,float("nan")):
            with self.assertRaises(ValueError): diffuse(np.ones((4,4)),rate)
        with self.assertRaises(ValueError): diffuse(-np.ones((4,4)))

    def test_zero_pressure_and_repeatability(self):
        zero=Stroke([[5,15],[20,15]],pressure=0)
        self.assertEqual(pigment_field(zero,30,30).sum(),0)
        s=Stroke([[5,15],[20,15]],pressure=[.2,1],tilt=[0,70])
        for medium in MEDIA:
            a=pigment_field(s,30,30,medium,seed=12)
            b=pigment_field(s,30,30,medium,seed=12)
            np.testing.assert_array_equal(a,b)
            self.assertGreater(a.sum(),0)

    def test_mixed_media(self):
        spec={"width":80,"height":80,"seed":10,"strokes":[
            {"points":[[10,20],[40,35],[70,20]],"pressure":[.1,1,.2],"medium":"watercolor","pigment":[190,20,80]},
            {"points":[[12,58],[65,45]],"medium":"graphite","pigment":[20,20,20]}]}
        a=render_media(spec)
        self.assertEqual(a.shape,(80,80,3))
        self.assertEqual(a.dtype,np.uint8)
        self.assertLess(a.min(),255)
        np.testing.assert_array_equal(a,render_media(spec))

if __name__=="__main__":
    unittest.main()
