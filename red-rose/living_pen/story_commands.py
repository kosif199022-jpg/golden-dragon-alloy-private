"""Primary story drawing commands: approved, non-overwriting local exports."""
import hashlib
import json
from pathlib import Path
import io


def frames(plan, count=120):
    """Replay once, allocating equal time to each of five brush passes."""
    import numpy as np
    from .story_workflow import validate, digest
    from .story_painter import blank, apply_mark
    validate(plan)
    if type(count) is not int or not 6 <= count <= 600:
        raise ValueError('frame count must be 6..600')
    a=blank(plan['width'],plan['height']); last=0
    ends=[s['marks'] for s in plan['stages']]
    for end in np.interp(np.linspace(0,5,count),range(6),ends).astype(int):
        for mark in plan['marks'][last:end]: apply_mark(a,mark)
        last=end
        yield np.rint(a).clip(0,255).astype(np.uint8)
    if digest(np.rint(a).clip(0,255).astype(np.uint8))!=plan['pixel_sha256']:
        raise ValueError('replay digest mismatch')


def handle(args):
    if not args.approve_write:
        print(json.dumps({'ok':False,'error':'--approve-write required'})); return 3
    try:
        import numpy as np
        from PIL import Image
        from .story_workflow import build_plan, render_plan, plan_bytes, load_plan, digest
        out=Path(args.out)
        action=args.pen_action
        suffix='.json' if action=='story-plan' else '.png'
        if out.suffix.lower()!=suffix or out.exists():
            raise ValueError('wrong extension or output exists')
        if action in ('draw','story-plan'):
            with Image.open(args.image) as source:
                image,plan=build_plan(source,max_side=args.max_side,seed=args.seed)
            if not np.array_equal(image,render_plan(plan)):
                raise ValueError('independent replay mismatch')
        else:
            plan=load_plan(args.plan)
            image=render_plan(plan,args.stage)
        if action=='story-plan': data=plan_bytes(plan)
        else:
            with io.BytesIO() as b:
                Image.fromarray(image).save(b,format='PNG',compress_level=9); data=b.getvalue()
        with out.open('xb') as f: f.write(data)
        print(json.dumps(dict(ok=True,output=str(out),width=plan['width'],height=plan['height'],
                              marks=len(plan['marks']),stages=plan['stages'],
                              sha256=hashlib.sha256(data).hexdigest(),pixel_sha256=digest(image)),ensure_ascii=False))
        return 0
    except (ValueError,OSError,TypeError,OverflowError,ImportError) as exc:
        print(json.dumps({'ok':False,'error':str(exc)},ensure_ascii=False)); return 1


def register(actions):
    for name,help_text in [('draw','primary reference-guided painting'),('story-plan','save replayable local brush plan'),('story-replay','render a saved brush plan or stage')]:
        p=actions.add_parser(name,help=help_text)
        if name=='story-replay':
            p.add_argument('plan'); p.add_argument('--stage',type=int,choices=range(6),default=5)
        else:
            p.add_argument('image'); p.add_argument('--max-side',type=int,default=640); p.add_argument('--seed',type=int,default=17)
        p.add_argument('--out',required=True); p.add_argument('--approve-write',action='store_true')
        p.set_defaults(ext_func=handle)
