import unittest
from living_pen.disney_study import LESSONS,study,error,ball_plan,register
class StudyTests(unittest.TestCase):
    def test_each_original_baseline_fails(self):
        for l in LESSONS:
            with self.subTest(l.name):self.assertGreater(error(l.name,l.candidates[0]),l.tolerance)
    def test_each_correction_passes(self):
        for l in LESSONS:
            with self.subTest(l.name):self.assertTrue(study(l)['pass'])
    def test_deterministic(self):
        self.assertEqual([study(l) for l in LESSONS],[study(l) for l in LESSONS])
    def test_holdouts(self):
        for l in LESSONS:
            self.assertEqual(len(study(l)['holdout']),2)
            self.assertTrue(all(t['pass'] for t in study(l)['holdout']))
    def test_teacher(self):
        from living_pen.description_plan import compile_plan
        for i in range(72):self.assertEqual(len(compile_plan(**ball_plan(i))['strokes']),17)
    def test_cli(self):
        import argparse,tempfile
        from pathlib import Path
        p=argparse.ArgumentParser();register(p.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as d:
            a=p.parse_args(['disney-study','ball','--frame','20','--out',str(Path(d)/'x.json'),'--approve-write'])
            self.assertEqual(a.ext_func(a),0);self.assertEqual(a.ext_func(a),1)
if __name__=='__main__':unittest.main()
