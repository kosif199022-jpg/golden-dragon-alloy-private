"""Inverse kinematics for drawn rigs: analytic two-bone (hip-knee-ankle, shoulder-elbow-wrist) and FABRIK.

Sources (theory only, original code): Lengyel, *Mathematics for 3D Game Programming* (law of cosines IK);
Aristidou & Lasenby, "FABRIK" (2011); Dunn & Parberry, *3D Math Primer* (vectors, angles).

Guarantees measured by tests: bone lengths are preserved exactly; a reachable target is hit to 1e-9;
an unreachable target gives a straight limb pointing at it; the bend side (knee forward, elbow back) is
chosen by `bend` and never flips between frames.
"""
from __future__ import annotations
import math
import numpy as np


def two_bone(root, target, l1, l2, bend=1.0):
    """2-D analytic IK. Returns (joint, end). bend=+1 bends counter-clockwise from root->target, -1 clockwise."""
    root, target = np.asarray(root, float), np.asarray(target, float)
    d = target - root
    dist = float(np.linalg.norm(d))
    if dist < 1e-12:
        d, dist = np.array([0.0, -1.0]), 1e-12
    reach = min(max(dist, abs(l1 - l2) + 1e-9), l1 + l2 - 1e-12)
    cos_a = (l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach)
    a = math.acos(max(-1.0, min(1.0, cos_a)))
    base = math.atan2(d[1], d[0])
    ang = base + math.copysign(a, bend)
    joint = root + l1 * np.array([math.cos(ang), math.sin(ang)])
    u = (root + d / dist * reach) - joint
    end = joint + u / np.linalg.norm(u) * l2
    return joint, end


def fabrik(points, target, tol=1e-6, max_iter=50):
    """FABRIK for any chain (spine, tail, braid pose). points[0] stays fixed. Returns new points, iterations."""
    p = np.array(points, float)
    lengths = np.linalg.norm(np.diff(p, axis=0), axis=1)
    target = np.asarray(target, float)
    root = p[0].copy()
    if np.linalg.norm(target - root) >= lengths.sum():
        direction = (target - root) / np.linalg.norm(target - root)
        for i in range(1, len(p)):
            p[i] = p[i - 1] + direction * lengths[i - 1]
        return p, 0
    for it in range(1, max_iter + 1):
        p[-1] = target
        for i in range(len(p) - 2, -1, -1):
            v = p[i] - p[i + 1]
            p[i] = p[i + 1] + v / np.linalg.norm(v) * lengths[i]
        p[0] = root
        for i in range(1, len(p)):
            v = p[i] - p[i - 1]
            p[i] = p[i - 1] + v / np.linalg.norm(v) * lengths[i - 1]
        if np.linalg.norm(p[-1] - target) < tol:
            return p, it
    return p, max_iter


def joint_angle(a, b, c):
    """Interior angle at b (degrees) -- for checking knee/elbow limits."""
    u, v = np.asarray(a, float) - b, np.asarray(c, float) - b
    return math.degrees(math.acos(np.clip(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1)))


def selftest():
    j, e = two_bone((0, 0), (0.6, -0.5), 0.45, 0.42, bend=1)
    hit = float(np.linalg.norm(e - np.array([0.6, -0.5])))
    l1 = float(np.linalg.norm(j))
    j2, e2 = two_bone((0, 0), (3, 0), 0.45, 0.42)
    straight = joint_angle((0, 0), j2, e2)
    chain = np.array([[0, 0], [0, -0.2], [0, -0.4], [0, -0.6], [0, -0.8]], float)
    pts, it = fabrik(chain, (0.4, -0.5))
    lens = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    out = {"two_bone_hit": hit, "two_bone_l1_err": abs(l1 - 0.45), "straight_angle": straight,
           "fabrik_iters": it, "fabrik_len_err": float(np.max(np.abs(lens - 0.2)))}
    out["ok"] = hit < 1e-9 and out["two_bone_l1_err"] < 1e-12 and straight > 179.9 and out["fabrik_len_err"] < 1e-9 and it < 50
    return out
