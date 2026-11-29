"""Relative stroke interchange and bounded Quick Draw coordinate import.
No dataset download or model training. Pen flag describes the current movement.
"""
import math
from .description_plan import _number,compile_plan


def delta_plan(steps,width=512,height=512,start=None,ink=(25,20,18),nib_width=3,speed=120):
    if any(type(v) is not int or not 2<=v<=2048 for v in (width,height)):
        raise ValueError("invalid canvas")
    if not isinstance(steps,(list,tuple)) or not 1<=len(steps)<=4096:
        raise ValueError("invalid step count")
    if start is None: start=((width-1)/2,(height-1)/2)
    if not isinstance(start,(list,tuple)) or len(start)!=2: raise ValueError("invalid start")
    x,y=_number(start[0],0,width-1),_number(start[1],0,height-1)
    speed=_number(speed,1,2000)
    rows=[]
    for step in steps:
        if not isinstance(step,(list,tuple)) or len(step)!=3: raise ValueError("expected dx,dy,pen")
        dx,dy=(_number(v,-2048,2048) for v in step[:2])
        flag=step[2]
        if type(flag) is not int or flag not in (0,1): raise ValueError("pen must be 0 or 1")
        nx,ny=_number(x+dx,0,width-1),_number(y+dy,0,height-1)
        distance=math.hypot(dx,dy)
        if flag and distance>=1e-8:
            duration=distance/speed
            if not .001<=duration<=60: raise ValueError("movement duration outside budget")
            rows.append(dict(points=[[x/(width-1),y/(height-1)],[nx/(width-1),ny/(height-1)]],
                             rgb=list(ink),width=nib_width,pressure=1.,
                             angle=(math.degrees(math.atan2(dy,dx))+90)%360,duration=duration))
            if len(rows)>256: raise ValueError("native stroke budget exceeded")
        x,y=nx,ny
    plan=dict(width=width,height=height,anchors={},strokes=rows)
    compile_plan(**plan)
    return plan


def quickdraw_steps(drawing,width=512,height=512,margin=20):
    """Convert raw [x,y,t] or simplified [x,y] strokes, preserve order and aspect.
    Timestamps and single-point dots are not yet represented by this adapter.
    """
    if any(type(v) is not int or not 2<=v<=2048 for v in (width,height)):
        raise ValueError("invalid canvas")
    margin=_number(margin,0,(min(width,height)-2)/2)
    if not isinstance(drawing,list) or not 1<=len(drawing)<=128: raise ValueError("invalid drawing")
    paths=[]; count=0
    for s in drawing:
        if not isinstance(s,list) or len(s) not in (2,3) or not all(isinstance(v,list) for v in s):
            raise ValueError("invalid source stroke")
        if not len(s[0]) or any(len(v)!=len(s[0]) for v in s): raise ValueError("unequal axis lengths")
        count+=len(s[0])
        if count>4096: raise ValueError("source point budget exceeded")
        p=[(_number(x,-1e6,1e6),_number(y,-1e6,1e6)) for x,y in zip(s[0],s[1])]
        if len(s)==3:
            times=[_number(t,0,1e9) for t in s[2]]
            if any(a>b for a,b in zip(times,times[1:])): raise ValueError("unordered timestamps")
        paths.append(p)
    xs=[x for p in paths for x,y in p]; ys=[y for p in paths for x,y in p]
    sx=max(xs)-min(xs);sy=max(ys)-min(ys)
    if max(sx,sy)==0: raise ValueError("point-only drawing")
    scale=min((width-1-2*margin)/sx if sx else math.inf,(height-1-2*margin)/sy if sy else math.inf)
    ox=(width-1-sx*scale)/2;oy=(height-1-sy*scale)/2
    x=y=0.;steps=[]
    for path in paths:
        for i,(px,py) in enumerate(path):
            nx=min(width-1,max(0.,ox+(px-min(xs))*scale))
            ny=min(height-1,max(0.,oy+(py-min(ys))*scale))
            steps.append([nx-x,ny-y,int(i>0)])
            x,y=nx,ny
    return steps
