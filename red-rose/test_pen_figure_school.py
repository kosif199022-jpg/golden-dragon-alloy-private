import unittest
import numpy as np
from living_pen.figure_school import TOPICS, lesson_plan, figure_spec
from living_pen.render import render_spec

class FigureSchoolTests(unittest.TestCase):
    def test_topics(self):
        self.assertEqual(TOPICS, ('figure','hand','two-point'))
    def test_all_stages_compile(self):
        for topic in TOPICS:
            for step in range(1,7):
                self.assertGreater(len(figure_spec(topic,step)['strokes']),0)
    def test_prefixes(self):
        for topic in TOPICS:
            full=lesson_plan(topic)['strokes']
            last=0
            for step in range(1,7):
                current=lesson_plan(topic,step)['strokes']
                self.assertGreater(len(current),last)
                self.assertEqual(current,full[:len(current)])
                last=len(current)
    def test_invalid(self):
        for topic,step in [('bad',6),('hand',0),('figure',7),('figure',True)]:
            with self.assertRaises(ValueError): lesson_plan(topic,step)
    def test_head_ratio(self):
        rows=lesson_plan('figure',2)['strokes']
        axis=rows[0]['points']; head=rows[9]['points']
        self.assertAlmostEqual((axis[1][1]-axis[0][1])/(max(p[1] for p in head)-min(p[1] for p in head)),7.5)
    def test_two_point(self):
        rows=lesson_plan('two-point',5)['strokes']
        c,g=rows[12]['points']; _,e=rows[13]['points']; L,R=rows[0]['points']
        def cross(a,b,c): return np.linalg.det(np.array([np.array(b)-a,np.array(c)-a]))
        self.assertAlmostEqual(cross(c,g,R),0,places=10)
        self.assertAlmostEqual(cross(e,g,L),0,places=10)
    def test_render(self):
        for topic in TOPICS:
            a=render_spec(figure_spec(topic))
            self.assertEqual(a.shape,(512,512,3))
            self.assertGreater(np.count_nonzero(np.any(a != [250,245,233],axis=2)),100)
    def test_repeatable(self):
        a=render_spec(figure_spec('hand',3))
        np.testing.assert_array_equal(a,render_spec(figure_spec('hand',3)))
