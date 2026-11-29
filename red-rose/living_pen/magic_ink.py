"""Magic Ink: original deterministic 2.5D choreography, no foreign runtime."""
import math

STYLE = {'id': 'magic-ink', 'name': 'الحبر السحري', 'english': 'Magic Ink',
         'drawing': 'pen draw', 'palette': 'warm storybook', 'motion': 'soft articulated'}
CLIPS = ('idle', 'sway', 'side-step', 'arm-flow', 'stretch', 'squat', 'side-bend')


def ease(t):
    t = min(1., max(0., t))
    return t**3*(10+t*(-15+6*t))


def two_bone(root, end, a, b, side=1, projection=.22):
    """Exact lengths in XYZ; root/end in XY, knee bends partly in depth."""
    import numpy as np
    r, e = np.asarray(root,float), np.asarray(end,float)
    if r.shape!=(2,) or e.shape!=(2,) or not np.isfinite([*r,*e,a,b,projection]).all() or min(a,b)<=0 or side not in (-1,1) or not 0<=projection<=1:
        raise ValueError('invalid joint input')
    d=e-r; n=float(np.linalg.norm(d))
    if not abs(a-b)+1e-9<n<a+b-1e-9: raise ValueError('unreachable target')
    u=d/n; x=(a*a-b*b+n*n)/(2*n); y=math.sqrt(max(0.,a*a-x*x))
    k=r+x*u+side*y*projection*np.array([u[1],-u[0]])
    return np.array([*k,y*math.sqrt(1-projection**2)])


def spring(target, fps=24, omega=10.):
    """Analytic critical damping for piecewise constant target; no Euler drift."""
    import numpy as np
    target=np.asarray(target,float)
    if target.ndim!=1 or not 1<=len(target)<=3601 or not np.isfinite(target).all() or not 1<=fps<=120 or not 0<omega<=30:
        raise ValueError('invalid spring')
    out=np.empty_like(target); x=float(target[0]); v=0.; out[0]=x
    dt=1/fps; decay=math.exp(-omega*dt)
    for i,g in enumerate(target[1:],1):
        z=x-g; c=v+omega*z
        x=g+(z+c*dt)*decay; v=(v-omega*c*dt)*decay; out[i]=x
    return out


def pose(clip, q):
    """Normalized clip time 0..1, units chosen for a neutral 2.5D rig."""
    import numpy as np
    if clip not in CLIPS or not math.isfinite(q) or not 0<=q<=1: raise ValueError('invalid clip/time')
    env=ease(q/.12)*ease((1-q)/.12); wave=math.sin(2*math.pi*q)*env
    lift=math.sin(math.pi*q)**2
    x=y=lean=0.; arm_l=arm_r=12.; fore_l=fore_r=16.
    if clip in ('sway','side-step','arm-flow'):
        x=10*wave; y=3*lift; lean=5*wave
        arm_l=12+42*lift*(.5+.5*math.sin(2*math.pi*q)); arm_r=12+42*lift*(.5-.5*math.sin(2*math.pi*q))
        fore_l=arm_l+25*lift; fore_r=arm_r+25*lift
        if clip=='arm-flow':
            x=4*wave; lean=3*wave; arm_l=12+85*lift; arm_r=12+60*lift; fore_l=arm_l+15*lift; fore_r=arm_r+30*lift
    elif clip=='stretch': arm_l=arm_r=12+130*lift; fore_l=fore_r=16+135*lift
    elif clip=='squat': y=28*lift; arm_l=arm_r=12+25*lift; fore_l=fore_r=16+45*lift
    elif clip=='side-bend': x=8*wave; lean=10*wave; arm_l=12+100*max(0,wave); arm_r=12+100*max(0,-wave); fore_l=arm_l+4; fore_r=arm_r+4
    elif clip=='idle': y=1.4*lift
    joints={}; contacts=[]
    pelvis=np.array([x,200+y]); joints['pelvis']=[*pelvis,0.]
    angle=math.radians(lean); R=np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
    def upper(p): return pelvis+R@np.asarray(p,float)
    joints['neck']=[*upper([0,-125]),0.]; joints['head']=[*upper([0,-167]),0.]
    for side, label, aa, fa in [(-1,'left',arm_l,fore_l),(1,'right',arm_r,fore_r)]:
        hip=pelvis+[side*17,0]; ankle=np.array([side*22.,439.]); planted=True
        if clip=='side-step':
            start,end=(.15,.35) if side==1 else (.65,.85)
            if start<q<end:
                u=(q-start)/(end-start); ankle+= [side*18*math.sin(math.pi*u)**2,-12*math.sin(math.pi*u)**2]; planted=False
        knee=two_bone(hip,ankle,148,100,side)
        shoulder=upper([side*51,-110]); direction=lambda deg: R@np.array([side*math.sin(math.radians(deg)),math.cos(math.radians(deg))])
        elbow=shoulder+98*direction(aa); wrist=elbow+100*direction(fa)
        for name,p in [('hip',hip),('ankle',ankle),('shoulder',shoulder),('elbow',elbow),('wrist',wrist)]: joints[label+'_'+name]=[*p,0.]
        joints[label+'_knee']=knee.tolist(); contacts.append(planted)
    return {'joints':joints,'contacts':contacts,'lean':lean,'pelvis_x':x}


def motion_plan(clip, seconds=5, fps=24):
    import numpy as np
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or not 1<=seconds<=30 or type(fps) is not int or not 12<=fps<=60:
        raise ValueError('invalid duration or fps')
    n=round(seconds*fps)
    rows=[pose(clip,i/(n-1)) for i in range(n)]
    driver=np.clip(-.17*np.gradient([r['pelvis_x'] for r in rows],1/fps)+1.5*np.array([r['lean'] for r in rows]),-15,15)
    cloth=spring(driver,fps,9); braid=spring(driver*.42,fps,12)
    for r,c,b in zip(rows,cloth,braid): r.update(cloth=float(c),braid=float(b))
    return {'style':STYLE['id'],'clip':clip,'fps':fps,'frames':rows}


def register(actions):
    import json
    from pathlib import Path
    def handle(args):
        if not args.approve_write:
            print(json.dumps({'ok':False,'error':'--approve-write required'})); return 3
        try:
            out=Path(args.out)
            if out.suffix.lower()!='.json': raise ValueError('JSON output required')
            plan=motion_plan(args.clip,args.seconds,args.fps)
            with out.open('x',encoding='utf-8') as f: json.dump(plan,f,ensure_ascii=False,allow_nan=False)
            print(json.dumps({'ok':True,'style':STYLE['id'],'frames':len(plan['frames']),'output':str(out)})); return 0
        except (ValueError,OSError,ImportError) as e:
            print(json.dumps({'ok':False,'error':str(e)})); return 1
    p=actions.add_parser('magic-ink',help='export Magic Ink articulated motion plan')
    p.add_argument('clip',choices=CLIPS);p.add_argument('--seconds',type=float,default=5);p.add_argument('--fps',type=int,default=24)
    p.add_argument('--out',required=True);p.add_argument('--approve-write',action='store_true');p.set_defaults(ext_func=handle)
