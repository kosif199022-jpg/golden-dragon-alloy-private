import tempfile,unittest,json,shutil,importlib.util
from pathlib import Path
import numpy as np
from living_pen.fusion_runtime import scene_spec,guide_frames,run,FORMAT

SPEC=dict(schema=FORMAT,width=96,height=160,seconds=1,fps=12,clip="sway",seed=17,rain=.4)
class FusionTests(unittest.TestCase):
 def test_schema(self):
  for change in ({"rain":float("nan")},{"width":97},{"fps":60},{"seed":-1},{"extra":True},{"seconds":0},{"clip":"unknown"}):
   with self.assertRaises(ValueError):scene_spec(dict(SPEC,**change))
 def test_guides(self):
  a=list(guide_frames(SPEC));b=list(guide_frames(SPEC))
  self.assertEqual(len(a),12)
  self.assertEqual(a[0].shape,(160,96,3))
  self.assertTrue(all(np.array_equal(x,y) for x,y in zip(a,b)))
  self.assertFalse(np.array_equal(a[0],a[5]))
 def test_approval_and_overwrite(self):
  with self.assertRaises(PermissionError):run("scene","missing","missing")
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"spec.json";p.write_text(json.dumps(SPEC))
   o=Path(d)/"out.mp4";o.write_bytes(b"original")
   with self.assertRaises(ValueError):run("scene",p,o,approved=True)
   self.assertEqual(o.read_bytes(),b"original")
 def test_native_motion_route(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"motion.json";p.write_text(json.dumps(dict(clip="idle",seconds=1,fps=12)))
   o=Path(d)/"out.json";run("motion-plan",p,o,approved=True)
   self.assertEqual(len(json.loads(o.read_text())["frames"]),12)
 @unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("cv2","numba")) and shutil.which("ffmpeg") and shutil.which("ffprobe"),"optional video tools unavailable")
 def test_procedural_video(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"spec.json";p.write_text(json.dumps(SPEC))
   o=Path(d)/"out.mp4";r=run("scene",p,o,approved=True)
   self.assertEqual(r["frames"],12);self.assertGreater(r["total_marks"],0)
   self.assertFalse(r["reference_motion"]);self.assertTrue(o.is_file())
if __name__=="__main__":unittest.main()
