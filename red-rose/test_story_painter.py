import unittest
import numpy as np
from PIL import Image
from living_pen.story_painter import blank, apply_mark, replay, paint_reference

class StoryPainterTests(unittest.TestCase):
    def test_blank(self):
        self.assertEqual(blank(12, 15).shape, (15, 12, 3))
    def test_mark_local(self):
        a=blank(32,32); orig=a.copy(); apply_mark(a,(16,16,4,0,2,1,12,23,34))
        self.assertFalse(np.array_equal(a,orig)); np.testing.assert_array_equal(a[0],orig[0])
    def test_invalid_mark(self):
        with self.assertRaises(ValueError): apply_mark(blank(10,10),(3,3,0,0,0,1,0,0,0))
    def test_invalid_size(self):
        with self.assertRaises(ValueError): blank(999,12)
    def test_replay(self):
        im=Image.new('RGB',(48,32),(40,80,120)); a,m,_=paint_reference(im)
        np.testing.assert_array_equal(a,replay(48,32,m))
    def test_determinism(self):
        im=Image.new('RGB',(32,48),(90,30,50)); a,m,_=paint_reference(im); b,n,_=paint_reference(im)
        self.assertEqual(m,n); np.testing.assert_array_equal(a,b)
    def test_error(self):
        im=Image.new('RGB',(48,32),(40,80,120)); _,_,metrics=paint_reference(im)
        self.assertLess(metrics[-1]['mae'],metrics[0]['mae'])
    def test_thin_image(self):
        a,m,_=paint_reference(Image.new('RGB',(1,32),(5,20,50))); self.assertEqual(a.shape,(32,1,3))
