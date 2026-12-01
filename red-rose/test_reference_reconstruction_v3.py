import unittest, math
try:
    from living_pen.reference_reconstruction_v3 import *
    AVAILABLE=True
except (ImportError,OSError):
    AVAILABLE=False

@unittest.skipUnless(AVAILABLE,'optional reference reconstruction dependencies unavailable')
class ReferenceReconstructionTests(unittest.TestCase):
    def test_ink(self):
        a=ink_polygon([(0,0),(20,10),(40,0)],5,'a')
        self.assertEqual(a,ink_polygon([(0,0),(20,10),(40,0)],5,'a'))
        self.assertNotEqual(a,ink_polygon([(0,0),(20,10),(40,0)],5,'b'))
        self.assertLess(np.linalg.norm(np.array(a[0])-a[-1]),np.linalg.norm(np.array(a[8])-a[-9]))
    def test_camera(self):
        self.assertEqual(camera_point((0,0),(10,20,1),0),(540,960))
        self.assertEqual(camera_point((10,20),(10,20,1)),(540,960))
    def test_rebuild(self):
        from PIL import ImageDraw
        im=Image.new('RGB',(128,128),'#fff9df');d=ImageDraw.Draw(im)
        d.ellipse((10,10,118,118),fill='#a54320');d.ellipse((35,35,93,93),fill='#fff9df')
        d.line((0,0,100,90),fill='#321a20',width=4)
        svg,r=study(im);self.assertNotIn('<image',svg)
        self.assertGreater(r['best']['edge_f1_2px'],.8);self.assertGreaterEqual(r['improvement'],0)
    def test_reject(self):
        with self.assertRaises(ValueError):ink_polygon([(0,0),(0,0)],5)
        with self.assertRaises(ValueError):vectorize(Image.new('RGB',(2,2)))
    def test_rig(self):
        for t in np.linspace(0,1,33):
            q=t*t*(3-2*t);s=(180,196);h=(236+13*q,232-68*q);e=solve_elbow(s,h,43,45,-1)
            self.assertAlmostEqual(math.dist(s,e),43);self.assertAlmostEqual(math.dist(h,e),45)
