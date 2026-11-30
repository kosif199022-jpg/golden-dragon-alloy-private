import unittest
from living_pen.optics_school import project,diffuse_value,optics_spec
from living_pen.render import render_spec


class OpticsSchool(unittest.TestCase):
    def test_perspective(self):
        self.assertEqual(project((1,0,2)),[1.,.5])
        self.assertLess(project((1,0,4))[0],project((1,0,2))[0])
        with self.assertRaises(ValueError): project((0,0,0))

    def test_lighting(self):
        self.assertAlmostEqual(diffuse_value((0,0,1),(0,0,1)),1)
        self.assertAlmostEqual(diffuse_value((0,0,1),(0,0,-1)),.18)
        self.assertAlmostEqual(diffuse_value((0,0,1),(1,0,0)),.18)

    def test_render(self):
        for topic in ("perspective-box","value-scale"):
            im=render_spec(optics_spec(topic))
            self.assertEqual(im.shape,(512,512,3))
            self.assertGreater(int((im[:,:,0]<150).sum()),100)
