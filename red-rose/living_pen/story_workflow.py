"""Canonical reference painting workflow: versioned plans and exact replay."""
import hashlib
import json
import math
import numpy as np
from .story_painter import PASSES, MAX_MARKS, paint_reference, replay

FORMAT = 'living-pen/story-v1'
MAX_BYTES = 40_000_000
STAGES = ('blank', 'underpainting', 'large forms', 'midtones', 'edges', 'fine details')


def digest(image):
    return hashlib.sha256(image.tobytes()).hexdigest()


def build_plan(reference, max_side=640, seed=17):
    if type(seed) is not int or not 0 <= seed <= 2**32-1:
        raise ValueError('invalid seed')
    image, marks, metrics = paint_reference(reference, max_side=max_side, seed=seed)
    h, w = image.shape[:2]
    plan = dict(format=FORMAT, width=w, height=h, seed=seed,
                marks=[list(m) for m in marks], stages=metrics, pixel_sha256=digest(image))
    return image, plan


def validate(plan):
    if not isinstance(plan,dict) or set(plan) != {'format','width','height','seed','marks','stages','pixel_sha256'} or plan['format'] != FORMAT:
        raise ValueError('invalid story plan format')
    w,h=plan['width'],plan['height']
    if any(type(v) is not int or not 1<=v<=768 for v in (w,h)):
        raise ValueError('invalid canvas')
    if type(plan['seed']) is not int or not 0<=plan['seed']<=2**32-1:
        raise ValueError('invalid seed')
    marks=plan['marks']; stages=plan['stages']; sha=plan['pixel_sha256']
    if not isinstance(marks,list) or len(marks)>MAX_MARKS or not isinstance(stages,list) or len(stages)!=6:
        raise ValueError('invalid marks or stages')
    if not isinstance(sha,str) or len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):
        raise ValueError('invalid pixel digest')
    last=0
    for s,radius in zip(stages,[0]+[p[0] for p in PASSES]):
        if not isinstance(s,dict) or set(s)!={'radius','marks','mae'} or s['radius']!=radius or type(s['marks']) is not int or not last<=s['marks']<=len(marks):
            raise ValueError('invalid stage boundaries')
        if type(s['mae']) not in (float,int) or not math.isfinite(s['mae']) or not 0<=s['mae']<=255:
            raise ValueError('invalid error metric')
        last=s['marks']
    if stages[0]['marks']!=0 or last!=len(marks):
        raise ValueError('incomplete stages')
    for m in marks:
        if not isinstance(m,list) or len(m)!=9 or any(type(v) not in (int,float) or not math.isfinite(v) for v in m):
            raise ValueError('invalid mark')
        x,y,dx,dy,r,a,*rgb=m
        if not 0<=x<w or not 0<=y<h or max(abs(dx),abs(dy))>64 or not .5<=r<=32 or not 0<a<=1 or any(not 0<=c<=255 for c in rgb):
            raise ValueError('mark outside bounds')


def render_plan(plan, stage=5):
    validate(plan)
    if type(stage) is not int or not 0<=stage<=5:
        raise ValueError('invalid stage')
    image=replay(plan['width'],plan['height'],plan['marks'][:plan['stages'][stage]['marks']])
    if stage==5 and digest(image)!=plan['pixel_sha256']:
        raise ValueError('replay digest mismatch')
    return image


def plan_bytes(plan):
    validate(plan)
    data=json.dumps(plan,separators=(',',':'),allow_nan=False).encode('utf-8')
    if len(data)>MAX_BYTES: raise ValueError('plan byte budget exceeded')
    return data


def load_plan(path):
    with open(path,'rb') as f:
        data=f.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES: raise ValueError('plan byte budget exceeded')
    plan=json.loads(data)
    validate(plan)
    return plan
