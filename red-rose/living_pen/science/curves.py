"""Curves for pen strokes: Bezier (de Casteljau), arc-length reparameterisation, curvature,
centripetal Catmull-Rom, B-splines and exact NURBS conics.

Sources (theory only, original code): Piegl & Tiller, *The NURBS Book* ch.2-4 (Cox-de Boor recursion,
rational conics); Farin, *Curves and Surfaces for CAGD*; Schneider & Eberly, *Geometric Tools for Computer
Graphics*; Yuksel et al. (2011) centripetal Catmull-Rom (no cusps/self-intersections inside a segment).

Pen use: arc-length sampling gives a brush that moves at constant speed (even ink), curvature drives line
weight (thin on fast bends), NURBS draw perfect circles/arches (Paris lamps, umbrella, wheels).
Measured guarantees: de Casteljau == Bernstein form; split halves reproduce the curve; B-spline basis is a
partition of unity; the 9-point NURBS circle has radius error < 1e-12; arc-length samples are equally spaced.
"""
from __future__ import annotations
import math
import numpy as np


def de_casteljau(ctrl, t):
    p = np.array(ctrl, float)
    while len(p) > 1:
        p = (1 - t) * p[:-1] + t * p[1:]
    return p[0]


def bezier(ctrl, ts):
    """Bernstein-form evaluation for many t at once."""
    ctrl = np.asarray(ctrl, float)
    n = len(ctrl) - 1
    ts = np.asarray(ts, float)[:, None]
    out = 0
    for i in range(n + 1):
        out = out + math.comb(n, i) * ts ** i * (1 - ts) ** (n - i) * ctrl[i]
    return out


def split(ctrl, t):
    """Split a Bezier at t into two control polygons (de Casteljau triangle)."""
    p = np.array(ctrl, float)
    left, right = [p[0]], [p[-1]]
    while len(p) > 1:
        p = (1 - t) * p[:-1] + t * p[1:]
        left.append(p[0])
        right.append(p[-1])
    return np.array(left), np.array(right[::-1])


def curvature(ctrl, ts):
    """Signed curvature of a planar Bezier at ts: k = (x'y'' - y'x'') / |r'|^3."""
    ctrl = np.asarray(ctrl, float)
    d1 = len(ctrl) - 1
    c1 = d1 * np.diff(ctrl, axis=0)
    c2 = (d1 - 1) * np.diff(c1, axis=0)
    r1, r2 = bezier(c1, ts), bezier(c2, ts) if len(c2) else np.zeros((len(ts), 2))
    return (r1[:, 0] * r2[:, 1] - r1[:, 1] * r2[:, 0]) / np.maximum(np.linalg.norm(r1, axis=1) ** 3, 1e-12)


def arc_length_samples(curve_fn, n, dense=4096):
    """Return n points equally spaced in arc length along curve_fn(ts) (constant-speed brush)."""
    ts = np.linspace(0, 1, dense)
    pts = curve_fn(ts)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    targets = np.linspace(0, s[-1], n)
    tt = np.interp(targets, s, ts)
    return curve_fn(tt), float(s[-1])


def catmull_rom(points, samples_per_seg=16, alpha=0.5):
    """Centripetal (alpha=0.5) Catmull-Rom through all points (endpoints duplicated)."""
    p = np.asarray(points, float)
    p = np.vstack([p[0], p, p[-1]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        def tj(ti, a, b):
            return ti + max(np.linalg.norm(b - a), 1e-9) ** alpha
        t0 = 0.0
        t1 = tj(t0, p0, p1)
        t2 = tj(t1, p1, p2)
        t3 = tj(t2, p2, p3)
        for t in np.linspace(t1, t2, samples_per_seg, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(p[-2])
    return np.array(out)


def bspline_basis(i, k, u, knots):
    """Cox-de Boor recursion: N_{i,k}(u), degree k."""
    if k == 0:
        last = knots[i + 1] == knots[-1] and u == knots[-1]
        return 1.0 if (knots[i] <= u < knots[i + 1]) or (last and knots[i] < knots[i + 1]) else 0.0
    a = 0.0 if knots[i + k] == knots[i] else (u - knots[i]) / (knots[i + k] - knots[i]) * bspline_basis(i, k - 1, u, knots)
    b = 0.0 if knots[i + k + 1] == knots[i + 1] else (knots[i + k + 1] - u) / (knots[i + k + 1] - knots[i + 1]) * bspline_basis(i + 1, k - 1, u, knots)
    return a + b


def nurbs(ctrl, weights, knots, degree, us):
    ctrl, w = np.asarray(ctrl, float), np.asarray(weights, float)
    out = []
    for u in us:
        N = np.array([bspline_basis(i, degree, u, knots) for i in range(len(ctrl))])
        nw = N * w
        out.append(nw @ ctrl / nw.sum())
    return np.array(out)


def nurbs_circle(center=(0.0, 0.0), radius=1.0):
    """Exact circle: 9 control points, degree 2, weights 1, sqrt(2)/2 alternating (The NURBS Book ex. 7.1)."""
    cx, cy = center
    r = radius
    ctrl = [(cx + r, cy), (cx + r, cy + r), (cx, cy + r), (cx - r, cy + r), (cx - r, cy),
            (cx - r, cy - r), (cx, cy - r), (cx + r, cy - r), (cx + r, cy)]
    s = math.sqrt(0.5)
    weights = [1, s, 1, s, 1, s, 1, s, 1]
    knots = [0, 0, 0, .25, .25, .5, .5, .75, .75, 1, 1, 1]
    return ctrl, weights, knots, 2


def selftest():
    ctrl = [(0, 0), (0.3, 1.0), (0.8, -0.4), (1.0, 0.5)]
    ts = np.linspace(0, 1, 50)
    dc = np.array([de_casteljau(ctrl, t) for t in ts])
    bern_err = float(np.max(np.abs(dc - bezier(ctrl, ts))))
    L, R = split(ctrl, 0.37)
    split_err = float(np.max(np.abs(np.vstack([bezier(L, ts), bezier(R, ts)]) -
                                    bezier(ctrl, np.concatenate([ts * 0.37, 0.37 + ts * 0.63])))))
    c, w, k, d = nurbs_circle((2, 1), 3)
    pts = nurbs(c, w, k, d, np.linspace(0, 1, 200))
    circ_err = float(np.max(np.abs(np.linalg.norm(pts - np.array([2, 1]), axis=1) - 3)))
    knots = [0, 0, 0, 0, 0.3, 0.6, 1, 1, 1, 1]
    pou = max(abs(sum(bspline_basis(i, 3, u, knots) for i in range(6)) - 1) for u in np.linspace(0, 1, 37))
    samples, length = arc_length_samples(lambda t: bezier(ctrl, t), 40)
    gaps = np.linalg.norm(np.diff(samples, axis=0), axis=1)
    kc = curvature([(1, 0), (1, 0.5523), (0.5523, 1), (0, 1)], np.array([0.5]))  # ~unit quarter circle
    out = {"bernstein_err": bern_err, "split_err": split_err, "nurbs_circle_err": circ_err,
           "partition_of_unity_err": float(pou), "arc_gap_spread": float(gaps.std() / gaps.mean()),
           "quarter_circle_curvature": float(kc[0])}
    out["ok"] = bool(bern_err < 1e-12 and split_err < 1e-12 and circ_err < 1e-12 and pou < 1e-12
                 and out["arc_gap_spread"] < 0.01 and abs(kc[0] - 1) < 0.01)
    return out
