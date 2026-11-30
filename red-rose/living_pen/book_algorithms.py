"""Measured drawing algorithms for the book school (third batch, 2026-11-30).

Ideas reviewed from the owner's Living Pen V77 package (structure-tensor hatching,
two-bone IK, mass-weighted balance, continuous expression blending, line
simplification, Ornstein-Uhlenbeck seeking lines, the 180-degree rule,
complementary darks) are rebuilt here natively on the Living Pen nib renderer.
No V77 code is imported or copied; every function is small, deterministic and
tested in test_pen_book_school.py.
"""
import math
import random

import numpy as np

from .book_exercises import ACCENT, GUIDE, INK, SOFT, TAU, _Sheet, _face, _nib, _straight, value_map

# Segment mass fractions of total body mass (Dempster-style table, rounded; sums to 1).
SEGMENT_MASS = {"head": .081, "trunk": .497, "upper_arm": .028, "forearm": .016, "hand": .006,
                "thigh": .100, "shank": .0465, "foot": .0145}


# ---------------------------------------------------------------- reference -> hatching (VAL-10)
def _box_blur(a, r):
    if r <= 0:
        return a
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = p.cumsum(0); c = np.vstack([np.zeros((1, c.shape[1])), c]); a = (c[k:] - c[:-k]) / k
    c = a.cumsum(1); c = np.hstack([np.zeros((c.shape[0], 1)), c]); return (c[:, k:] - c[:, :-k]) / k


def tangent_field(gray, radius=3):
    """Structure tensor of a grey image: tangent angle along edges and coherence 0..1."""
    g = np.asarray(gray, dtype=float)
    if g.ndim != 2 or min(g.shape) < 8:
        raise ValueError("2-D image of at least 8x8 expected")
    p = np.pad(g, 1, mode="edge")
    gx = (p[1:-1, 2:] - p[1:-1, :-2]) * 2 + (p[:-2, 2:] - p[:-2, :-2]) + (p[2:, 2:] - p[2:, :-2])
    gy = (p[2:, 1:-1] - p[:-2, 1:-1]) * 2 + (p[2:, :-2] - p[:-2, :-2]) + (p[2:, 2:] - p[:-2, 2:])
    jxx, jyy, jxy = _box_blur(gx * gx, radius), _box_blur(gy * gy, radius), _box_blur(gx * gy, radius)
    grad_angle = .5 * np.arctan2(2 * jxy, jxx - jyy)          # dominant gradient direction
    tangent = grad_angle + math.pi / 2                          # strokes run along edges
    tr = jxx + jyy
    coherence = np.where(tr > 1e-9, np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / np.maximum(tr, 1e-9), 0.)
    return tangent, coherence


def reference_hatching(image, size=512, levels=5, max_strokes=256, seed=5):
    """Turn an approved local reference into native tapered hatching that follows its forms.

    Darker value bands get denser seeds and an extra cross-hatch layer; strokes follow
    the structure-tensor tangent with midpoint (RK2) steps and stop when the band gets lighter.
    """
    arr = np.asarray(image)
    gray = arr[:, :, :3] @ np.array([.299, .587, .114]) if arr.ndim == 3 else arr.astype(float)
    h, w = gray.shape
    _, rep = value_map(gray, levels)
    edges = np.quantile(gray, np.linspace(0, 1, levels + 1)[1:-1])
    bands = levels - np.digitize(gray, edges)                  # 1 lightest .. levels darkest
    tang, coh = tangent_field(_box_blur(gray, 2), 6)       # smooth isophotes: hatch follows the form
    rng = random.Random(seed)
    seeds = []
    for band in range(levels, 1, -1):                          # darkest first, band 1 stays paper
        step = max(4, int(min(h, w) / (4 + 4 * (band - 1))))
        for y in range(step // 2, h, step):
            for x in range(step // 2, w, step):
                jx, jy = x + rng.randint(-step // 3, step // 3), y + rng.randint(-step // 3, step // 3)
                if 0 <= jx < w and 0 <= jy < h and bands[jy, jx] >= band:
                    seeds.append((band, jx, jy))
    rng.shuffle(seeds)
    # Share the stroke budget across bands (darker bands get more), interleaved so no band starves.
    by_band = {b: [s for s in seeds if s[0] == b] for b in range(levels, 1, -1)}
    weight = {b: b - 1 for b in by_band}
    quota = {b: max(1, int(max_strokes * weight[b] / sum(weight.values()))) for b in by_band}
    order = []
    for b in by_band:
        order += by_band[b][:quota[b]]
    order.sort(key=lambda s: (-s[0], rng.random()))
    seeds = order
    sh = _Sheet(size); scale = 1. / max(w, h); taper = lambda t: .25 + .75 * math.sin(math.pi * min(1., t * 1.15))
    count, length = 0, .12 * max(w, h)

    def ang(x, y, cross):
        a = tang[min(h - 1, int(y)), min(w - 1, int(x))]
        if coh[min(h - 1, int(y)), min(w - 1, int(x))] < .05:
            a = math.radians(-35)                               # flat areas: one calm hatch direction
        return a + (math.pi / 2 if cross else 0.)

    for band, x0, y0 in seeds:
        for cross in ((False, True) if band >= levels else (False,)):
            if count >= max_strokes:
                break
            pts, x, y = [(x0, y0)], float(x0), float(y0)
            prev = ang(x, y, cross)
            for _ in range(24):
                a = ang(x, y, cross)
                if math.cos(a - prev) < 0:
                    a += math.pi
                mx, my = x + math.cos(a) * length / 48, y + math.sin(a) * length / 48
                a2 = ang(mx, my, cross)
                if math.cos(a2 - a) < 0:
                    a2 += math.pi
                if math.cos(a2 - prev) < math.cos(math.radians(25)):
                    break                                       # no hooks: stop on a sharp turn
                x, y = x + math.cos(a2) * length / 24, y + math.sin(a2) * length / 24
                if not (0 <= x < w and 0 <= y < h) or bands[int(y), int(x)] < band - (1 if cross else 0):
                    break
                pts.append((x, y)); prev = a2
            if len(pts) >= 4:
                sh.line([(px * scale + (1 - w * scale) / 2, py * scale + (1 - h * scale) / 2) for px, py in pts],
                        width=1.1 + .35 * band, rgb=INK, pressure=1, angle=45, duration=.04, profile=taper)
                count += 1
    if not sh.rows:
        raise ValueError("reference has no dark areas to hatch")
    _, spec = sh.spec()
    return spec, {"lesson": "VAL-10", "strokes": count, "levels": levels, "band_share": rep["share"],
                  "mean_coherence": round(float(coh.mean()), 4)}


# ---------------------------------------------------------------- two-bone IK (FIG-12, FIG-14)
def solve_2bone_ik(root, target, upper, lower, bend=1):
    """Law-of-cosines IK: elbow/knee position for a limb reaching target; clamps out-of-reach targets."""
    if upper <= 0 or lower <= 0 or bend not in (1, -1):
        raise ValueError("positive bone lengths and bend +1/-1 required")
    dx, dy = target[0] - root[0], target[1] - root[1]
    d = math.hypot(dx, dy)
    reach = min(max(d, abs(upper - lower) + 1e-9), upper + lower - 1e-9)
    base = math.atan2(dy, dx) if d > 1e-12 else 0.
    cos_a = (upper * upper + reach * reach - lower * lower) / (2 * upper * reach)
    a = math.acos(max(-1., min(1., cos_a)))
    joint = (root[0] + upper * math.cos(base + bend * a), root[1] + upper * math.sin(base + bend * a))
    end = (root[0] + reach * math.cos(base), root[1] + reach * math.sin(base))
    cos_k = (upper * upper + lower * lower - reach * reach) / (2 * upper * lower)
    return {"joint": joint, "end": end, "reached": abs(reach - d) < 1e-6,
            "inner_angle_deg": round(math.degrees(math.acos(max(-1., min(1., cos_k)))), 3)}


def ik_reach():
    """An arm reaching three targets; the elbow always bends the same anatomical way."""
    sh = _Sheet(); shoulder = (.3, .35); rows = []
    for k, (tgt, rgb) in enumerate((((.62, .3), INK), ((.5, .62), SOFT), ((.9, .45), ACCENT))):
        r = solve_2bone_ik(shoulder, tgt, .2, .18, bend=1)
        for a, b in ((shoulder, r["joint"]), (r["joint"], r["end"])):
            sh.line(_straight(a, b), width=2.6, rgb=rgb, angle=_nib(a, b))
        sh.ellipse(tgt[0], tgt[1], .015, .015, width=1.6, rgb=GUIDE)
        sh.dot(*r["joint"], r=.009, rgb=rgb)
        rows.append({"target": tgt, "reached": r["reached"], "elbow_deg": r["inner_angle_deg"]})
    sh.ellipse(*shoulder, .02, .02, width=2.4)
    _, spec = sh.spec()
    return spec, {"lesson": "FIG-12", "reaches": rows}


# ---------------------------------------------------------------- mass-weighted balance (FIG-02, FIG-07)
def center_of_mass(P):
    """Horizontal/vertical centre of mass of a front-view stick pose from book_exercises._stick_pose."""
    m = SEGMENT_MASS
    mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    parts = [(m["head"], P["head"]), (m["trunk"], mid(P["neck"], P["pelvis_c"]))]
    for s in ("l", "r"):
        parts += [(m["upper_arm"], mid(P["sh_" + s], P["elbow_" + s])), (m["forearm"] + m["hand"], mid(P["elbow_" + s], P["hand_" + s])),
                  (m["thigh"], mid(P["hip_" + s], P["knee_" + s])), (m["shank"], mid(P["knee_" + s], P["ankle_" + s])),
                  (m["foot"], mid(P["ankle_" + s], P["toe_" + s]))]
    total = sum(w for w, _ in parts)
    return (sum(w * p[0] for w, p in parts) / total, sum(w * p[1] for w, p in parts) / total)


def balance_check(P, support_half_width=.04):
    cx, cy = center_of_mass(P)
    off = cx - P["support"][0]
    return {"com": (round(cx, 4), round(cy, 4)), "offset": round(off, 4),
            "balanced": abs(off) <= support_half_width}


# ---------------------------------------------------------------- continuous expressions (MAN-05)
MOOD_VECTORS = {  # brow inner lift, brow outer lift, eye openness, mouth curve, mouth open
    "neutral": (0., 0., 1., 0., 0.), "joy": (.01, .01, .55, .9, .3), "anger": (-.035, .015, .8, -.4, 0.),
    "sadness": (.03, -.01, .8, -.7, 0.), "surprise": (.04, .03, 1.4, 0., .9), "worry": (.03, -.005, 1.1, -.3, .2)}


def blend_expression(weights):
    """Mix moods continuously (weights normalised); returns the five face controls."""
    if not weights or any(k not in MOOD_VECTORS or not isinstance(v, (int, float)) or v < 0 for k, v in weights.items()):
        raise ValueError(f"weights over {sorted(MOOD_VECTORS)} expected, non-negative")
    tot = sum(weights.values())
    if tot <= 0:
        raise ValueError("weights must not all be zero")
    return tuple(round(sum(MOOD_VECTORS[k][i] * v for k, v in weights.items()) / tot, 5) for i in range(5))


def expression_blend():
    """Neutral -> anger in four steps, then a bittersweet joy+sadness mix."""
    sh = _Sheet(); rows = []
    mixes = [{"neutral": 1}, {"neutral": 2, "anger": 1}, {"neutral": 1, "anger": 2}, {"anger": 1},
             {"joy": 1, "sadness": 1}, {"surprise": 1, "worry": 1}]
    for i, mix in enumerate(mixes):
        vec = blend_expression(mix)
        rows.append({"mix": mix, "controls": vec})
        _face(sh, .2 + .3 * (i % 3), .28 + .42 * (i // 3), .11, vec)
    _, spec = sh.spec()
    return spec, {"lesson": "MAN-05", "steps": rows}


# ---------------------------------------------------------------- simplification + seeking lines (MAN-01, MAN-02)
def rdp(points, epsilon):
    """Ramer-Douglas-Peucker polyline simplification."""
    if len(points) < 3:
        return [tuple(p) for p in points]
    a, b = np.array(points[0], float), np.array(points[-1], float)
    ab = b - a; L = float(np.hypot(*ab))
    pts = np.array(points, float)
    rel = pts - a
    d = np.abs(ab[0] * rel[:, 1] - ab[1] * rel[:, 0]) / L if L > 1e-12 else np.hypot(rel[:, 0], rel[:, 1])
    i = int(np.argmax(d))
    if d[i] <= epsilon or i in (0, len(points) - 1):
        return [tuple(points[0]), tuple(points[-1])]
    return rdp(points[:i + 1], epsilon)[:-1] + rdp(points[i:], epsilon)


def ou_seeking_line(points, sigma=.01, theta=.35, seed=1):
    """A searching stroke that wanders around the true contour and keeps returning (Ornstein-Uhlenbeck)."""
    rng = random.Random(seed); ox = oy = 0.; out = []
    for x, y in points:
        ox += -theta * ox + sigma * rng.gauss(0, 1); oy += -theta * oy + sigma * rng.gauss(0, 1)
        out.append((x + ox, y + oy))
    return out


def simplification_degrees():
    """MAN-02: one contour at four degrees of simplification, plus three seeking passes."""
    sh = _Sheet()
    base = [(.5 + .09 * math.cos(t) * (1 + .18 * math.cos(3 * t) + .06 * math.sin(7 * t)),
             .3 + .14 * math.sin(t) * (1 + .1 * math.sin(2 * t))) for t in (TAU * i / 160 for i in range(161))]
    rows = []
    for k, eps in enumerate((0., .004, .012, .03)):
        simp = rdp(base, eps) if eps else base
        dx = -.345 + .23 * k
        sh.line([(x + dx, y + .02) for x, y in simp], width=2.2, angle=45)
        rows.append({"epsilon": eps, "points": len(simp)})
    for s in range(3):
        sh.line([(x, y + .4) for x, y in ou_seeking_line(base, sigma=.003, theta=.15, seed=s + 1)], width=1.3, rgb=SOFT, pressure=.5)
    sh.line([(x, y + .4) for x, y in base], width=2.6, rgb=INK)
    _, spec = sh.spec()
    return spec, {"lesson": "MAN-02", "degrees": rows}


# ---------------------------------------------------------------- 180-degree rule (CMP-04)
def line_of_action(actor_a, actor_b, cameras):
    """Flag cameras that cross the line between two actors and reflect them back to the first side."""
    ax, ay = actor_a; bx_, by = actor_b
    ux, uy = bx_ - ax, by - ay; L = math.hypot(ux, uy)
    if L < 1e-9:
        raise ValueError("actors must be apart")
    nx, ny = -uy / L, ux / L
    side, bad, fixed = 0, [], []
    for i, (cx, cy) in enumerate(cameras):
        s = (cx - ax) * nx + (cy - ay) * ny
        sg = 1 if s > 1e-9 else -1 if s < -1e-9 else 0
        if sg and not side:
            side = sg
        if sg and sg != side:
            bad.append(i); fixed.append((round(cx - 2 * s * nx, 6), round(cy - 2 * s * ny, 6)))
        else:
            fixed.append((cx, cy))
    return {"valid": not bad, "crossing_shots": bad, "repaired": fixed}


def camera_180():
    sh = _Sheet(); A, B = (.35, .5), (.65, .5)
    cams = [(.5, .8), (.25, .75), (.7, .2), (.8, .7)]
    r = line_of_action(A, B, cams)
    sh.line(_straight((.08, .5), (.92, .5)), width=1.4, rgb=GUIDE, angle=90)
    for p in (A, B):
        sh.ellipse(*p, .04, .04, width=2.6)
    for i, (c, f) in enumerate(zip(cams, r["repaired"])):
        col = ACCENT if i in r["crossing_shots"] else INK
        sh.line(_straight(c, ((A[0] + B[0]) / 2, .5), 4), width=1, rgb=GUIDE)
        sh.ellipse(*c, .022, .016, width=2.2, rgb=col)
        if i in r["crossing_shots"]:
            sh.ellipse(*f, .022, .016, width=2.2, rgb=INK)
            sh.line(_straight(c, f, 8), width=1.2, rgb=ACCENT)
    _, spec = sh.spec()
    return spec, dict(lesson="CMP-04", **r)


# ---------------------------------------------------------------- readability + rich darks
def quadrant_mass(image, dark=68):
    """Share of dark pixels per quadrant and their balance (1 = even, 0 = all in one quadrant)."""
    a = np.asarray(image)
    g = a[:, :, :3] @ np.array([.299, .587, .114]) if a.ndim == 3 else a
    m = g < dark; h, w = m.shape
    q = [m[:h // 2, :w // 2].sum(), m[:h // 2, w // 2:].sum(), m[h // 2:, :w // 2].sum(), m[h // 2:, w // 2:].sum()]
    tot = float(sum(q))
    if not tot:
        return {"dark_share": 0., "quadrants": [0.] * 4, "balance": 0.}
    p = [v / tot for v in q]
    ent = -sum(x * math.log(x) for x in p if x > 0) / math.log(4)
    return {"dark_share": round(tot / m.size, 4), "quadrants": [round(x, 4) for x in p], "balance": round(ent, 4)}


def complementary_darks(rgb, steps=4):
    """VAL-07: shade a colour by mixing in its complement (subtractive-style), never by adding black."""
    if len(rgb) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in rgb) or not 2 <= steps <= 8:
        raise ValueError("RGB ints 0..255 and 2..8 steps")
    comp = [255 - v for v in rgb]
    out = []
    for k in range(1, steps + 1):
        t = .45 * k / steps                                     # lean toward the complement, never become it
        # geometric (multiplicative) mix approximates pigment absorption, then a slight darkening
        out.append([int(round(255 * ((c / 255) ** (1 - t) * (d / 255 + 1e-3) ** t) * (1 - .55 * k / steps))) for c, d in zip(rgb, comp)])
    return {"lesson": "VAL-07", "base": list(rgb), "complement": comp, "darks": out,
            "never_pure_black": all(sum(c) > 0 for c in out)}


ALGO_EXERCISES = {"ik-reach": ik_reach, "expression-blend": expression_blend,
                  "simplify-degrees": simplification_degrees, "camera-180": camera_180}

from .book_deep import DEEP_EXERCISES  # noqa: E402  (third pass over the books)
ALGO_EXERCISES.update(DEEP_EXERCISES)
from .book_media import MEDIA_EXERCISES  # noqa: E402  (V78 ideas, rebuilt natively)
ALGO_EXERCISES.update(MEDIA_EXERCISES)
from .form_painter import FORM_EXERCISES  # noqa: E402  (workshop 2026-11-30: forms not lines, Disney eye)
ALGO_EXERCISES.update(FORM_EXERCISES)
