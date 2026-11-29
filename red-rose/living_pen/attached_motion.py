"""Native Lagrangian pen attachment using a bilinear rectangular cage.
Original CPU implementation; no external animation runtime.
"""
import math
import numpy as np
from .strokes import Stroke
from .tools import Qalam


def warp(points, bounds, corners):
    """Map rest XY and nib edges through a non-folding bilinear patch.
    Corners ordered top-left, top-right, bottom-right, bottom-left.
    Positive corner Jacobians imply positive Jacobian throughout the patch.
    """
    p = np.asarray(points, dtype=float)
    b = np.asarray(bounds, dtype=float)
    c = np.asarray(corners, dtype=float)
    if (p.ndim != 2 or p.shape[1] != 2 or not len(p) or b.shape != (4,)
            or c.shape != (4, 2) or not all(np.isfinite(x).all() for x in (p,b,c))
            or b[2] <= b[0] or b[3] <= b[1]):
        raise ValueError("invalid cage or points")
    a = c[1]-c[0]; d = c[3]-c[0]; e = c[2]-c[1]-c[3]+c[0]
    for u,v in ((0,0),(1,0),(1,1),(0,1)):
        x,y = a+v*e,d+u*e
        if x[0]*y[1]-x[1]*y[0] <= 1e-8:
            raise ValueError("folded or degenerate cage")
    uv = (p-b[:2])/(b[2:]-b[:2])
    if np.any(uv < -1e-9) or np.any(uv > 1+1e-9):
        raise ValueError("point outside rest cage")
    u,v = np.clip(uv,0,1).T
    return c[0]+u[:,None]*a+v[:,None]*d+(u*v)[:,None]*e


def ease(t):
    t = float(t)
    if not math.isfinite(t) or not 0 <= t <= 1:
        raise ValueError("invalid normalized time")
    return t**3*(10+t*(-15+6*t))


def footprint(stroke, nib, time, bounds, corners, density=2):
    """Reveal the native stroke by its clock, then deform both nib edges."""
    if not isinstance(stroke, Stroke) or not isinstance(nib, Qalam):
        raise ValueError("requires native Stroke and Qalam")
    if not math.isfinite(time) or not math.isfinite(density) or not .1 <= density <= 8:
        raise ValueError("invalid time or density")
    if time <= stroke.start_time:
        return np.empty((0,2)), np.empty((0,2))
    stop = min(time, stroke.start_time+stroke.duration)
    length = float(stroke.at_time(stop).distance)
    n = max(2, math.ceil(length*density)+1)
    if n > 200_000:
        raise ValueError("sampling budget exceeded")
    xy, _, _, pressure, _ = stroke.at_distance(np.linspace(0,length,n))
    lo,hi = nib.endpoints(xy,pressure)
    return warp(lo,bounds,corners),warp(hi,bounds,corners)
