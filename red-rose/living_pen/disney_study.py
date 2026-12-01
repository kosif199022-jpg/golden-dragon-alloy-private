"""Original study exercises inspired by The Illusion of Life, chapter 3.
Deterministic parameter calibration; not autonomous learning or artistic certification.
"""
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class Lesson:
    name: str
    pages: str
    goal: str
    candidates: tuple
    tolerance: float

LESSONS=(
 Lesson('squash_stretch','47–50','Preserve projected area through deformation', (0,.5,1),1e-8),
 Lesson('anticipation','50–52','Prepare with a readable opposing motion', (0,.08,.20),.005),
 Lesson('staging','52–55','Separate focal silhouettes in screen space', (.1,.25,.45),.001),
 Lesson('straight_ahead_pose_to_pose','55–57','Respect key poses while adding bounded sequential motion', (1,.5,0),.001),
 Lesson('follow_through_overlap','58–61','Retain lag then settle after primary stop', (0,.05,.16),.005),
 Lesson('slow_in_slow_out','61','Ease at both ends of a move', (0,.5,1),.0005),
 Lesson('arcs','61–62','Preserve curved trajectory through endpoints', (0,.5,1),.005),
 Lesson('secondary_action','62–63','Keep secondary gesture subordinate', (.8,.5,.2),.001),
 Lesson('timing','63–64','Meet event timing and explicit hold', (0,1,2),0),
 Lesson('exaggeration','64–65','Amplify intended signal without changing direction', (1,1.2,1.5),.01),
 Lesson('solid_drawing','65–67','Project a consistent rigid volume under rotation', (0,.5,1),1e-8),
 Lesson('appeal_proxy','67–68','Differentiate silhouettes (limited proxy, not artistic appeal)', (0,.15,.35),.001),
)

def smooth(t):return t*t*(3-2*t)
def clamp(t):return max(0.,min(1.,t))
def motion(name,p,t,scale=1.):
    if name=='squash_stretch':
        y=1+.45*scale*math.sin(2*math.pi*t);return (y**(-p),y)
    if name=='anticipation':return -p*math.sin(math.pi*t/.2) if t<.2 else smooth((t-.2)/.8)
    if name=='staging':return (0.,p*scale)
    if name=='straight_ahead_pose_to_pose':return smooth(t)+.07*math.sin(4*math.pi*t)+p*.08*t
    if name=='follow_through_overlap':
        x=smooth(clamp(t/.55));y=smooth(clamp((t-p)/.55));return x,y
    if name=='slow_in_slow_out':return (1-p)*t+p*smooth(t)
    if name=='arcs':return t,p*scale*4*t*(1-t)
    if name=='secondary_action':return math.sin(math.pi*t),p*math.sin(4*math.pi*t)*math.sin(math.pi*t)
    if name=='timing':return min(12,max(0,round(t*24)-int(p)))
    if name=='exaggeration':return p*scale*math.sin(math.pi*t)
    if name=='solid_drawing':
        a=math.pi*t;x,y=scale,.4*scale
        return x*math.cos(a)-p*y*math.sin(a),x*math.sin(a)+p*y*math.cos(a)
    if name=='appeal_proxy':return (1.,1+p*scale)
    raise ValueError(name)

def error(name,p,scale=1.):
    f=lambda t:motion(name,p,t,scale)
    ts=[i/120 for i in range(121)]
    if name=='squash_stretch':return max(abs(x*y-1) for x,y in map(f,ts))
    if name=='anticipation':return max(0,.18+f(.1),abs(f(1)-1))
    if name=='staging':return max(0,.39*scale-abs(f(.5)[1]-f(.5)[0]))
    if name=='straight_ahead_pose_to_pose':return max(abs(f(0)),abs(f(1)-1),abs(f(.5)-.5))
    if name=='follow_through_overlap':return max(0,.07-(f(.55)[0]-f(.55)[1]),abs(f(1)[0]-f(1)[1]))
    if name=='slow_in_slow_out':return max(abs(f(.01)-f(0)),abs(f(1)-f(.99)))/.01/100
    if name=='arcs':return max(abs(f(0)[1]),abs(f(1)[1]),abs(f(.5)[1]-scale))
    if name=='secondary_action':return max(0,max(abs(f(t)[1]) for t in ts)-.25)
    if name=='timing':return abs(f(.5)-10)+abs(f(1)-12)+abs(f(0))
    if name=='exaggeration':return max(0,1.4*scale-f(.5),f(.5)-1.7*scale)
    if name=='solid_drawing':return max(abs(math.hypot(*f(t))-math.hypot(scale,.4*scale)) for t in ts)
    if name=='appeal_proxy':return max(0,.30*scale-abs(f(.5)[1]-f(.5)[0]))
    raise ValueError(name)

def study(lesson):
    attempts=[];chosen=None
    for p in lesson.candidates:
        loss=error(lesson.name,p)
        attempts.append({'parameter':p,'error':loss,'pass':loss<=lesson.tolerance})
        if loss<=lesson.tolerance:
            chosen=p;break
    heldout=[]
    if chosen is not None:
        for s in (.8,1.2):
            loss=error(lesson.name,chosen,s);heldout.append({'scale':s,'error':loss,'pass':loss<=lesson.tolerance})
    return {'lesson':lesson.name,'pdf_pages':lesson.pages,'goal':lesson.goal,'tolerance':lesson.tolerance,'attempts':attempts,'selected':chosen,'holdout':heldout,'pass':chosen is not None and all(x['pass'] for x in heldout),'visual_review':'not certified'}

def ball_plan(frame, frames=72, corrected=True):
    """Generate an original two-bounce normalized teacher plan for Living Pen."""
    if type(frame) is not int or type(frames) is not int or not 2<=frames<=720 or not 0<=frame<frames:
        raise ValueError('invalid frame')
    t=frame/(frames-1);u=(t*2)%1 if frame<frames-1 else 1
    height=(.28 if t<.5 else .17)*4*u*(1-u)
    sy=1+.18*abs(2*u-1)-.40*math.exp(-(min(u,1-u)/.06)**2)
    sx=sy**(-study(LESSONS[0])['selected']) if corrected else 1
    r=.075;rx=r*sx;ry=r*sy;x=.22+.56*t;y=.78-height-(ry if corrected else r)
    rows=[]
    def stroke(points,width,rgb):rows.append({'points':[list(p) for p in points],'width':width,'rgb':list(rgb),'pressure':.9})
    stroke([(.07,.78),(.93,.78)],2,(155,125,101))
    stroke([(x+rx*math.cos(i*math.tau/64),y+ry*math.sin(i*math.tau/64)) for i in range(65)],3,(79,50,33))
    for k in range(-7,8):
        v=k/8;half=rx*math.sqrt(1-v*v)*.92
        stroke([(x-half,y+ry*v),(x+half,y+ry*v)],2.8,(190,117+max(0,-k)*5,69))
    return {'width':480,'height':480,'anchors':{},'strokes':rows}

def register(actions):
    import json
    from pathlib import Path
    p=actions.add_parser('disney-study',help='Calibrate original animation exercises or compile a ball frame')
    p.add_argument('mode',choices=['report','ball']);p.add_argument('--frame',type=int,default=0)
    p.add_argument('--out',required=True,type=Path);p.add_argument('--approve-write',action='store_true')
    def handle(a):
        from .receipts import approval_needed,write_json_receipt
        if not a.approve_write:return approval_needed(a.out,'pen.disney-study')
        try:
            if a.out.suffix.lower()!='.json' or a.out.exists():raise ValueError('new JSON required')
            if a.mode=='report':data=[study(l) for l in LESSONS]
            else:
                from .description_plan import compile_plan
                data=ball_plan(a.frame);compile_plan(**data)
            write_json_receipt(a.out,data,'pen.disney-study',indent=2,mode=a.mode)
            return 0
        except (ValueError,OSError,TypeError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 1
    p.set_defaults(ext_func=handle)

if __name__=='__main__':
    import json
    print(json.dumps([study(l) for l in LESSONS],indent=2))
