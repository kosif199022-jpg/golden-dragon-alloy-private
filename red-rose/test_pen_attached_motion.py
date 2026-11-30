import unittest
import numpy as np
from living_pen.attached_motion import warp, ease, footprint
from living_pen.strokes import Stroke
from living_pen.tools import Qalam

B = [0,0,100,100]
C = np.array([[0,0],[100,0],[100,100],[0,100]],float)

class AttachedMotionTests(unittest.TestCase):
    def test_identity(self):
        p = [[12,34],[70,82]]
        np.testing.assert_allclose(warp(p,B,C),p,atol=1e-12)
    def test_affine(self):
        p = np.array([[12,34],[70,82]])
        m = np.array([[1.1,.2],[-.1,.9]])
        np.testing.assert_allclose(warp(p,B,C@m.T+4),p@m.T+4,atol=1e-12)
    def test_bilinear(self):
        c = C.copy(); c[2] += [20,30]
        np.testing.assert_allclose(warp([[50,50]],B,c),[[55,57.5]])
    def test_reject_fold(self):
        with self.assertRaises(ValueError): warp([[50,50]],B,C[[0,2,1,3]])
    def test_reject_outside(self):
        with self.assertRaises(ValueError): warp([[-1,50]],B,C)
    def test_ease(self):
        self.assertEqual((ease(0),ease(.5),ease(1)),(0,.5,1))
    def test_reveal_and_attachment(self):
        s = Stroke([[20,30],[80,30]],duration=2)
        q = Qalam(width=4,angle=90)
        self.assertEqual(len(footprint(s,q,0,B,C)[0]),0)
        lo,hi = footprint(s,q,1,B,C)
        self.assertAlmostEqual((lo[-1,0]+hi[-1,0])/2,50)
        for a,b in zip(footprint(s,q,2,B,C),footprint(s,q,2,B,C+[3,7])):
            np.testing.assert_allclose(a+[3,7],b,atol=1e-12)
    def test_deterministic(self):
        s = Stroke([[20,30],[50,60],[80,30]],pressure=[.2,1,.2])
        for a,b in zip(footprint(s,Qalam(),1,B,C),footprint(s,Qalam(),1,B,C)):
            np.testing.assert_array_equal(a,b)

if __name__ == '__main__': unittest.main()
