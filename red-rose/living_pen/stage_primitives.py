"""Early numerical primitives for later material and animation stages.
Not a fluid simulation or character rig.
"""
import numpy as np
import math


def diffuse_step(field, rate):
    """Conservative nearest-neighbour diffusion with no-flux boundaries.
    Explicit 2D step, stability/positivity bound 0 <= rate <= 1/4.
    """
    a=np.asarray(field,dtype=float)
    if a.ndim!=2 or not a.size or not np.isfinite(a).all() or np.any(a<0):
        raise ValueError("expected nonnegative finite 2D field")
    if type(rate) not in (int,float) or not math.isfinite(rate) or not 0<=rate<=.25:
        raise ValueError("rate exceeds stability bound")
    p=np.pad(a,1,mode="edge")
    return (1-4*rate)*a+rate*(p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:])


def transform_points(points, matrix, offset):
    """Apply a common affine map to stroke control points in pixel coordinates.
    A building block for layer motion, not nonrigid mesh binding.
    """
    p=np.asarray(points,dtype=float)
    m=np.asarray(matrix,dtype=float)
    t=np.asarray(offset,dtype=float)
    if p.ndim!=2 or p.shape[1]!=2 or not p.size or m.shape!=(2,2) or t.shape!=(2,) or not all(np.isfinite(x).all() for x in (p,m,t)):
        raise ValueError("invalid affine coordinates")
    return (p@m.T+t).tolist()


def word_start_frames(seconds,fps):
    """Nearest-frame onset quantization, nonnegative ties rounded upward."""
    if type(fps) is not int or not 1<=fps<=120:
        raise ValueError("invalid fps")
    if not isinstance(seconds,(list,tuple)) or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 or x>86400 for x in seconds):
        raise ValueError("invalid onsets")
    if any(a>b for a,b in zip(seconds,seconds[1:])):
        raise ValueError("onsets must be ordered")
    return [math.floor(x*fps+.5) for x in seconds]
