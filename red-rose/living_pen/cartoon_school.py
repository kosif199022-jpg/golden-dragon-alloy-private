"""Original reference-derived geometry lessons; no copied source illustrations."""
import argparse
import hashlib
import json
import math
from pathlib import Path

SOURCES = {
    'animal': 'Whitaker, Encyclopedia of Cartooning Techniques, PDF pp.15-20,31-32',
    'expression': "Bishop, Cartoonist's Bible, PDF pp.176-179,116-117",
    'grip': 'Hirata, Drawing Manga: People and Poses, PDF pp.8-13,31-34,37,50',
    'ink': 'TOON Guide, PDF pp.3-5',
}

def number(x, lo=0, hi=1):
    if type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi:
        raise ValueError('invalid numeric input')
    return float(x)

def ellipse(x,y,rx,ry,n=32):
    return [(x+rx*math.cos(2*math.pi*i/n),y+ry*math.sin(2*math.pi*i/n)) for i in range(n+1)]

def stroke(points,width=2.5,color=(52,35,31)):
    return {'points':[list(p) for p in points],'width':width,'rgb':list(color),'pressure':.9}

def plan(rows):
    return {'width':480,'height':480,'anchors':{},'strokes':rows}

def lerp(a,b,t):
    t=number(t);return a+(b-a)*t*t*(3-2*t)

def elbow(shoulder,hand,a,b):
    a=number(a,.001,1);b=number(b,.001,1)
    x,y=map(number,shoulder);tx,ty=map(number,hand)
    dx,dy=tx-x,ty-y;d=math.hypot(dx,dy)
    if d<1e-8 or d>a+b or d<abs(a-b):raise ValueError('unreachable grip')
    u=(a*a-b*b+d*d)/(2*d);v=math.sqrt(max(0,a*a-u*u))
    return (x+(dx*u-dy*v)/d,y+(dy*u+dx*v)/d)

def grip(t):
    t=number(t);s=(.42,.42);h=(lerp(.68,.61,t),lerp(.57,.37,t));e=elbow(s,h,.18,.18)
    x,y=h
    return plan([stroke(ellipse(.46,.24,.085,.10)),stroke([(.48,.34),(.45,.48),(.48,.63)],1.3),
        stroke([(.32,.45),(.56,.39)],1.5),stroke([(.36,.60),(.57,.65)],1.5),
        stroke([(.36,.60),(.34,.75),(.30,.88),(.38,.88)]),stroke([(.57,.65),(.55,.77),(.59,.88),(.67,.88)]),
        stroke([s,e,h],4),stroke([(x-.03,y+.055),(x,y),(x+.17,y-.30)],4),stroke(ellipse(x,y,.025,.033))])

EXP={'neutral':(.035,.012,.016),'joy':(.025,.025,.028),'fear':(.053,.042,.045),'surprise':(.061,.065,.025)}

# Shape cues that carry the emotion beyond size (Bishop: brows and mouth corners read first).
# brow_tilt > 0 lifts the inner ends (worry/fear); mouth_curve > 0 lifts the corners (smile);
# open_mouth selects an open oval instead of a line.
SHAPE={'neutral':(0.,0.,False),'joy':(-.004,.05,False),'fear':(.03,-.035,True),'surprise':(.012,0.,True)}

def expression(t,emotion='surprise'):
    t=number(t)
    if emotion not in EXP:raise ValueError('unknown expression')
    eye,brow,mouth=[lerp(a,b,t) for a,b in zip(EXP['neutral'],EXP[emotion])]
    tilt,curve=[lerp(a,b,t) for a,b in zip(SHAPE['neutral'][:2],SHAPE[emotion][:2])]
    opened=SHAPE[emotion][2] and t>0
    r=[stroke(ellipse(.5,.49,.27,.33),3)]
    for x in (.40,.60):
        inner=1 if x<.5 else -1   # +1: the inner end lies to the right of this brow
        lift=lambda end:tilt if end==inner else -tilt*.4
        r.extend([stroke(ellipse(x,.43,.065,eye)),stroke(ellipse(x,.435,.013,.015)),
                  stroke([(x-.058,.43-eye-brow-lift(-1)),(x,.421-eye-brow),(x+.058,.43-eye-brow-lift(1))])])
    r.append(stroke([(.5,.46),(.475,.55),(.52,.56)]))
    if opened:
        r.append(stroke(ellipse(.5,.64+curve*-.3,.055-abs(curve)*.3,mouth)))
    else:
        w=.07+max(0,curve)*.4
        r.append(stroke([(.5-w,.64-curve),(.5-w*.5,.64+curve*.35),(.5,.64+curve*.5),(.5+w*.5,.64+curve*.35),(.5+w,.64-curve)],2.6))
    return plan(r)

def animal(t):
    t=number(t);r=[stroke(ellipse(.48,.57,.29,.16),3),stroke(ellipse(.27,.40,.13,.13),3)]
    for x in (.20,.34):r.append(stroke(ellipse(x,.29,.045,.048)))
    for x in (.23,.30):r.append(stroke(ellipse(x,.40,.023,.032)))
    r.append(stroke(ellipse(.235,.465,.048,.032)))
    for i in range(4):
        x=.31+.12*i;d=.034*math.sin(2*math.pi*t+i*math.pi)
        r.append(stroke([(x,.63),(x+d,.73),(x+d-.02,.80),(x+d+.045,.80)],3))
    r.append(stroke([(.74,.55),(.82,.48),(.86,.36),(.84,.30)]))
    for i in range(18):
        a=-2.6+i*4.8/17;x=.27+.145*math.cos(a);y=.40+.145*math.sin(a)
        r.append(stroke([(x,y),(x+.027*math.cos(a+.3),y+.031*math.sin(a+.3))],1.3,(113,83,65)))
    return plan(r)

def ink_polygon(points,width=.014,stroke_id='ink-demo'):
    width=number(width,.001,.06)
    if not 3<=len(points)<=512 or not isinstance(stroke_id,str) or len(stroke_id)>128:raise ValueError('invalid stroke')
    pts=[tuple(map(number,p)) for p in points]
    if any(len(p)!=2 for p in pts) or any(math.dist(a,b)<1e-7 for a,b in zip(pts,pts[1:])):raise ValueError('invalid points')
    left=[];right=[]
    for i,(x,y) in enumerate(pts):
        ax,ay=pts[max(0,i-1)];bx,by=pts[min(len(pts)-1,i+1)]
        dx,dy=bx-ax,by-ay;d=math.hypot(dx,dy)
        if d<1e-7:raise ValueError('undefined tangent')
        u=i/(len(pts)-1);seed=hashlib.sha256(f'{stroke_id}:{i}'.encode()).digest()[0]
        r=width*.5*(.1+.9*math.sin(math.pi*u))*(.88+.24*seed/255)
        left.append((x-r*dy/d,y+r*dx/d));right.append((x+r*dy/d,y-r*dx/d))
    return left+right[::-1]

def ink(t):
    number(t);pts=[(.15+.70*i/36,.50+.13*math.sin(2*math.pi*i/36)) for i in range(37)]
    p=ink_polygon(pts,.038,'academy-original')
    return plan([stroke(p+[p[0]],1.5)]+[stroke([(x,y-.035),(x+.015,y-.058)],1.2) for x,y in pts[::3]])

def lesson(name,t=1,emotion='surprise'):
    if name=='expression':return expression(t,emotion)
    if name not in ('animal','grip','ink'):raise ValueError('unknown lesson')
    return {'animal':animal,'grip':grip,'ink':ink}[name](t)

def register(actions):
    p=actions.add_parser('cartoon-lesson',help='Reference-derived teacher geometry')
    p.add_argument('lesson',choices=list(SOURCES));p.add_argument('--amount',type=float,default=1)
    p.add_argument('--emotion',choices=list(EXP),default='surprise')
    p.add_argument('--out',required=True,type=Path);p.add_argument('--approve-write',action='store_true')
    def handle(a):
        from .receipts import approval_needed,write_json_receipt
        if not a.approve_write:return approval_needed(a.out,'pen.cartoon-lesson')
        try:
            if a.out.suffix.lower()!='.json' or a.out.exists():raise ValueError('new JSON required')
            data=lesson(a.lesson,a.amount,a.emotion)
            from .description_plan import compile_plan
            compile_plan(**data)
            write_json_receipt(a.out,data,'pen.cartoon-lesson',lesson=a.lesson,source=SOURCES[a.lesson])
            return 0
        except (ValueError,OSError,TypeError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 1
    p.set_defaults(ext_func=handle)
