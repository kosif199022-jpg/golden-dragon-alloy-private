"""Original, bounded animation exercises. Coordinates are in scene units."""
import math
import hashlib
import random


def finite(x, lo=-10000, hi=10000):
    if type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError('invalid number')
    return float(x)


def smooth(t):
    t=finite(t,0,1)
    return t*t*(3-2*t)


def squash(stretch):
    """3D volume-preserving scale, longitudinal axis Y."""
    y=finite(stretch,.4,2.5)
    x=1/math.sqrt(y)
    return (x,y,x)


def arc(points,t):
    """Cubic Bezier motion, endpoint easing, same dimension in all controls."""
    if len(points)!=4 or any(len(p)!=3 for p in points):raise ValueError('four XYZ points required')
    p=[tuple(map(finite,q)) for q in points];u=smooth(t);v=1-u
    return tuple(v**3*p[0][i]+3*v*v*u*p[1][i]+3*v*u*u*p[2][i]+u**3*p[3][i] for i in range(3))


def acting(t):
    """Anticipation, action, overshoot, settle; independent secondary channel."""
    t=finite(t,0,1)
    keys=((0,0),(.2,-.22),(.55,1),(.70,1.12),(1,1))
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if t<=b:
            primary=x+(y-x)*smooth((t-a)/(b-a));break
    lag=max(0,t-.08)
    secondary=.12*math.sin(8*math.pi*lag)*math.sin(math.pi*lag)**2
    return primary,secondary


def support(masses, feet):
    """Static sagittal/frontal-plane check, not a dynamic balance solver."""
    if not 1<=len(masses)<=128 or not 1<=len(feet)<=4:raise ValueError('invalid support input')
    rows=[(finite(x),finite(m,.0001,10000)) for x,m in masses]
    spans=[(finite(a),finite(b)) for a,b in feet]
    if any(a>b for a,b in spans):raise ValueError('reversed support')
    center=sum(x*m for x,m in rows)/sum(m for x,m in rows)
    lo=min(a for a,b in spans);hi=max(b for a,b in spans)
    margin=min(center-lo,hi-center)
    return {'center':center,'support':[lo,hi],'margin':margin,'balanced':margin>=0}


def head_landmarks(yaw,style=0):
    """Stable original head in 3D; orthographic yaw and front-face visibility."""
    yaw=finite(yaw,-180,180);style=finite(style,0,1);a=math.radians(yaw)
    model={'eye_l':(-.34,.08,.87),'eye_r':(.34,.08,.87),'nose':(0,-.12,1.04+.18*style),
           'mouth':(0,-.43,.87),'chin':(0,-.78,.36),'ear_l':(-.93,-.05,0),'ear_r':(.93,-.05,0)}
    out={}
    for k,(x,y,z) in model.items():
        px=x*math.cos(a)+z*math.sin(a);depth=z*math.cos(a)-x*math.sin(a)
        out[k]={'xy':[px,y],'depth':depth,'visible':depth>1e-8}
    return out


def tone(normal,light):
    """Four form-tone bands; cast shadow is a separate visibility input."""
    def unit(v):
        if len(v)!=3:raise ValueError('XYZ required')
        v=tuple(map(finite,v));n=math.sqrt(sum(x*x for x in v))
        if n<1e-9:raise ValueError('zero vector')
        return tuple(x/n for x in v)
    a,b=unit(normal),unit(light);d=sum(x*y for x,y in zip(a,b))
    return .30 if d<-.65 else .16 if d<0 else .57 if d<.65 else .94


def grid_transfer(point,source,target):
    """Map observed cell coordinates between rectangles, preserving proportions."""
    if any(len(v)!=n for v,n in ((point,2),(source,4),(target,4))):raise ValueError('bad rectangle')
    x,y=map(finite,point);a,b,w,h=map(finite,source);c,d,W,H=map(finite,target)
    if min(w,h,W,H)<=0 or not a<=x<=a+w or not b<=y<=b+h:raise ValueError('point outside source')
    return (c+(x-a)*W/w,d+(y-b)*H/h)


def stable_ticks(part_id,count):
    """Object-local deterministic texture positions, independent of frame."""
    if not isinstance(part_id,str) or not 1<=len(part_id)<=128 or type(count) is not int or not 1<=count<=512:raise ValueError('invalid texture')
    rng=random.Random(int.from_bytes(hashlib.sha256(part_id.encode()).digest()[:8],'big'))
    return [(rng.random(),rng.random(),rng.uniform(.01,.04)) for _ in range(count)]


def practice(day):
    """Original 365-slot exercise schedule, not a transcription of the book."""
    if type(day) is not int or not 1<=day<=365:raise ValueError('day 1..365 required')
    categories=('observation','tutorial','colour','imagination','relaxation')
    tasks=('grid_transfer','support','tone','head_landmarks','stable_ticks')
    i=(day-1)%5
    return {'day':day,'category':categories[i],'exercise':tasks[i],'difficulty':1+(day-1)//73}

def study_plan(frame,frames=72):
    """Original moving-volume exercise, compiled by the existing teacher renderer."""
    if type(frames) is not int or not 2<=frames<=720 or type(frame) is not int or not 0<=frame<frames:
        raise ValueError('invalid study frame')
    t=frame/(frames-1)
    x,y,_=arc(((.25,.67,0),(.37,.15,0),(.63,.15,0),(.75,.67,0)),t)
    primary,secondary=acting(t)
    sx,sy,_=squash(1+.36*math.sin(math.pi*t)-.26*math.exp(-((t-.94)/.05)**2))
    rx,ry=.09*sx,.09*sy
    rows=[]
    def stroke(points,width,rgb):
        rows.append({'points':[list(p) for p in points],'width':width,'rgb':list(rgb),'pressure':.9})
    stroke([(.10,.78),(.90,.78)],2,(150,130,108))
    # Ground shadow, separate from the four form-tone bands.
    stroke([(x-.10,.77),(x+.10,.77)],5,(113,98,91))
    stroke([(x+rx*math.cos(i*math.tau/64),y+ry*math.sin(i*math.tau/64)) for i in range(65)],3,(57,35,28))
    for i in range(-8,9):
        u=i/10;z=math.sqrt(1-u*u)
        points=[];v=0
        for j in range(15):
            v=-.95*z+1.90*z*j/14
            points.append((x+rx*v,y+ry*u))
        value=tone((0,-u,z),(-.5,.6,.7))
        stroke(points,3,(round(180*value),round(125*value),round(80*value)))
    for u,v,_ in stable_ticks('study-sphere',32):
        a,b=2*u-1,2*v-1
        if a*a+b*b<.70:stroke([(x+rx*a,y+ry*b),(x+rx*a+.004,y+ry*b-.003)],1,(106,72,52))
    # Secondary motion is visibly tied to the primary trajectory.
    stroke([(x,y-ry),(x+.04*primary,y-ry-.05),(x+.07*primary+secondary*.12,y-ry-.075)],2,(83,112,93))
    return {'width':480,'height':480,'anchors':{},'strokes':rows}


def register(actions):
    import json
    from pathlib import Path
    p=actions.add_parser('animation-study',help='Compile original moving-volume drawing exercise')
    p.add_argument('--frame',type=int,default=0);p.add_argument('--frames',type=int,default=72)
    p.add_argument('--out',required=True,type=Path);p.add_argument('--approve-write',action='store_true')
    def handle(a):
        from .receipts import approval_needed,write_json_receipt
        if not a.approve_write:return approval_needed(a.out,'pen.animation-study')
        try:
            if a.out.suffix.lower()!='.json' or a.out.exists():raise ValueError('new JSON required')
            from .description_plan import compile_plan
            data=study_plan(a.frame,a.frames);compile_plan(**data)
            write_json_receipt(a.out,data,'pen.animation-study',frame=a.frame)
            return 0
        except (ValueError,OSError,TypeError) as exc:
            print(json.dumps({'ok':False,'error':str(exc)}));return 1
    p.set_defaults(ext_func=handle)
