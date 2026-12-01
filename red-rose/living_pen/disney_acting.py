"""Original exercises from The Illusion of Life. PDF page references in GUIDE.
Numeric constraints are engineering choices, not artistic certification.
"""
from fractions import Fraction
import math


def unit(x):
    if type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1:
        raise ValueError('expected finite unit interval')
    return float(x)


def ease(t):
    t=unit(t);return t*t*(3-2*t)


def look(t, direction=1, corrected=True):
    """Coordinated gaze shift under a blink, followed by an intentional hold."""
    t=unit(t)
    if direction not in (-1,1):raise ValueError('direction must be +/-1')
    s=ease(max(0,min(1,(t-.30)/.20)))
    x=direction*(-.50+s)
    lid=1-.97*math.exp(-((t-.40)/.065)**2) if corrected else 1
    if not corrected:x+=.06*math.sin(90*t)
    return {'pupil_x':x,'aperture':lid,'brow':.12*s if corrected else 0}


def attitude(t, emotion='concern', corrected=True):
    """A held body pose carries the emotion; only purposeful small motion remains."""
    t=unit(t)
    presets={'concern':(-.18,-.12,.16),'resolve':(.17,.13,-.15),'relief':(.03,.06,.10)}
    if emotion not in presets:raise ValueError('unknown emotion')
    h,s,b=presets[emotion]
    if corrected:
        return {'head':h-.025*ease(t),'shoulders':s,'brow':b,'breath':.008*math.sin(2*math.pi*t)}
    return {'head':h+.16*math.sin(8*math.pi*t),'shoulders':-s,'brow':b,'breath':.045*math.sin(8*math.pi*t)}


def beat_frames(bpm,fps,count):
    """Absolute rational timing, not repeated rounded frame intervals."""
    if type(bpm) is not int or not 30<=bpm<=300 or type(fps) is not int or not 1<=fps<=120 or type(count) is not int or not 1<=count<=10000:
        raise ValueError('invalid beat grid')
    interval=Fraction(60*fps,bpm)
    return [round(i*interval) for i in range(count)]


def retarget(points,lengths,gain=1.):
    """Preserve character-specific bone lengths while interpreting reference directions."""
    if not 2<=len(points)<=64 or len(lengths)!=len(points)-1 or not .5<=gain<=1.5:raise ValueError('invalid chain')
    if any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in points):raise ValueError('invalid points')
    out=[tuple(points[0])]
    for a,b,L in zip(points,points[1:],lengths):
        if not math.isfinite(L) or not 0<L<=10:raise ValueError('invalid length')
        dx,dy=b[0]-a[0],b[1]-a[1]
        if math.hypot(dx,dy)<1e-8:raise ValueError('degenerate reference')
        ang=math.atan2(dy,dx)*gain;x,y=out[-1];out.append((x+L*math.cos(ang),y+L*math.sin(ang)))
    return out


def stage(subject, obstacle, candidates):
    """Choose framing by visible subject, non-overlap, and safe screen margins."""
    def box(b):
        if len(b)!=4 or not all(math.isfinite(v) for v in b) or b[2]<=b[0] or b[3]<=b[1]:raise ValueError('invalid box')
        return tuple(b)
    s,o=box(subject),box(obstacle)
    if not 1<=len(candidates)<=64:raise ValueError('candidate count')
    def intersect(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    area=(s[2]-s[0])*(s[3]-s[1]);results=[]
    for c in candidates:
        c=box(c);w,h=c[2]-c[0],c[3]-c[1];safe=(c[0]+.05*w,c[1]+.05*h,c[2]-.05*w,c[3]-.05*h)
        visible=intersect(s,c)/area;safe_fraction=intersect(s,safe)/area
        # Overlap is measured in projected world boxes; cropping does not cure occlusion.
        overlap=intersect(s,o)/area;size=min(1,area/(w*h)/.20)
        score=2*visible+safe_fraction+.4*size-overlap
        results.append({'crop':c,'score':score,'visible':visible,'safe':safe_fraction,'overlap':overlap})
    return max(results,key=lambda x:x['score'])


def calibrate():
    """Compare faulty and corrected versions using independently stated constraints."""
    ts=[i/120 for i in range(121)]
    def metrics(corrected):
        eye=[look(t,corrected=corrected) for t in ts];body=[attitude(t,corrected=corrected) for t in ts]
        return {'gaze_hold_jitter':max(x['pupil_x'] for x in eye[72:])-min(x['pupil_x'] for x in eye[72:]),
                'blink_min_aperture':min(x['aperture'] for x in eye),
                'shoulder_conflict':abs(body[0]['shoulders']+.12),
                'held_head_range':max(x['head'] for x in body)-min(x['head'] for x in body),
                'beat_drift_frames':float(abs((beat_frames(137,24,120)[-1] if corrected else 119*round(60*24/137))-Fraction(119*60*24,137)))}
    thresholds={'gaze_hold_jitter':.002,'blink_min_aperture':.08,'shoulder_conflict':.001,'held_head_range':.04,'beat_drift_frames':.5}
    a,b=metrics(False),metrics(True)
    return {k:{'before':a[k],'after':b[k],'threshold':v,'pass':a[k]>v and b[k]<=v} for k,v in thresholds.items()}


def portrait_plan(frame, frames=96, corrected=True):
    """Original head-and-shoulders study using the actual gaze and attitude channels."""
    if type(frame) is not int or type(frames) is not int or not 2<=frames<=720 or not 0<=frame<frames:raise ValueError('invalid frame')
    t=frame/(frames-1);g=look(t,corrected=corrected);a=attitude(t,corrected=corrected)
    dy=a['head']*.15;rows=[]
    def stroke(pts,w=2.5,c=(73,43,36)):
        rows.append({'points':[list(p) for p in pts],'width':w,'rgb':list(c),'pressure':.85})
    def ell(x,y,rx,ry,n=32):return [(x+rx*math.cos(i*math.tau/n),y+ry*math.sin(i*math.tau/n)) for i in range(n+1)]
    stroke(ell(.5,.40+dy,.19,.24),3.2)
    stroke([(.43,.60+dy),(.43,.69),(.32,.72+a['shoulders']*.1),(.22,.87)],3.5)
    stroke([(.57,.60+dy),(.57,.69),(.68,.72+a['shoulders']*.1),(.78,.87)],3.5)
    for x in (.425,.575):
        y=.40+dy;ry=.048*max(.03,g['aperture']);stroke(ell(x,y,.056,ry),2.5)
        if g['aperture']>.28:stroke(ell(x+g['pupil_x']*.055,y,.012,min(.019,ry*.7)),3,(35,46,42))
        stroke([(x-.055,y-.07-g['brow']*.10),(x,y-.083-g['brow']*.10),(x+.055,y-.07)],2.6)
    stroke([(.5,.42+dy),(.48,.48+dy),(.51,.49+dy)],1.9)
    stroke([(.456,.544+dy),(.5,.531+dy),(.544,.544+dy)],2.6)
    # Neckline and hair contours keep their identity through the motion.
    stroke([(.40,.71),(.50,.76+a['breath']),(.60,.71)],3)
    # Hair is a cap offset outside the skull ellipse (scale 1.07, slight crown volume), so it frames
    # the head instead of crossing it; same identity in every frame.
    cap=[]
    for k in range(13):
        th=math.radians(172+196*k/12);v=1.07+.03*math.sin(math.pi*k/12)
        cap.append((.5+.19*v*math.cos(th),.40+dy+.24*v*math.sin(th)))
    stroke(cap,4)
    return {'width':480,'height':480,'anchors':{},'strokes':rows}


def register(actions):
    import json
    from pathlib import Path
    p=actions.add_parser('disney-acting',help='Compile original acting study or calibration report')
    p.add_argument('mode',choices=['report','portrait']);p.add_argument('--frame',type=int,default=0);p.add_argument('--frames',type=int,default=96)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--approve-write',action='store_true')
    def handle(a):
        from .receipts import approval_needed,write_json_receipt
        if not a.approve_write:return approval_needed(a.out,'pen.disney-acting')
        try:
            if a.out.suffix.lower()!='.json' or a.out.exists():raise ValueError('new JSON required')
            data=calibrate() if a.mode=='report' else portrait_plan(a.frame,a.frames)
            if a.mode=='portrait':
                from .description_plan import compile_plan
                compile_plan(**data)
            write_json_receipt(a.out,data,'pen.disney-acting',indent=2,mode=a.mode)
            return 0
        except (ValueError,OSError,TypeError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 1
    p.set_defaults(ext_func=handle)
