"""Original reference-guided, multiscale soft-brush painting on a blank canvas."""
import math
import numpy as np
from PIL import Image, ImageFilter

PASSES = ((18, 13, 0), (9, 7, 14), (4, 3, 12), (2, 2, 10), (1, 1, 9))
BACKGROUND = (238, 233, 225)
MAX_MARKS = 300000


def blank(width, height):
    if any(type(v) is not int or not 1 <= v <= 768 for v in (width, height)):
        raise ValueError('canvas must be 1..768 pixels per axis')
    a = np.empty((height, width, 3), dtype=np.float32)
    a[:] = BACKGROUND
    return a


def apply_mark(canvas, mark):
    """A soft swept round nib; color and opacity fixed for each mark."""
    x, y, dx, dy, radius, opacity, r, g, b = mark
    if not all(math.isfinite(v) for v in mark) or not .5 <= radius <= 32 or not 0 < opacity <= 1:
        raise ValueError('invalid brush mark')
    if any(not 0 <= c <= 255 for c in (r,g,b)) or max(abs(dx),abs(dy)) > 64:
        raise ValueError('invalid brush color or extent')
    h,w = canvas.shape[:2]
    if not 0 <= x < w or not 0 <= y < h:
        raise ValueError('brush origin outside canvas')
    x0=max(0,math.floor(x-abs(dx)-radius-1)); x1=min(w,math.ceil(x+abs(dx)+radius+2))
    y0=max(0,math.floor(y-abs(dy)-radius-1)); y1=min(h,math.ceil(y+abs(dy)+radius+2))
    xx,yy=np.meshgrid(np.arange(x0,x1)-x,np.arange(y0,y1)-y)
    q=np.clip((xx*dx+yy*dy)/max(dx*dx+dy*dy,1e-12),-1,1)
    dist=np.hypot(xx-q*dx,yy-q*dy)
    alpha=np.clip((radius+.5-dist)/max(.9,radius*.65),0,1)**1.2*opacity
    dst=canvas[y0:y1,x0:x1]
    dst+=(np.array([r,g,b],dtype=np.float32)-dst)*alpha[...,None]


def replay(width,height,marks):
    a=blank(width,height)
    if len(marks)>MAX_MARKS: raise ValueError('mark budget exceeded')
    for mark in marks: apply_mark(a,mark)
    return np.rint(a).clip(0,255).astype(np.uint8)


def paint_reference(image, max_side=640, seed=17):
    """Return RGB painting, replayable brush marks, and measured per-layer error.

    The reference supplies local colors and gradients only; no pixel layer is
    copied to the output canvas. Marks are not semantic objects or vector rigs.
    """
    if not isinstance(image,Image.Image) or type(max_side) is not int or not 32<=max_side<=768:
        raise ValueError('invalid reference or canvas size')
    if image.width*image.height>24_000_000: raise ValueError('reference too large')
    ref=image.convert('RGB'); ref.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
    w,h=ref.size; target=np.asarray(ref,dtype=np.float32); canvas=blank(w,h)
    rng=np.random.default_rng(seed); marks=[]; metrics=[]
    def error(): return float(np.mean(np.abs(canvas-target)))
    metrics.append(dict(radius=0,marks=0,mae=error()))
    for radius,step,threshold in PASSES:
        filtered=np.asarray(ref.filter(ImageFilter.GaussianBlur(radius*.32)),dtype=np.float32)
        lum=filtered@np.array([.2126,.7152,.0722],dtype=np.float32)
        gy=np.gradient(lum,axis=0) if h>1 else np.zeros_like(lum)
        gx=np.gradient(lum,axis=1) if w>1 else np.zeros_like(lum)
        # Candidate order is seeded and deterministic. Finest layer is error-gated.
        coords=[(x,y) for y in range(0,h,step) for x in range(0,w,step)]
        rng.shuffle(coords)
        for x,y in coords:
            delta=float(np.mean(np.abs(canvas[y,x]-filtered[y,x])))
            if delta<threshold: continue
            strength=math.hypot(float(gx[y,x]),float(gy[y,x]))
            theta=math.atan2(float(gy[y,x]),float(gx[y,x]))+math.pi/2 if strength>.8 else 0.3
            half=radius*(.9 if strength<4 else .5 if strength<12 else .23)
            if radius==1: half=.12
            col=tuple(int(round(v)) for v in filtered[y,x])
            # Detail uses the unblurred color but still applies a soft nib.
            if radius==1: col=tuple(int(v) for v in target[y,x])
            mark=(x,y,round(math.cos(theta)*half,5),round(math.sin(theta)*half,5),
                  radius if radius>1 else .55,1.0 if radius<=2 else .92,*col)
            if len(marks)>=MAX_MARKS: raise ValueError('mark budget exceeded')
            apply_mark(canvas,mark); marks.append(mark)
        metrics.append(dict(radius=radius,marks=len(marks),mae=error()))
    return np.rint(canvas).clip(0,255).astype(np.uint8),marks,metrics
