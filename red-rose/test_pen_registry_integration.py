"""Exercise both explicit write adapters, not just their underlying functions."""
import json
from pathlib import Path
import tempfile
import unittest
from capability_runtime import REGISTRY, execute
from rose import connect

class PenRegistryIntegration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=connect(Path(tmp.name)/'memory.sqlite3')
        self.addCleanup(self.db.close)
    def test_pen_scene_dispatch(self):
        spec=json.loads((Path(__file__).parent/"living_pen"/"sample_unified_scene.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"scene.png"
            params={"spec":spec,"output":str(out)}
            self.assertEqual(REGISTRY["pen.scene"][1],"write")
            self.assertEqual(execute(self.db,"pen.scene",params)["status"],"approval_required")
            self.assertFalse(out.exists())
            execute(self.db,"pen.scene",params,approve_write=True)
            self.assertGreater(out.stat().st_size,0)
            with self.assertRaises(ValueError):
                execute(self.db,"pen.scene",params,approve_write=True)
    def test_pen_fusion_dispatch_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"motion.json"
            src.write_text(json.dumps({"clip":"idle","seconds":1,"fps":24}),encoding="utf-8")
            out=Path(d)/"existing.json"
            out.write_bytes(b"original")
            params={"mode":"motion-plan","source":str(src),"output":str(out)}
            self.assertEqual(REGISTRY["pen.fusion"][1],"write")
            self.assertEqual(execute(self.db,"pen.fusion",params)["status"],"approval_required")
            with self.assertRaises(ValueError):
                execute(self.db,"pen.fusion",params,approve_write=True)
            self.assertEqual(out.read_bytes(),b"original")

    def test_pen_repaint_dispatch_permissions(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.mp4"; src.write_bytes(b"fixture")
            out=Path(d)/"existing.mp4"; out.write_bytes(b"original")
            params={"source":str(src),"output":str(out)}
            self.assertEqual(REGISTRY["pen.video_repaint"][1],"write")
            self.assertEqual(execute(self.db,"pen.video_repaint",params)["status"],"approval_required")
            with self.assertRaises(ValueError):
                execute(self.db,"pen.video_repaint",params,approve_write=True)
            self.assertEqual(out.read_bytes(),b"original")


    def test_existing_and_new_scene_cli(self):
        import argparse
        from living_pen.scene import register
        parser=argparse.ArgumentParser()
        register(parser.add_subparsers(required=True))
        with tempfile.TemporaryDirectory() as d:
            root=Path(__file__).parent/"living_pen"
            for filename in ("sample_rig_scene.json","sample_unified_scene.json"):
                out=Path(d)/(filename+".png")
                args=parser.parse_args(["scene",str(root/filename),"--out",str(out),"--approve-write"])
                self.assertEqual(args.ext_func(args),0)
                self.assertGreater(out.stat().st_size,0)
