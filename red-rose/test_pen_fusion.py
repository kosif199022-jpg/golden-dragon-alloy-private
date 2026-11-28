import math
import unittest
from xml.etree import ElementTree as ET
from living_pen.strokes import Point, Stroke, minimum_jerk, qalam_width, loomis_guides
from living_pen.figure import JOINTS, figure, frame, pose, transforms, svg, render_frame


class PenFusionTests(unittest.TestCase):
    def test_arc_length_and_pressure(self):
        s = Stroke('a', (Point(0,0,0), Point(3,4,1)))
        self.assertEqual(s.length, 5)
        self.assertEqual(s.prefix(.5)[-1], Point(1.5,2,.5))

    def test_nib(self):
        self.assertAlmostEqual(qalam_width(0,0,3,.7), .7)
        self.assertAlmostEqual(qalam_width(math.pi/2,0,3,.7),3)
        self.assertAlmostEqual(qalam_width(0,0,3,.7,.5),.35)

    def test_timing(self):
        self.assertEqual(minimum_jerk(0),0)
        self.assertEqual(minimum_jerk(1),1)
        self.assertAlmostEqual(minimum_jerk(.5),.5)
        values=[minimum_jerk(i/100) for i in range(101)]
        self.assertEqual(values,sorted(values))

    def test_loomis_parameters(self):
        a,b=loomis_guides(radius=90),loomis_guides(radius=45)
        self.assertEqual(len(a),6)
        self.assertAlmostEqual(a[0].length,2*b[0].length)

    def test_invalid(self):
        with self.assertRaises(ValueError): Point(float('nan'),0)
        with self.assertRaises(ValueError): pose(-1)
        with self.assertRaises(ValueError): transforms({'unknown':0})

    def test_identity_and_length(self):
        marks=figure()
        self.assertEqual(len(JOINTS),10)
        self.assertEqual(len(marks),17)
        for i in range(121):
            strokes=frame(marks,i/120)
            self.assertEqual([m.stroke.id for m in marks],[s.id for s in strokes])
            for m,s in zip(marks,strokes):
                self.assertAlmostEqual(m.stroke.length,s.length,places=8)
                self.assertEqual([p.pressure for p in m.stroke.points],[p.pressure for p in s.points])

    def test_movement_and_repeatability(self):
        marks=figure()
        self.assertNotEqual(frame(marks,0),frame(marks,.5))
        self.assertEqual(frame(marks,.5),frame(marks,.5))
        self.assertEqual(svg(frame(marks,.5)),svg(frame(marks,.5)))

    def test_deposited_width(self):
        marks=figure()
        def widths(t):
            root=ET.fromstring(render_frame(marks,t))
            return [float(x.attrib["stroke-width"]) for x in root.findall(".//{http://www.w3.org/2000/svg}line")]
        expected=widths(0)
        for t in (.125,.25,.5,.75,1):
            actual=widths(t)
            self.assertEqual(len(actual),len(expected))
            for a,b in zip(actual,expected): self.assertAlmostEqual(a,b,places=5)

    def test_svg_reveal(self):
        marks=frame(figure(),.5)
        counts=[]
        for f in (0,.25,.5,1):
            root=ET.fromstring(svg(marks,f))
            counts.append(len(root.findall('.//{http://www.w3.org/2000/svg}line')))
        self.assertEqual(counts[0],0)
        self.assertTrue(all(a<b for a,b in zip(counts,counts[1:])))

if __name__=='__main__': unittest.main()
