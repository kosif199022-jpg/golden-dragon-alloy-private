import math
import os
import unittest
from living_pen.tonyu_motion_probe import native_motion, validate_motion

class TonyuMotionTests(unittest.TestCase):
    def test_validation_and_gate(self):
        rows=[dict(frame=i,hip=.5,left=math.sin(i),right=-math.sin(i)) for i in range(24)]
        self.assertEqual(validate_motion(rows),rows)
        rows[0]['hip']=float('nan')
        with self.assertRaises(ValueError):
            validate_motion(rows)
        with self.assertRaises(PermissionError):
            native_motion('.')
    @unittest.skipUnless(os.environ.get('LIVING_PEN_TONYU_COMPILER'),'optional compiler not configured')
    def test_native_compiler(self):
        result=native_motion(os.environ['LIVING_PEN_TONYU_COMPILER'],approve_execute=True)
        self.assertTrue(result['native'])
        self.assertEqual(len(result['frames']),24)
        self.assertAlmostEqual(result['frames'][6]['left'],1)
        self.assertAlmostEqual(result['frames'][18]['left'],-1)
