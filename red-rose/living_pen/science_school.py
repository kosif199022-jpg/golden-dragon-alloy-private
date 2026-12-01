"""Bounded, original scientific geometry primitives for the Living Pen.
Pure functions; normalized image space for curves, arbitrary consistent units
for skeletal chains. No source text or third-party runtime copied.
"""
import math

def _num(x,lo,hi):
    if type(x) not in (float,int) or not math.isfinite(x) or not lo<=x<=hi:
        raise ValueError("invalid numeric input")
    return float(x)

def _pt(p,lo=-10000,hi=10000):
    if not isinstance(p,(list,tuple)) or len(p)!=2:
        raise ValueError("expected XY")
    return tuple(_num(x,lo,hi) for x in p)

def _mid(a,b):
    return tuple((x+y)*.5 for x,y in zip(a,b))

def _distance_segment(p,a,b):
    dx=b[0]-a[0];dy=b[1]-a[1];d=dx*dx+dy*dy
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/d)) if d else 0.
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)

def adaptive_cubic(points,tolerance=.001):
    """de Casteljau subdivision, bounded control-polygon distance to chord."""
    if not isinstance(points,(list,tuple)) or len(points)!=4:
        raise ValueError("expected four control points")
    p=tuple(_pt(v,0,1) for v in points)
    tol=_num(tolerance,.00005,.1)
    result=[p[0]]
    def visit(a,b,c,d,depth):
        if max(_distance_segment(b,a,d),_distance_segment(c,a,d))<=tol:
            if d!=result[-1]:result.append(d)
            return
        if depth>=12 or len(result)>=4095:raise ValueError("curve budget exceeded")
        ab,bc,cd=_mid(a,b),_mid(b,c),_mid(c,d)
        abc,bcd=_mid(ab,bc),_mid(bc,cd)
        m=_mid(abc,bcd)
        visit(a,ab,abc,m,depth+1);visit(m,bcd,cd,d,depth+1)
    visit(*p,0)
    if len(result)<2:raise ValueError("degenerate curve")
    return [list(v) for v in result]

def two_link(root,target,upper,lower,bend=1):
    """Planar limb solver; clamps unreachable targets without stretching bones."""
    a,b=_pt(root),_pt(target)
    u,l=_num(upper,.0001,10000),_num(lower,.0001,10000)
    if type(bend) is not int or bend not in (-1,1):raise ValueError("invalid bend")
    dx,dy=b[0]-a[0],b[1]-a[1];raw=math.hypot(dx,dy)
    ex,ey=(dx/raw,dy/raw) if raw else (1.,0.)
    d=max(abs(u-l),min(u+l,raw))
    if d<1e-12:
        joint=(a[0],a[1]+bend*u);end=a
    else:
        along=(u*u-l*l+d*d)/(2*d)
        off=bend*math.sqrt(max(0.,u*u-along*along))
        joint=(a[0]+along*ex-off*ey,a[1]+along*ey+off*ex)
        end=(a[0]+d*ex,a[1]+d*ey)
    return dict(root=list(a),joint=list(joint),end=list(end),clamped=abs(raw-d)>1e-9)

def projectile(origin,velocity,gravity,t):
    """Analytic uniform-gravity motion. Positive Y down."""
    x,y=_pt(origin);vx,vy=_pt(velocity)
    g=_num(gravity,0,10000);t=_num(t,0,60)
    return [x+vx*t,y+vy*t+.5*g*t*t]

def science_plan(topic):
    """Original normalized visual exercises for the native stroke compiler."""
    if topic=="adaptive-curve":
        points=adaptive_cubic(((.12,.75),(.12,.08),(.88,.12),(.88,.75)))
    elif topic=="joint-chain":
        r=two_link((.18,.30),(.72,.64),.36,.33)
        points=[r["root"],r["joint"],r["end"]]
    elif topic=="gravity-arc":
        points=[projectile((.08,.75),(.84,-2.2),4.4,i/40) for i in range(41)]
    elif topic=="spring-follow":
        points=[[.08+.84*i/120,.5+spring_offset(.28,0,1,42,3,4*i/120)] for i in range(121)]
    else:raise ValueError("unknown science topic")
    return dict(width=512,height=512,anchors={},strokes=[dict(points=points,width=5,pressure=.95,angle=45)])

def spring_offset(displacement, velocity, mass, stiffness, damping, t):
    """Analytic damped linear spring, relative to a stationary equilibrium.
    Handles under-, critically and over-damped cases without time-step drift.
    Intended for small secondary-motion offsets, not full cloth simulation.
    """
    x=_num(displacement,-10000,10000)
    v=_num(velocity,-10000,10000)
    m=_num(mass,.001,1000)
    k=_num(stiffness,.001,100000)
    c=_num(damping,0,100000)
    t=_num(t,0,60)
    a=c/(2*m)
    w2=k/m
    delta=w2-a*a
    if abs(delta)<=1e-10*max(w2,a*a,1):
        return math.exp(-a*t)*(x+(v+a*x)*t)
    if delta>0:
        w=math.sqrt(delta)
        return math.exp(-a*t)*(x*math.cos(w*t)+(v+a*x)/w*math.sin(w*t))
    q=math.sqrt(-delta)
    r1=-w2/(a+q)
    r2=-a-q
    A=(v-r2*x)/(r1-r2)
    return A*math.exp(r1*t)+(x-A)*math.exp(r2*t)

def limited_two_link(root,target,upper,lower,flex_min=0.,flex_max=150.,bend=1):
    """Planar hinge with configurable flexion measured from straight.
    Bounds are rig parameters, not universal human anatomical measurements.
    """
    u,l=_num(upper,.0001,10000),_num(lower,.0001,10000)
    lo,hi=_num(flex_min,0,180),_num(flex_max,0,180)
    if lo>hi:raise ValueError("reversed flexion bounds")
    a,b=_pt(root),_pt(target)
    dx,dy=b[0]-a[0],b[1]-a[1]
    raw=math.hypot(dx,dy)
    def reach(deg):
        return math.sqrt(max(0.,(u-l)**2+4*u*l*math.cos(math.radians(deg)/2)**2))
    d=max(reach(hi),min(reach(lo),raw))
    ex,ey=(dx/raw,dy/raw) if raw else (1.,0.)
    result=two_link(a,(a[0]+d*ex,a[1]+d*ey),u,l,bend)
    result["clamped"]=abs(raw-d)>1e-9
    return result
