"""Cartoon devices learned from the third batch of books, as small measured helpers.

Each function turns one lesson of book_school into geometry or a number the examiner can check:
CAR-12 surprise, CAR-13 hearts, CAR-14 action lines, CAR-15 rain splashes, CAR-17 grip, CMP-10 focus.
Pure functions; NumPy only for the two image helpers. Nothing here is copied from a book: the books
describe the conventions in words, and the geometry below is original.
"""
import math


def _check(ok, msg):
    if not ok:
        raise ValueError(msg)


def surprise(amount):
    """CAR-12: how a face changes with surprise 0..1. Eyes open, pupils shrink and converge, brows rise,
    the mouth becomes a small circle that stays smaller than an eye."""
    _check(isinstance(amount, (int, float)) and math.isfinite(amount) and 0 <= amount <= 1, "amount must be 0..1")
    a = float(amount)
    return {"eye_open": 1 + .32 * a, "pupil_scale": 1 - .2 * a, "pupil_converge": .14 * a,
            "brow_raise": .5 * a, "mouth_radius": .42 * a, "teeth": False}


def action_lines(center, r_in, r_out, count=10, start=0., sweep=math.tau, seed=0):
    """CAR-14: short radial dashes round a head or object. They start outside r_in, so no line touches
    the form, and their lengths vary so they do not read as a halo."""
    cx, cy = center
    _check(all(math.isfinite(v) for v in (cx, cy, r_in, r_out, start, sweep)), "non-finite input")
    _check(0 < r_in < r_out and 3 <= count <= 64 and 0 < sweep <= math.tau, "invalid action lines")
    out = []
    for i in range(count):
        h = math.sin((i + 1) * 12.9898 + seed * 78.233) * 43758.5453
        h -= math.floor(h)
        a = start + sweep * (i + .5) / count + (h - .5) * .5 * sweep / count
        r0 = r_in * (1.04 + .1 * h)
        r1 = r0 + (r_out - r_in) * (.45 + .55 * ((h * 7.3) % 1))
        out.append(((cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))))
    return out


def heart(cx, cy, size, points=40):
    """CAR-13: a closed heart outline, point down, `size` wide."""
    _check(all(math.isfinite(v) for v in (cx, cy, size)) and size > 0 and 12 <= points <= 256, "invalid heart")
    out = []
    for i in range(points):
        t = math.tau * i / points
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        out.append((cx + x * size / 32., cy - y * size / 32.))
    return out


def splash(x, y, size, q):
    """CAR-15: a raindrop bouncing off the ground at phase q in 0..1: two short arcs opening outward and a
    droplet above them. Returns polylines; the opacity to use is the last value."""
    _check(all(math.isfinite(v) for v in (x, y, size, q)) and size > 0 and 0 <= q <= 1, "invalid splash")
    w, h = size * (.4 + .6 * q), size * .55 * math.sin(math.pi * q)
    arcs = []
    for s in (-1, 1):
        arcs.append([(x + s * w * .25, y), (x + s * w * .7, y - h * .7), (x + s * w, y - h * .35)])
    drop = [(x, y - h * 1.2), (x, y - h * 1.2 - size * .12)]
    return arcs + [drop], 1 - q


def grip(center, axis, width, fingers=4, spacing=None):
    """CAR-17: fingers wrapped across a held stem. Returns (cx, cy, rx, ry, angle) ellipses lying across
    the object's axis, in front of it, stepping along the axis and tapering toward the little finger."""
    cx, cy = center
    ax, ay = axis
    n = math.hypot(ax, ay)
    _check(all(math.isfinite(v) for v in (cx, cy, ax, ay, width)) and n > 0 and width > 0 and 2 <= fingers <= 5, "invalid grip")
    ux, uy = ax / n, ay / n
    step = spacing if spacing else width * .42
    ang = math.atan2(uy, ux) + math.pi / 2
    out = []
    for i in range(fingers):
        k = i - (fingers - 1) / 2
        taper = 1 - .09 * i
        out.append((cx + ux * step * k, cy + uy * step * k, width * .62 * taper, step * .52 * taper, ang))
    return out


def focus_wash(rgb, center, radii, strength=.35, grey=.5):
    """CMP-10: a grey wash everywhere but the focal ellipse: outside it colours move toward their own grey
    and darken, so contrast and colour stay highest on the subject. rgb is float HxWx3 in 0..1."""
    import numpy as np
    a = np.asarray(rgb, np.float32)
    _check(a.ndim == 3 and a.shape[2] == 3 and 0 <= strength <= 1 and min(radii) > 0, "invalid focus wash")
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - center[0]) / radii[0]) ** 2 + ((yy - center[1]) / radii[1]) ** 2)
    m = np.clip((d - 1.) / .9, 0, 1)
    m = (m * m * (3 - 2 * m) * strength)[..., None]
    lum = (a @ np.array([.3, .59, .11], np.float32))[..., None]
    return a * (1 - m) + (lum * (1 - grey * .5)) * m


def focus_score(rgb, box):
    """CMP-10 check: RMS contrast inside the focal box divided by RMS contrast outside it. Above 1 means
    the eye has more to hold on to at the subject than elsewhere."""
    import numpy as np
    a = np.asarray(rgb, np.float32)
    g = a @ np.array([.3, .59, .11], np.float32) if a.ndim == 3 else a
    x0, y0, x1, y1 = (int(v) for v in box)
    _check(0 <= x0 < x1 <= g.shape[1] and 0 <= y0 < y1 <= g.shape[0], "box outside image")
    inside = np.zeros(g.shape, bool); inside[y0:y1, x0:x1] = True
    _check(inside.sum() < inside.size, "box covers the whole image")
    return float(g[inside].std() / max(float(g[~inside].std()), 1e-6))
