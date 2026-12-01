import copy
import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from living_pen import learning_units as lu
from living_pen.unified_scene import LivingPenScene

class LearningUnitTests(unittest.TestCase):
    def test_study_and_identity(self):
        r=lu.study(lu.TOON)
        self.assertEqual(r["state"],"candidate")
        self.assertEqual(r["mastery"],"not assessed")
        self.assertEqual(len(r["sha256"]),64)
        self.assertEqual(r["sha256"],lu.digest(copy.deepcopy(lu.TOON)))
        x=copy.deepcopy(lu.TOON);x["goal"]="another goal"
        self.assertNotEqual(lu.digest(x),r["sha256"])
        del x["source"]
        with self.assertRaises(ValueError):lu.study(x)
    def test_model_variants(self):
        arrays=[]
        for v in range(3):
            s=LivingPenScene(lu.model(lu.TOON,v))
            a,_=s.render_frame(0)
            np.testing.assert_array_equal(a,s.render_frame(0)[0])
            self.assertFalse(np.array_equal(a,s.render_frame(23)[0]))
            arrays.append(a)
        self.assertFalse(np.array_equal(arrays[0],arrays[1]))
        self.assertFalse(np.array_equal(arrays[0],arrays[2]))
        x=copy.deepcopy(lu.TOON);x["model"]="future-model"
        with self.assertRaises(ValueError):lu.model(x)
    def test_approved_new_card(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"card.json"
            with self.assertRaises(PermissionError):lu.write_new(p,lu.TOON)
            self.assertFalse(p.exists())
            lu.write_new(p,lu.TOON,True)
            self.assertEqual(lu.read_card(p),lu.TOON)
            with self.assertRaises(FileExistsError):lu.write_new(p,{},True)
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")),lu.TOON)

if __name__=="__main__":unittest.main()
