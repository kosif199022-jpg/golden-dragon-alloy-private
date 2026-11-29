"""Original perspective and lighting exercises, not extracted book content."""
import math
from .description_plan import _number,compile_plan


def project(point, focal=1., center=(.5,.5)):
    """Pinhole projection in camera space, positive z forward, y down."""
    if not isinstance(point,(tuple,list)) or len(point)!=3: raise ValueError("expected xyz")
    x,y,z=(_number(v,-1000,1000) for v in point)
    if z<=.01: raise ValueError("point behind near plane")
    f=_number(focal,.01,10)
    if not isinstance(center,(tuple,list)) or len(center)!=2: raise ValueError("invalid principal point")
    cx,cy=(_number(v,0,1) for v in center)
    return [cx+f*x/z,cy+f*y/z]


def perspective_box_plan():
    vertices=[(x,y,z) for z in (3.,5.) for y in (-.6,.6) for x in (-.8,.8)]
    points=[project(p) for p in vertices]
    edges=[(0,1),(1,3),(3,2),(2,0),(0,4),(1,5),(2,6),(3,7),(4,5),(5,7),(7,6),(6,4)]
    rows=[dict(points=[points[a],points[b]],width=2.5,pressure=.9) for a,b in edges]
    return dict(width=512,height=512,anchors={},strokes=rows)


def diffuse_value(normal,light,ambient=.18):
    """Lambertian value for an ideal diffuse surface; not full material shading."""
    def unit(v):
        if not isinstance(v,(tuple,list)) or len(v)!=3: raise ValueError("expected vector")
        a=[_number(x,-1e6,1e6) for x in v]
        n=math.sqrt(sum(x*x for x in a))
        if n<1e-12: raise ValueError("zero vector")
        return [x/n for x in a]
    n,l=unit(normal),unit(light)
    a=_number(ambient,0,1)
    return a+(1-a)*max(0.,min(1.,sum(x*y for x,y in zip(n,l))))


def value_scale_plan():
    """Five hatching swatches with increasing density, drawn with native strokes."""
    rows=[]
    for i,count in enumerate((2,4,7,11,17)):
        left=.08+i*.18
        for j in range(count):
            x=left+.13*(j+.5)/count
            rows.append(dict(points=[[x,.35],[x,.65]],width=2.5,pressure=1.,angle=0.))
    return dict(width=512,height=512,anchors={},strokes=rows)


def optics_spec(topic):
    if topic=="perspective-box": return compile_plan(**perspective_box_plan())
    if topic=="value-scale": return compile_plan(**value_scale_plan())
    raise ValueError("unknown optics topic")
