import unittest
import copy
import numpy as np
from living_pen.description_training import examples,render_example,compare_render,review_attempts


class DescriptionTraining(unittest.TestCase):
    def test_repeatable_and_disjoint(self):
        a=list(examples("train",8)); b=list(examples("eval",8))
        self.assertEqual(a,list(examples("train",8)))
        self.assertFalse({str(x["plan"]) for x in a}&{str(x["plan"]) for x in b})
        for x in (a[0],a[1],b[0],b[1]):
            im=render_example(x)
            self.assertEqual(im.shape,(256,256,3))
            # Red pigment has R=165, so a red-channel darkness threshold
            # incorrectly rejects a visible red outline. Verify actual foreground
            # coverage and each requested pigment, independent of channel choice.
            pixels=im.astype(np.int16)
            background=np.array([250,245,233],dtype=np.int16)
            mask=np.max(np.abs(pixels-background),axis=2)>24
            self.assertGreater(int(np.count_nonzero(mask)),0)
            for stroke in x["plan"]["strokes"]:
                expected=np.array(stroke["rgb"],dtype=np.int16)
                self.assertTrue(np.any(mask & (np.max(np.abs(pixels-expected),axis=2)<=32)),
                                f"missing requested pigment {stroke['rgb']}")

    def test_feedback_selects_correct_geometry(self):
        ex=list(examples("eval",1))[0]
        target=render_example(ex)
        wrong=copy.deepcopy(ex["plan"])
        for point in wrong["strokes"][0]["points"]: point[0]+=.2
        report=review_attempts(target,[wrong,ex["plan"],{}])
        self.assertEqual(report["best_index"],1)
        self.assertTrue(report["improved"])
        self.assertFalse(report["attempts"][2]["valid"])
        self.assertEqual(compare_render(target,target)["score"],1.0)
