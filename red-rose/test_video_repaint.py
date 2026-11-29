import argparse
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from living_pen.video_repaint import repaint, VideoPainter, register

READY=all(importlib.util.find_spec(x) for x in ('numpy','cv2','numba','PIL'))
class VideoRepaintTests(unittest.TestCase):
    def test_requires_approval(self):
        with self.assertRaises(PermissionError):
            repaint('missing.mp4','never.mp4')
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'source.mp4';p.write_bytes(b'source')
            out=Path(d)/'existing.mp4';out.write_bytes(b'original')
            with self.assertRaises(ValueError):
                repaint(p,out,approved=True)
            self.assertEqual(out.read_bytes(),b'original')
    def test_register(self):
        p=argparse.ArgumentParser();register(p.add_subparsers())
        a=p.parse_args(['video-repaint','input.mp4','--out','output.mp4','--approve-write'])
        self.assertTrue(a.approve_write)
        self.assertEqual(a.seed,17)
    @unittest.skipUnless(READY,'optional repaint packages unavailable')
    def test_deterministic_five_passes(self):
        import numpy as np
        p=VideoPainter(48,64)
        a=np.random.default_rng(9).integers(0,256,(64,48,3),dtype=np.uint8)
        x,n,e,stages=p.paint(a,True);y,m,f,_=p.paint(a)
        self.assertTrue(np.array_equal(x,y))
        self.assertEqual((n,e),(m,f))
        self.assertEqual(len(stages),5)
        self.assertGreater(n,0)
        self.assertLess(e,60)
    @unittest.skipUnless(READY and shutil.which('ffmpeg') and shutil.which('ffprobe'),'optional media tools unavailable')
    def test_video_audio_frame_count(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'source.mp4';out=Path(d)/'result.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=48x64:rate=6:duration=1','-f','lavfi','-i','sine=frequency=440:duration=0.5','-c:v','libx264','-c:a','aac',str(source)],check=True,timeout=30)
            r=repaint(source,out,approved=True)
            self.assertEqual((r['frames'],r['width'],r['height']),(6,48,64))
            self.assertTrue(r['audio'])
            self.assertGreater(r['total_marks'],0)
            self.assertTrue(out.is_file())
if __name__=='__main__':
    unittest.main()
