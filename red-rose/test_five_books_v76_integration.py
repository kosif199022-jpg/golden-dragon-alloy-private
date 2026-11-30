import tempfile, unittest, json
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from living_pen.five_books import native_bridge as b, motion_bridge as m
from living_pen.five_books.registry_bridge import dispatch, ROUTES
from living_pen.five_books.core_compat import compile_plan_compat
from living_pen.five_books.master_pipeline import FiveBooksMasterPipeline
from living_pen.unified_scene import LivingPenScene

class DeepFusion(unittest.TestCase):
    def test_wash_stage(self):
        p=compile_plan_compat(width=64,height=64,fills=[dict(stage=3,polygon=[[10,10],[50,10],[50,50],[10,50]],color=[20,30,40,255])])
        self.assertNotEqual(b.render_native_plan(p,max_stage=2).getpixel((30,30)),(20,30,40))
        self.assertEqual(b.render_native_plan(p,max_stage=3).getpixel((30,30)),(20,30,40))
    def test_every_route(self):
        self.assertEqual(len(ROUTES),10)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);ref=p/'ref.png';Image.new('RGB',(64,64),(75,100,125)).save(ref)
            cases={'shade':{'topic':'surface-glass','size':128},'puzzle':{'reference':str(ref)},'manga':{'emotion':'joy','size':128},'speed-lines':{'size':128,'count':12},'anatomy':{'mode':'blocks'},'cartoon':{},'practice':{'day':349},'magic-ink-v2':{'clip':'arm-abduction-girdle','seconds':1,'fps':24},'analyze-ref':{'reference':str(ref)},'master-stage':{'tile_size':64}}
            for name,params in cases.items():
                with self.subTest(name=name):
                    out=p/(name+('.json' if name=='magic-ink-v2' else '.png'));args=dict(params,output=str(out))
                    with self.assertRaises(PermissionError):dispatch('pen.'+name,args)
                    self.assertFalse(out.exists())
                    receipt=dispatch('pen.'+name,args,approve_write=True)['receipt']
                    self.assertTrue(out.is_file());self.assertEqual(len(receipt['sha256']),64)
                    with self.assertRaises((ValueError,FileExistsError)):dispatch('pen.'+name,args,approve_write=True)
    def test_both_new_clips(self):
        for name in ('arm-abduction-girdle','running-sprint-fall'):
            for fps in (12,24,60):
                scene=LivingPenScene(m.demo_scene(name,2,fps))
                self.assertEqual(scene.n,2*fps)
                self.assertLess(scene.metrics()['max_bone_drift'],1e-8)
                self.assertEqual(scene.metrics()['planted_foot_speed_px_s'],0)
    def test_master_native_marks(self):
        with patch.object(b,'apply_mark',wraps=b.apply_mark) as worker:
            img,meta=FiveBooksMasterPipeline.render_five_stage_progression(tile_size=128)
            self.assertGreater(worker.call_count,0)
        self.assertEqual(img.size,(640,128));self.assertEqual(meta['stages'],[1,2,3,4,5])
