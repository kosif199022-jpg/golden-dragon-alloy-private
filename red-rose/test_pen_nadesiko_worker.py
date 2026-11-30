import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from living_pen import nadesiko_worker as w

ROOT = Path(os.environ.get("LIVING_PEN_NADESIKO_ROOT", str(w.PROFILE)))
READY = shutil.which("node") and (ROOT/"node_modules"/"nadesiko3"/"src"/"cnako3.mjs").is_file()
if os.environ.get("LIVING_PEN_NADESIKO_REQUIRED") == "1" and not READY:
    raise RuntimeError("required native Nadesiko runtime missing")


class NadesikoTests(unittest.TestCase):
    def test_reference_and_bounds(self):
        a,r = w.plan(worker="python")
        self.assertEqual(a,w.plan(worker="python")[0])
        self.assertEqual(r["executed"],"python")
        for n in (True,7,65,8.5):
            with self.assertRaises(ValueError):
                w.plan(steps=n,worker="python")

    def test_missing_runtime_reports_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            a,r = w.plan(worker="nadesiko",runtime_dir=d)
        self.assertEqual(a,w.plan(worker="python")[0])
        self.assertTrue(r["fallback"])
        self.assertEqual(r["executed"],"python")

    def test_reject_wrong_geometry(self):
        with self.assertRaises(ValueError):
            w._validate([[.5,.5]]*24,24)

    def test_write_gate(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            p=Path(d)/"spiral.png"
            args=argparse.Namespace(approve_write=False,out=p,steps=24,size=128,
                                    worker="python",runtime_dir=ROOT)
            self.assertEqual(w.handle(args),3)
            self.assertFalse(p.exists())
            args.approve_write=True
            self.assertEqual(w.handle(args),0)
            self.assertEqual(w.handle(args),1)

    @unittest.skipUnless(READY,"pinned Nadesiko runtime not provisioned")
    def test_real_native_spiral_and_png(self):
        from PIL import Image, ImageChops
        with tempfile.TemporaryDirectory() as d:
            native=Path(d)/"native.png"
            reference=Path(d)/"reference.png"
            for worker,out in (("nadesiko",native),("python",reference)):
                args=argparse.Namespace(approve_write=True,out=out,steps=32,size=128,
                                        worker=worker,runtime_dir=ROOT)
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(w.handle(args),0)
                receipt=json.loads(buf.getvalue())
                self.assertEqual(receipt["executed"],worker)
                self.assertFalse(receipt["fallback"])
                if worker=="nadesiko":
                    self.assertEqual(receipt["version"],"v"+w.VERSION)
            with Image.open(native) as a, Image.open(reference) as b:
                self.assertEqual(a.size,(128,128))
                self.assertGreater(len(a.getcolors(128*128)),1)
                self.assertIsNone(ImageChops.difference(a.convert("RGB"),b.convert("RGB")).getbbox())


if __name__ == "__main__":
    unittest.main()
