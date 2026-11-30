import unittest
from PIL import Image,ImageDraw
from living_pen.academy_coordinator import run_academy


class AcademyCoordinator(unittest.TestCase):
    def test_lesson_and_reference(self):
        im=Image.new("RGB",(64,64),(80,40,20))
        job=run_academy(topic="eye",reference=im,ratios=[{"eye":.2},{"eye":.4}])
        self.assertEqual(job["image"].shape,(512,512,3))
        self.assertEqual(job["report"]["student"]["stroke_count"],15)
        self.assertAlmostEqual(job["report"]["teacher"]["reference_evidence"]["ratios"]["eye"],.3)
        self.assertFalse(job["report"]["teacher"]["reference_evidence_applied_to_geometry"])
        self.assertEqual(job["report"]["examiner"]["status"],"review_required")

    def test_trace(self):
        im=Image.new("RGB",(64,64),"white")
        ImageDraw.Draw(im).rectangle((12,12,50,50),outline="black",width=3)
        job=run_academy(reference=im,trace=True)
        self.assertGreater(job["report"]["examiner"]["point_coverage"],.8)

    def test_reject_ambiguous(self):
        with self.assertRaises(ValueError): run_academy()
        with self.assertRaises(ValueError): run_academy(topic="face",teacher_plan={})
        with self.assertRaises(ValueError): run_academy(trace=True)
