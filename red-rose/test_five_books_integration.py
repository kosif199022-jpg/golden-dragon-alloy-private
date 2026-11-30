"""V75 integration regressions: actual brush, native XYZ motion, CLI and write safety."""
import contextlib,io,json,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from living_pen import magic_ink
from living_pen.five_books import circle_and_x_head, get_daily_exercise
from living_pen.five_books import native_bridge as b, motion_bridge as m
from living_pen.five_books.core_compat import safe_write_json
from living_pen.five_books.enhanced_magic_ink import NEW_CLIPS
from living_pen.five_books.registry_bridge import dispatch
from living_pen.unified_scene import LivingPenScene,export

class FiveBooksIntegration(unittest.TestCase):
    def test_real_native_brush(self):
        plan=circle_and_x_head(width=128,height=128)
        with patch.object(b,'apply_mark',wraps=b.apply_mark) as worker:
            a=b.render_native_plan(plan)
            self.assertGreater(worker.call_count,50)
        self.assertEqual(a.tobytes(),b.render_native_plan(plan).tobytes())
    def test_legacy_preserved(self):
        for clip in magic_ink.CLIPS:
            self.assertEqual(m.motion_plan(clip,1,12),magic_ink.motion_plan(clip,1,12))
    def test_new_articulated_motion_and_contacts(self):
        for clip in NEW_CLIPS:
            for fps in (12,24,60):
                s=LivingPenScene(m.demo_scene(clip,2,fps));metric=s.metrics()
                self.assertLess(metric['max_bone_drift'],1e-8)
                self.assertEqual(metric['planted_foot_speed_px_s'],0)
                self.assertTrue(np.any(s.render_frame(0)[0]!=s.render_frame(s.n//3)[0]))
    def test_camera_crossing_rejected(self):
        d=m.demo_scene(NEW_CLIPS[0],1,12)
        d['camera']['shot_positions']=[[0,1],[1,-1]]
        with self.assertRaisesRegex(ValueError,'180-degree'):LivingPenScene(d)
    def test_exclusive_and_no_implicit_directories(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'missing'/'out.json'
            with self.assertRaises(ValueError):safe_write_json(p,{},True)
            self.assertFalse(p.parent.exists())
            p=Path(d)/'out.json'
            with self.assertRaises(PermissionError):safe_write_json(p,{},1)
            safe_write_json(p,{'ok':True},True)
            before=p.read_bytes()
            with self.assertRaises(FileExistsError):safe_write_json(p,{},True)
            self.assertEqual(before,p.read_bytes())
    def test_curriculum_render_matches_drill(self):
        imgs=[b.practice_image(get_daily_exercise(day)) for day in range(1,6)]
        self.assertEqual(len({im.tobytes() for im in imgs}),5)
        with self.assertRaises(ValueError):b.practice_image(get_daily_exercise(365))
    def test_registry_routes_and_approval(self):
        self.assertEqual(dispatch('pen.practice',{'day':365})['exercise']['day'],365)
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'manga.png'
            with self.assertRaises(PermissionError):dispatch('pen.manga',{'output':str(out)})
            self.assertFalse(out.exists())
            receipt=dispatch('pen.manga',{'output':str(out),'size':128},approve_write=True)
            self.assertEqual(receipt['receipt']['width'],128)
            self.assertTrue(out.is_file())
            with self.assertRaises(ValueError):dispatch('pen.practice',{'approve_write':True})
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg needed')
    def test_native_v75_video(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'turn.mp4'
            r=export(LivingPenScene(m.demo_scene('manga-dynamic-turn',1,12)),out,True)
            self.assertEqual(r['frames'],12)
            self.assertGreater(r['marks'],0)
            self.assertGreater(out.stat().st_size,0)
