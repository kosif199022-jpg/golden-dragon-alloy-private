"""Experimental native media kernel; original implementation, no external runtime.

Mass field on a unit pixel grid, discrete L1 norm. No-flux diffusion uses
forward Euler, r in [0, 1/4], first order time / second order interior space.
This is a scalar pigment approximation, not a complete watercolor solver.
"""
import math
import numpy as np
from .strokes import Stroke, number

def bounded(v, name, lo, hi):
    v = number(v, name)
    if not lo <= v <= hi:
        raise ValueError(f"{name} outside bounds")
    return v

def diffuse(mass, rate=0.18, steps=4):
    rate = bounded(rate, "rate", 0, .25)
    if type(steps) is not int or not 0 <= steps <= 64:
        raise ValueError("steps must be 0..64")
    u = np.asarray(mass, dtype=float).copy()
    if u.ndim != 2 or not u.size or u.size > 4_194_304 or not np.isfinite(u).all() or np.any(u < 0):
        raise ValueError("invalid mass field")
    for _ in range(steps):
        v = np.pad(u, 1, mode="edge")
        u = (1-4*rate)*u + rate*(v[:-2,1:-1]+v[2:,1:-1]+v[1:-1,:-2]+v[1:-1,2:])
    return u

MEDIA = {
    "ink": (1.0,.12,2,0.08),
    "watercolor": (1.0,.20,12,.12),
    "graphite": (.28,0.,0,.42),
    "charcoal": (.65,0.,0,.60),
    "oil": (1.6,0.,0,.06),
    "bristle": (.9,.04,1,.25),
}

def pigment_field(stroke, width, height, medium="ink", radius=5., seed=0):
    if not isinstance(stroke, Stroke) or medium not in MEDIA:
        raise ValueError("invalid stroke or medium")
    if type(width) is not int or type(height) is not int or not 1<=width<=2048 or not 1<=height<=2048:
        raise ValueError("invalid canvas")
    radius = bounded(radius, "radius", .5, 32)
    if type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("invalid seed")
    load, rate, steps, grain = MEDIA[medium]
    n=max(2,math.ceil(stroke.length)+1)
    if n>12000:
        raise ValueError("stroke sampling budget exceeded")
    xy, tangent, _, pressure, tilt=stroke.at_distance(np.linspace(0,stroke.length,n))
    field=np.zeros((height,width),dtype=float)
    rng=np.random.default_rng(seed)
    remaining=1.
    for (x,y), (tx,ty), p, t in zip(xy,tangent,pressure,tilt):
        if p<=0:
            continue
        r=radius*(.25+.75*p)
        extent=math.ceil(2*r)
        x0,x1=max(0,math.floor(x)-extent),min(width,math.floor(x)+extent+1)
        y0,y1=max(0,math.floor(y)-extent),min(height,math.floor(y)+extent+1)
        if x0>=x1 or y0>=y1:
            continue
        yy,xx=np.ogrid[y0:y1,x0:x1]
        dx,dy=xx-x,yy-y
        along=dx*tx+dy*ty
        across=-dx*ty+dy*tx
        stretch=1+.5*t/90
        w=np.exp(-2*((along/(r*stretch))**2+(across/r)**2))
        w*=1-grain*rng.random(w.shape)
        total=w.sum()
        if total>0:
            field[y0:y1,x0:x1]+=w*(load*p*remaining/total)
        if medium in ("ink","bristle"):
            remaining=max(.15,remaining-.0008*p)
    return diffuse(field,rate,steps)

def render_media(spec):
    if not isinstance(spec,dict) or set(spec)-{"width","height","background","strokes","medium","radius","seed"}:
        raise ValueError("invalid media spec")
    from .render import rgb
    w,h=spec.get("width",512),spec.get("height",512)
    if type(w) is not int or type(h) is not int or not 1<=w<=2048 or not 1<=h<=2048:
        raise ValueError("invalid canvas")
    rows=spec.get("strokes")
    if not isinstance(rows,list) or not 1<=len(rows)<=64:
        raise ValueError("1..64 strokes required")
    seed=spec.get("seed",0)
    if type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("invalid seed")
    canvas=np.empty((h,w,3),dtype=float)
    canvas[:]=rgb(spec.get("background",[255,255,255]))
    for i,row in enumerate(rows):
        if not isinstance(row,dict):
            raise ValueError("invalid stroke")
        data=dict(row)
        medium=data.pop("medium",spec.get("medium","ink"))
        radius=data.pop("radius",spec.get("radius",5.))
        stroke=Stroke(**data)
        field=pigment_field(stroke,w,h,medium,radius,(seed+i)%2**32)
        # Optical-density compositing, not a calibrated spectral pigment model.
        alpha=(1-np.exp(-field))[...,None]
        color=np.asarray(rgb(list(stroke.pigment)),dtype=float)
        canvas=canvas*(1-alpha)+color*alpha
    return np.rint(canvas).astype(np.uint8)
