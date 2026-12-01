"""2026-12-01: profile gait with planted feet, readable expressions and printed write receipts."""
import contextlib
import hashlib
import io
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

from living_pen import cartoon_school as cs
from living_pen.five_books import motion_bridge as m
from living_pen.unified_scene import LivingPenScene


class ProfileGait(unittest.TestCase):
    def test_feet_alternate_and_stance_is_planted(self):
        for clip in m.GAITS:
            for fps in (12, 24, 30):
                plan = m.motion_plan(clip, 2, fps)
                rows = plan['frames']
                self.assertEqual(plan['view'], 'profile')
                contacts = np.array([r['contacts'] for r in rows])
                # each foot both lands and swings; they are never both in the air for a walk
                self.assertTrue(contacts[:, 0].any() and (~contacts[:, 0]).any())
                self.assertTrue(contacts[:, 1].any() and (~contacts[:, 1]).any())
                if clip == 'locomotion-stride':
                    self.assertTrue(contacts.any(axis=1).all(), 'walk has no flight phase')
                else:
                    self.assertFalse(contacts.any(axis=1).all(), 'run needs a flight phase')
                for i in range(1, len(rows)):
                    for k, side in enumerate(('left', 'right')):
                        if rows[i]['contacts'][k] and rows[i - 1]['contacts'][k]:
                            self.assertEqual(rows[i]['joints'][side + '_ankle'], rows[i - 1]['joints'][side + '_ankle'])
                        if rows[i]['contacts'][k]:
                            self.assertEqual(rows[i]['joints'][side + '_ankle'][1], 439.)

    def test_body_travels_forward_and_arms_counter_legs(self):
        rows = m.motion_plan('locomotion-stride', 2, 24)['frames']
        xs = [r['pelvis_x'] for r in rows]
        self.assertTrue(all(b > a for a, b in zip(xs, xs[1:])))
        corr = []
        for r in rows:
            j = r['joints']
            leg = j['left_ankle'][0] - j['pelvis'][0]
            arm = j['left_wrist'][0] - j['left_shoulder'][0]
            corr.append((leg, arm))
        leg, arm = np.array(corr).T
        self.assertLess(np.corrcoef(leg, arm)[0, 1], -.5, 'same-side arm should swing against the leg')

    def test_scene_contract_and_centered_figure(self):
        for clip in m.GAITS:
            s = LivingPenScene(m.demo_scene(clip, 2, 24))
            met = s.metrics()
            self.assertLess(met['max_bone_drift'], 1e-8)
            self.assertEqual(met['planted_foot_speed_px_s'], 0)
            for f in (0, s.n // 2, s.n - 1):
                img = s.render_frame(f)[0].astype(int)
                ink = np.argwhere(np.abs(img - img[0, 0]).sum(axis=2) > 60)
                cx = ink[:, 1].mean()
                self.assertTrue(40 < cx < 200, (clip, f, cx))

    def test_long_clips_stay_reachable(self):
        for clip in m.GAITS:
            for sec, fps in ((1, 12), (4, 24), (10, 24), (20, 12)):
                m.motion_plan(clip, sec, fps)


class Expressions(unittest.TestCase):
    def test_emotions_differ_in_shape_not_only_size(self):
        mouths = {e: cs.expression(1, e)['strokes'][-1]['points'] for e in cs.EXP}
        joy, neutral = np.array(mouths['joy']), np.array(mouths['neutral'])
        # joy corners sit above the centre (smile); neutral is flat
        self.assertLess(joy[0][1], joy[2][1])
        self.assertAlmostEqual(neutral[0][1], neutral[2][1])
        fear = cs.expression(1, 'fear')['strokes']
        brow = fear[3]['points']   # left brow: inner end is the last point
        self.assertLess(brow[-1][1], brow[0][1], 'fear lifts the inner brow')
        self.assertEqual(cs.expression(0, 'joy'), cs.expression(0, 'neutral'))


class Receipts(unittest.TestCase):
    def _cli(self, argv):
        import rose
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            try:
                rc = rose.main(argv)
            except SystemExit as e:
                rc = e.code
        return rc, buf.getvalue()

    def test_writers_print_receipts_and_refuse_without_approval(self):
        cases = [
            ['pen', 'cartoon-lesson', 'expression', '--emotion', 'joy'],
            ['pen', 'disney-study', 'ball', '--frame', '3'],
            ['pen', 'disney-acting', 'portrait', '--frame', '2'],
            ['pen', 'animation-study', '--frame', '2'],
        ]
        with tempfile.TemporaryDirectory() as d:
            for i, argv in enumerate(cases):
                out = Path(d) / f'o{i}.json'
                rc, text = self._cli(argv + ['--out', str(out)])
                self.assertEqual(rc, 3, text)
                self.assertFalse(out.exists())
                self.assertEqual(json.loads(text.strip().splitlines()[-1])['status'], 'approval_required')
                rc, text = self._cli(argv + ['--out', str(out), '--approve-write'])
                self.assertEqual(rc, 0, text)
                receipt = json.loads(text.strip().splitlines()[-1])
                self.assertEqual(receipt['sha256'], hashlib.sha256(out.read_bytes()).hexdigest())
                json.loads(out.read_text(encoding='utf8'))
                rc, _ = self._cli(argv + ['--out', str(out), '--approve-write'])
                self.assertEqual(rc, 1, 'no overwrite')


if __name__ == '__main__':
    unittest.main()
