"""Exercise all ten V76 registry adapters through the existing audited dispatcher."""
from pathlib import Path
from PIL import Image
import tempfile
import unittest
from capability_runtime import REGISTRY,execute
from rose import connect
from rose_run import run_op

class FiveBooksRegistryTests(unittest.TestCase):
    def test_real_registry_routes(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            db=connect(p/'test.sqlite3')
            try:
                ref=p/'reference.png';Image.new('RGB',(64,64),(100,120,140)).save(ref)
                cases={'pen.shade':{'topic':'five-elements-sphere','size':128},'pen.manga':{'size':128},'pen.anatomy':{},'pen.cartoon':{},'pen.practice':{'day':2},'pen.magic-ink-v2':{'clip':'contrapposto-shift','seconds':1,'fps':12}}
                cases.update({'pen.puzzle':{'reference':str(ref)},'pen.speed-lines':{'size':128,'count':12},'pen.analyze-ref':{'reference':str(ref)},'pen.master-stage':{'tile_size':64}})
                for cap,params in cases.items():
                    with self.subTest(cap=cap):
                        self.assertIn(cap,REGISTRY)
                        target=p/(cap+('.json' if cap=='pen.magic-ink-v2' else '.png'))
                        params=dict(params,output=str(target))
                        self.assertEqual(execute(db,cap,params)['status'],'approval_required')
                        self.assertFalse(target.exists())
                        r=execute(db,cap,params,approve_write=True)
                        self.assertEqual(r['status'],'executed')
                        self.assertGreater(target.stat().st_size,0)
                        old=target.read_bytes()
                        with self.assertRaises((ValueError,OSError)):
                            execute(db,cap,params,approve_write=True)
                        self.assertEqual(old,target.read_bytes())
                r=execute(db,'pen.practice',{'day':365})
                self.assertEqual(r['effect'],'read')
                self.assertEqual(r['result']['exercise']['day'],365)
                self.assertEqual(run_op('pen.practice',{'day':365})['effect'],'read')
            finally:db.close()
