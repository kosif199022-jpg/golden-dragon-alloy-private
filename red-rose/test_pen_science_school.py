import math
import unittest
from living_pen.science_school import adaptive_cubic,two_link,projectile,science_plan
from living_pen.description_plan import compile_plan
from living_pen.render import render_spec

class ScienceSchool(unittest.TestCase):
    def test_curve(self):
        straight=adaptive_cubic([(0,0),(.25,.25),(.75,.75),(1,1)])
        self.assertEqual(straight,[[0.,0.],[1.,1.]])
        p=[(.1,.9),(.1,.1),(.9,.1),(.9,.9)]
        self.assertGreater(len(adaptive_cubic(p,.0001)),len(adaptive_cubic(p,.01)))
        for i in range(101):
            t=i/100; q=[sum(math.comb(3,j)*t**j*(1-t)**(3-j)*p[j][k] for j in range(4)) for k in range(2)]
            from living_pen.science_school import _distance_segment
            path=adaptive_cubic(p,.001)
            self.assertLessEqual(min(_distance_segment(q,a,b) for a,b in zip(path,path[1:])),.00101)
    def test_limb(self):
        for target in [(3,2),(20,0),(0,0),(.01,0)]:
            for bend in (-1,1):
                r=two_link((0,0),target,4,3,bend)
                self.assertAlmostEqual(math.dist(r["root"],r["joint"]),4)
                self.assertAlmostEqual(math.dist(r["joint"],r["end"]),3)
        self.assertTrue(two_link((0,0),(20,0),4,3)["clamped"])
        self.assertEqual(two_link((0,0),(0,0),3,3)["end"],[0.,0.])
    def test_gravity(self):
        self.assertEqual(projectile((0,0),(2,-5),10,1),[2.,0.])
        self.assertEqual(projectile((0,0),(2,-5),10,.5),[1.,-1.25])
    def test_invalid(self):
        with self.assertRaises(ValueError): adaptive_cubic([(0,0)]*4)
        with self.assertRaises(ValueError): two_link((0,0),(1,1),-1,3)
        with self.assertRaises(ValueError): projectile((0,0),(1,1),9.8,float("nan"))
    def test_render(self):
        for topic in ("adaptive-curve","joint-chain","gravity-arc","spring-follow"):
            img=render_spec(compile_plan(**science_plan(topic)))
            self.assertEqual(img.shape,(512,512,3))
            self.assertGreater(int((img[:,:,0]<150).sum()),100)

    def test_spring_regimes(self):
        from living_pen.science_school import spring_offset
        for damping in (0,3,4,9):
            self.assertAlmostEqual(spring_offset(1,.4,1,4,damping,0),1)
            self.assertAlmostEqual((spring_offset(1,.4,1,4,damping,.00001)-1)/.00001,.4,places=3)
        self.assertAlmostEqual(spring_offset(1,0,1,4,0,math.pi/2),-1)
        self.assertLess(abs(spring_offset(1,0,1,4,3,10)),.001)
        self.assertAlmostEqual(spring_offset(1,0,1,4,4,1),3*math.exp(-2))
        self.assertGreater(spring_offset(1,0,1,4,9,1),0)
    def test_hinge_limits(self):
        from living_pen.science_school import limited_two_link
        for target in ((100,0),(0,0),(3,3)):
            r=limited_two_link((0,0),target,4,3,20,120)
            self.assertAlmostEqual(math.dist(r["root"],r["joint"]),4)
            self.assertAlmostEqual(math.dist(r["joint"],r["end"]),3)
            a=[r["joint"][i]-r["root"][i] for i in range(2)]
            b=[r["end"][i]-r["joint"][i] for i in range(2)]
            deg=math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(a,b))/12))))
            self.assertGreaterEqual(deg,20-1e-8)
            self.assertLessEqual(deg,120+1e-8)
        with self.assertRaises(ValueError):
            limited_two_link((0,0),(1,1),4,3,130,120)
