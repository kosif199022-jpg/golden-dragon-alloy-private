import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
import numpy as np
from living_pen.unified_scene import LivingPenScene, export

def sample():
    return json.loads((Path(__file__).parent/"living_pen"/"sample_unified_scene.json").read_text(encoding="utf-8"))

class UnifiedSceneTest(unittest.TestCase):
    def test_deterministic_and_motion(self):
        s=LivingPenScene(sample())
        a,n=s.render_frame(0); b,_=s.render_frame(0)
        self.assertEqual(a.shape,(320,180,3))
        self.assertGreater(n,0); np.testing.assert_array_equal(a,b)
        self.assertFalse(np.array_equal(a,s.render_frame(10)[0]))
        self.assertLess(s.metrics()["max_bone_drift"],1e-6)
        self.assertEqual(s.metrics()["planted_foot_speed_px_s"],0.)
    def test_static_scene(self):
        data=sample(); data["rain"]=0; data["camera"]=[0,0]; data["rigs"]=[]
        data["layers"]=data["layers"][:1]
        for stroke in data["layers"][0]["strokes"]: stroke["travel"]=[0,0]
        s=LivingPenScene(data)
        np.testing.assert_array_equal(s.render_frame(0)[0],s.render_frame(47)[0])
    def test_validation(self):
        for change in ({"version":2},{"frames":9999},{"seed":True},{"bogus":1}):
            data=sample(); data.update(change)
            with self.assertRaises(ValueError): LivingPenScene(data)
        data=sample(); data["layers"][0]["strokes"].append(copy.deepcopy(data["layers"][0]["strokes"][0]))
        with self.assertRaises(ValueError): LivingPenScene(data)
    def test_pigment(self):
        data=sample(); data.update(width=64,height=64,frames=12,fps=12,rain=0,rigs=[],moon=None)
        data["layers"]=[{"id":"paint","strokes":[{"id":"ink","points":[[5,5],[20,20]],"color":[240,200,160],"medium":"watercolor"}]}]
        s=LivingPenScene(data); a,_=s.render_frame(0)
        self.assertTrue(np.any(a!=np.array(s.bg))); np.testing.assert_array_equal(a,s.render_frame(0)[0])
    def test_export_approval_and_no_overwrite(self):
        s=LivingPenScene(sample())
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"test.png"
            with self.assertRaises(PermissionError): export(s,out)
            self.assertFalse(out.exists()); self.assertTrue(export(s,out,True)["ok"])
            before=out.read_bytes()
            with self.assertRaises(ValueError): export(s,out,True)
            self.assertEqual(out.read_bytes(),before)
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"video tools unavailable")
    def test_video(self):
        data=sample(); data.update(width=64,height=64,frames=12,fps=12,rain=0,rigs=[],moon=None)
        data["layers"]=[{"id":"paint","strokes":[{"id":"line","points":[[5,5],[20,20]],"color":[240,200,160],"travel":[10,0]}]}]
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"test.mp4"; r=export(LivingPenScene(data),out,True)
            self.assertEqual(r["frames"],12); self.assertGreater(out.stat().st_size,0)

    def test_toon_native_fusion(self):
        from living_pen.fusion_runtime import run
        data=sample()
        data.update(width=64,height=64,frames=12,fps=12,rain=0,rigs=[],moon=None,camera=[0,0])
        data["layers"]=[{"id":"ink","strokes":[{"id":"line","points":[[8,10],[28,24],[52,14]],"color":[200,100,60],"radius":4,"medium":"toon","travel":[0,12]}]}]
        scene=LivingPenScene(data)
        a,n=scene.render_frame(0)
        self.assertGreater(n,0)
        self.assertTrue(np.any(a!=np.array(scene.bg)))
        np.testing.assert_array_equal(a,scene.render_frame(0)[0])
        self.assertFalse(np.array_equal(a,scene.render_frame(11)[0]))
        data["toon_finish"]=0.6
        finished=LivingPenScene(data)
        self.assertFalse(np.array_equal(a,finished.render_frame(0)[0]))
        np.testing.assert_array_equal(finished.render_frame(0)[0],finished.render_frame(0)[0])
        with tempfile.TemporaryDirectory() as td:
            src=Path(td)/"scene.json"; src.write_text(json.dumps(data),encoding="utf-8")
            out=Path(td)/"scene.png"
            with self.assertRaises(PermissionError): run("native-scene",src,out)
            self.assertFalse(out.exists())
            self.assertTrue(run("native-scene",src,out,approved=True)["ok"])
            before=out.read_bytes()
            with self.assertRaises(ValueError): run("native-scene",src,out,approved=True)
            self.assertEqual(out.read_bytes(),before)
        data["toon_finish"]=1.1
        with self.assertRaises(ValueError): LivingPenScene(data)

    def test_toon_rig_attachment(self):
        data=sample()
        data["layers"][1]["strokes"][1]["medium"]="toon"
        scene=LivingPenScene(data)
        self.assertLess(scene.metrics()["max_bone_drift"],1e-6)
        a,_=scene.render_frame(0)
        np.testing.assert_array_equal(a,scene.render_frame(0)[0])
        self.assertFalse(np.array_equal(a,scene.render_frame(12)[0]))

if __name__=="__main__": unittest.main()
