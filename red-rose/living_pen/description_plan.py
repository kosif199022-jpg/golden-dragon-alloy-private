"""Compile teacher-supplied normalized geometry to native qalam strokes.
No natural language inference, network, model calls or file writes.
"""
import math


def _number(v, lo, hi):
    if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError("invalid or out-of-range numeric value")
    return float(v)


def compile_plan(width, height, anchors, strokes):
    if any(type(v) is not int or not 2 <= v <= 2048 for v in (width,height)):
        raise ValueError("canvas dimensions must be 2..2048")
    if not isinstance(anchors,dict) or len(anchors)>256:
        raise ValueError("invalid anchors")
    def pair(p,lo,hi):
        if not isinstance(p,(list,tuple)) or len(p)!=2:
            raise ValueError("expected XY pair")
        return tuple(_number(v,lo,hi) for v in p)
    a={k:pair(v,0,1) for k,v in anchors.items()}
    if not isinstance(strokes,list) or not 1<=len(strokes)<=256:
        raise ValueError("expected 1..256 strokes")
    rows=[]
    time=0.
    for s in strokes:
        if not isinstance(s,dict) or set(s)-{"anchor","points","pressure","rgb","width","angle","duration"}:
            raise ValueError("unknown stroke field")
        anchor=s.get("anchor")
        if anchor is not None and (not isinstance(anchor,str) or anchor not in a):
            raise ValueError("unknown anchor")
        origin=a[anchor] if anchor is not None else (0.,0.)
        points=s.get("points")
        if not isinstance(points,list) or not 2<=len(points)<=4096:
            raise ValueError("invalid point count")
        xy=[]
        for p in points:
            x,y=pair(p,-1 if anchor is not None else 0,1)
            x=_number(x+origin[0],0,1)*(width-1)
            y=_number(y+origin[1],0,1)*(height-1)
            if xy and math.hypot(x-xy[-1][0],y-xy[-1][1])<1e-9:
                raise ValueError("consecutive duplicate points")
            xy.append([x,y])
        pressure=_number(s.get("pressure",1),0,1)
        rgb=s.get("rgb",[25,20,18])
        if not isinstance(rgb,(list,tuple)) or len(rgb)!=3 or any(type(v) is not int or not 0<=v<=255 for v in rgb):
            raise ValueError("invalid RGB")
        duration=_number(s.get("duration",1),.001,60)
        rows.append(dict(points=xy,pressure=pressure,pigment=list(rgb),duration=duration,
                         start_time=time,nib=dict(width=_number(s.get("width",3),.01,100),
                                                  angle=_number(s.get("angle",45),-360,360))))
        time+=duration
    return dict(width=width,height=height,background=[250,245,233],supersample=4,strokes=rows)
