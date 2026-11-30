import argparse
import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from living_pen import language_workers as workers


class TestLanguageWorkers(unittest.TestCase):
    def test_native_determinism_and_bounds(self):
        a, receipt=workers.plan(8,"python",128)
        self.assertEqual(a,workers.plan(8,"python",128)[0])
        self.assertEqual(receipt["executed"],"python")
        for n in (True,2,33,3.5):
            with self.assertRaises(ValueError):
                workers.plan(n,"python")
        with self.assertRaises(ValueError):
            workers.plan(8,"unknown")

    def test_explicit_fallback(self):
        with patch.object(workers.shutil,"which",return_value=None):
            spec,receipt=workers.plan(6,"ruby",128)
        self.assertEqual(spec,workers.plan(6,"python",128)[0])
        self.assertEqual(receipt["executed"],"python")
        self.assertTrue(receipt["fallback"])
        self.assertEqual(receipt["failures"][0]["worker"],"ruby")

    def test_auto_selects_next(self):
        original=workers._execute
        def execute(worker,n):
            if worker=="ruby":
                raise FileNotFoundError()
            return workers.native_points(n),"test","test"
        with patch.object(workers,"_execute",side_effect=execute):
            _,receipt=workers.plan(6,"auto",128)
        self.assertEqual(receipt["executed"],"javascript")
        self.assertTrue(receipt["fallback"])

    def _assert_native_png(self, worker):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as buf:
            out=Path(tmp)/"native.png"
            args=argparse.Namespace(approve_write=True,out=str(out),petals=8,worker=worker,size=128)
            self.assertEqual(workers.handle(args),0)
            import json
            receipt=json.loads(buf.getvalue())
            self.assertEqual(receipt["executed"],worker)
            self.assertFalse(receipt["fallback"])
            self.assertTrue(out.read_bytes().startswith(b"\x89PNG"))

    @unittest.skipUnless(shutil.which("ruby"),"Ruby not installed")
    def test_actual_ruby(self):
        _,receipt=workers.plan(8,"ruby",128)
        self.assertEqual(receipt["executed"],"ruby")
        self.assertTrue(receipt["version"])
        self._assert_native_png("ruby")

    @unittest.skipUnless(shutil.which("node"),"Node not installed")
    def test_actual_javascript(self):
        _,receipt=workers.plan(8,"javascript",128)
        self.assertEqual(receipt["executed"],"javascript")
        self.assertTrue(receipt["version"])
        self._assert_native_png("javascript")

    def test_write_gate_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            out=Path(tmp)/"pattern.png"
            args=argparse.Namespace(approve_write=False,out=str(out),petals=5,worker="python",size=64)
            self.assertEqual(workers.handle(args),3)
            self.assertFalse(out.exists())
            args.approve_write=True
            self.assertEqual(workers.handle(args),0)
            data=out.read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG"))
            self.assertEqual(workers.handle(args),1)
            self.assertEqual(out.read_bytes(),data)


if __name__=="__main__":
    unittest.main()
