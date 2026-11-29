"""Original bounded vector, stitch and soft-rule drawing primitives."""
import math


def point(p):
    if not isinstance(p, (list, tuple)) or len(p) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) or abs(v)>10000 for v in p):
        raise ValueError('invalid point')
    return tuple(map(float,p))


def mix(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def cubic(points, tolerance=.001):
    """Adaptive de Casteljau subdivision; error bound from control hull."""
    if len(points)!=4 or not .00001<=tolerance<=10:
        raise ValueError('invalid cubic')
    p=tuple(map(point,points)); out=[p[0]]
    def visit(a,b,c,d,depth):
        err=max(math.dist(b,mix(a,d,1/3)),math.dist(c,mix(a,d,2/3)))
        if err<=tolerance:
            if d!=out[-1]: out.append(d)
            if len(out)>4096: raise ValueError('path budget')
            return
        if depth>=16: raise ValueError('subdivision budget')
        ab,bc,cd=mix(a,b,.5),mix(b,c,.5),mix(c,d,.5)
        abc,bcd=mix(ab,bc,.5),mix(bc,cd,.5); m=mix(abc,bcd,.5)
        visit(a,ab,abc,m,depth+1);visit(m,bcd,cd,d,depth+1)
    visit(*p,0)
    return out


def stitches(path, spacing=.025, fraction=.65):
    """Dash intervals in cumulative arc distance, with no jump across corners."""
    if not .001<=spacing<=1 or not .05<=fraction<=.95 or not 2<=len(path)<=4096:
        raise ValueError('invalid stitch parameters')
    out=[]; distance=0.
    for a,b in zip(path,path[1:]):
        a,b=point(a),point(b); length=math.dist(a,b)
        if length==0: continue
        stop=distance+length; k=math.floor(distance/spacing)
        if stop/spacing>4096: raise ValueError('stitch budget')
        while k*spacing<stop:
            lo=max(distance,k*spacing); hi=min(stop,(k+fraction)*spacing)
            if hi-lo>1e-10:
                out.append([mix(a,b,(lo-distance)/length),mix(a,b,(hi-distance)/length)])
            k+=1
        distance=stop
    return out


def soft_rule(position, center, radius, angle, q):
    """Smooth distance-weighted rotation; local visual rule, not Viscuit syntax."""
    p,c=point(position),point(center)
    if not .001<=radius<=10000 or not -180<=angle<=180 or not 0<=q<=1:
        raise ValueError('invalid visual rule')
    t=max(0.,1-math.dist(p,c)/radius); weight=t*t*(3-2*t)
    theta=math.radians(angle)*weight*math.sin(math.pi*q)**2
    x,y=p[0]-c[0],p[1]-c[1]
    return (c[0]+x*math.cos(theta)-y*math.sin(theta),c[1]+x*math.sin(theta)+y*math.cos(theta))


def art_plan(q=0.):
    """Native pen sample: six-petal embroidered ornament, soft motion by petal."""
    if not 0<=q<=1: raise ValueError('invalid phase')
    rows=[]
    def add(p,rgb,width):
        rows.append(dict(points=[list(v) for v in p],rgb=rgb,width=width,pressure=.9,angle=45,duration=.25))
    for k in range(6):
        theta=k*math.tau/6; u=(math.cos(theta),math.sin(theta));v=(-u[1],u[0]); c=(.5,.5)
        def at(r,s): return (.5+r*u[0]+s*v[0],.5+r*u[1]+s*v[1])
        tip=at(.34,0); moved=soft_rule(tip,c,.65,45*(-1)**k,q)
        delta=math.atan2(moved[1]-.5,moved[0]-.5)-theta
        def rot(p):
            x,y=p[0]-.5,p[1]-.5
            return (.5+x*math.cos(delta)-y*math.sin(delta),.5+x*math.sin(delta)+y*math.cos(delta))
        path=cubic([at(.04,0),at(.14,.16),at(.29,.12),tip]) + cubic([tip,at(.29,-.12),at(.14,-.16),at(.04,0)])[1:]
        path=[rot(p) for p in path]; add(path,[124,35,59],3.4)
        for s in stitches([rot(at(.05,0)),rot(at(.30,0))],.035,.62): add(s,[189,132,68],2.7)
    return dict(width=512,height=512,anchors={},strokes=rows)


def register(actions):
    import json
    from pathlib import Path
    def handle(args):
        if not args.approve_write:
            print(json.dumps({'ok':False,'error':'--approve-write required'}));return 3
        try:
            from .description_plan import compile_plan
            from .render import render_spec,png_bytes
            out=Path(args.out)
            if out.suffix.lower()!='.png': raise ValueError('PNG output required')
            data=png_bytes(render_spec(compile_plan(**art_plan(args.phase))))
            with out.open('xb') as f: f.write(data)
            print(json.dumps({'ok':True,'output':str(out)}));return 0
        except (ValueError,OSError,ImportError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 1
    p=actions.add_parser('japan-art',help='native Japanese-inspired vector/stitch sample')
    p.add_argument('--phase',type=float,default=0.);p.add_argument('--out',required=True)
    p.add_argument('--approve-write',action='store_true');p.set_defaults(ext_func=handle)
