"""Character construction from the owner's drawing books, as measurable rules (2026-12-01).

Everything here is a rule a drawing can be checked against, with the page it came from:
- CANONS: body height in head lengths per character type (anatomy 40, 96; hirata 15, 122; hart 47; manga 119-127);
- landmarks(): where chin, chest, navel, crotch, knees fall for a canon, and shoulder/hip widths by build (anatomy 96-98);
- head_lines(): the face grid — eyes at half the head (closed mouth), five eye-widths across, one eye apart,
  ear top on the brow line; cartoon adults raise the eye-nose unit, cute ones lower it (hart 20-22, hammond 14, 24);
- line_of_action(): one C or S curve through the pose, and how strongly it bends (bible 56-57, manga 46-48);
- balance(): is the centre of gravity over the support (manga 60-62, disney 65-66, anatomy 151-152);
- twins(): mirrored limbs are a stiff drawing (disney 65-67);
- shape_language(): round / square / pointed reading of a silhouette (bible 45, 56; hart 27-40);
- proportion_report(): compare a measured figure with a canon and say what to fix.
Pure Python; numbers in any unit (the head length sets the scale).
"""
import math

# heads tall, with the books' sources
CANONS = {
    "chibi":    {"heads": 3.0, "src": "hirata 15, 122; manga 118-120"},
    "cute":     {"heads": 4.0, "src": "hart 47 (head up to half the body); bible 66-67"},
    "cartoon":  {"heads": 5.0, "src": "hart 27-37; bible 52-57"},
    "stylized": {"heads": 6.0, "src": "manga 119-127; hirata 14-17"},
    "worn":     {"heads": 7.5, "src": "anatomy 40"},
    "real":     {"heads": 8.0, "src": "anatomy 40, 96; lifedrawing 14-16"},
    "elegant":  {"heads": 8.5, "src": "anatomy 40"},
    "heroic":   {"heads": 9.0, "src": "anatomy 40"},
}

# fractions of total height from the crown (realistic canon, anatomy 96: four quarters + HL = 1/8)
_REAL_Y = {"chin": 1 / 8, "chest": 2 / 8, "navel": 3 / 8, "crotch": 4 / 8, "mid_thigh": 5 / 8, "knee": 6 / 8, "shin": 7 / 8, "sole": 1.}
# widths in head lengths for a real 8-head figure (anatomy 98: male shoulders ~2 HL, hips ~1.5; female shoulders ~1.5, hips ~2)
_WIDTHS = {"male": {"shoulders": 2.0, "hips": 1.5}, "female": {"shoulders": 1.5, "hips": 2.0}}


def _check(*v):
    if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v):
        raise ValueError("finite numbers expected")


def canon(name):
    if name not in CANONS:
        raise ValueError(f"unknown canon {name!r}; use one of {sorted(CANONS)}")
    return CANONS[name]


def landmarks(height, heads, build="male"):
    """Vertical landmarks (distance from the crown) and widths for a figure `heads` heads tall.

    The head keeps one head length; the body below the chin is the realistic body squeezed into the remaining
    heads-1 lengths, so a 3-head chibi keeps a crotch at the right fraction of its body. Widths are in head
    lengths of a real figure, scaled by sqrt(8/heads) toward the chunkier cartoon read (hart 27-37)."""
    _check(height, heads)
    if height <= 0 or not 2 <= heads <= 10 or build not in _WIDTHS:
        raise ValueError("height > 0, 2 <= heads <= 10, build male|female")
    hl = height / heads
    out = {"head_length": hl, "crown": 0.}
    for k, f in _REAL_Y.items():
        body = (f - 1 / 8) / (7 / 8)                         # position within the realistic body below the chin
        out[k] = hl + body * (height - hl)
    out["chin"] = hl
    sc = math.sqrt(8 / heads)
    out["shoulder_width"] = _WIDTHS[build]["shoulders"] * hl * min(sc, 1.6)
    out["hip_width"] = _WIDTHS[build]["hips"] * hl * min(sc, 1.6)
    out["hand_length"] = .8 * hl                           # anatomy 96: hand = face length = 1/10 height
    out["face_length"] = .8 * hl
    return out


def head_lines(top, chin, width, style="real"):
    """Horizontal guide lines of the head, front view (hart 21-22, hammond 14, 24, manga 21-27).

    style: real (eyes halfway), adult_cartoon (eye-nose unit raised), cute (eyes low, big forehead)."""
    _check(top, chin, width)
    if chin <= top or width <= 0:
        raise ValueError("chin must be below top and width positive")
    h = chin - top
    eye = {"real": .5, "adult_cartoon": .42, "cute": .58}.get(style)
    if eye is None:
        raise ValueError("style real|adult_cartoon|cute")
    eye_y = top + eye * h
    nose_y = eye_y + (chin - eye_y) * .5
    mouth_y = nose_y + (chin - nose_y) * .38
    ew = width / (3.4 if style == "cute" else 5.)          # five eye-widths across; cute eyes get bigger
    return {"eye": eye_y, "brow": eye_y - .11 * h, "ear_top": eye_y - .11 * h, "ear_bottom": nose_y, "nose": nose_y,
            "mouth": mouth_y, "eye_width": ew, "eye_gap": ew if style != "cute" else ew * .8, "hairline": top + .12 * h}


def _fit_curve(pts):
    """Least-squares x = a + b*y + c*y^2 + d*y^3 along the figure's height (y down)."""
    n = len(pts)
    ys = [p[1] for p in pts]
    y0, ys_ = min(ys), max(ys) - min(ys) or 1.
    rows = [[1, (p[1] - y0) / ys_, ((p[1] - y0) / ys_) ** 2, ((p[1] - y0) / ys_) ** 3] for p in pts]
    deg = 4 if n >= 5 else 3 if n >= 4 else 2
    A = [r[:deg] for r in rows]
    AtA = [[sum(A[k][i] * A[k][j] for k in range(n)) for j in range(deg)] for i in range(deg)]
    Atb = [sum(A[k][i] * pts[k][0] for k in range(n)) for i in range(deg)]
    for i in range(deg):                                   # Gauss-Jordan
        piv = max(range(i, deg), key=lambda r: abs(AtA[r][i]))
        AtA[i], AtA[piv], Atb[i], Atb[piv] = AtA[piv], AtA[i], Atb[piv], Atb[i]
        d = AtA[i][i] or 1e-12
        for j in range(deg):
            if j != i:
                f = AtA[j][i] / d
                AtA[j] = [a - f * b for a, b in zip(AtA[j], AtA[i])]
                Atb[j] -= f * Atb[i]
    coef = [Atb[i] / (AtA[i][i] or 1e-12) for i in range(deg)] + [0.] * (4 - deg)
    return coef, y0, ys_


def line_of_action(points):
    """points: head-to-foot chain (head, neck, chest, pelvis, knee, foot...). Returns the curve type
    ('straight', 'C', 'S'), its bend (max sideways offset from the head-foot chord, in units of the figure's
    height) and the lean (angle of the chord from vertical, degrees). A lively pose bends .04 or more."""
    pts = [tuple(map(float, p)) for p in points]
    if len(pts) < 3:
        raise ValueError("three or more points from head to foot")
    _check(*[v for p in pts for v in p])
    (hx, hy), (fx, fy) = pts[0], pts[-1]
    H = math.hypot(fx - hx, fy - hy) or 1.
    nx, ny = -(fy - hy) / H, (fx - hx) / H
    offs = [((x - hx) * nx + (y - hy) * ny) / H for x, y in pts]
    inner = offs[1:-1]
    pos, neg = max(inner + [0.]), min(inner + [0.])
    bend = max(pos, -neg)
    kind = "straight" if bend < .02 else ("S" if pos > .015 and neg < -.015 else "C")
    lean = math.degrees(math.atan2(hx - fx, fy - hy))
    return {"kind": kind, "bend": round(bend, 4), "lean_deg": round(lean, 2), "offsets": [round(o, 4) for o in offs]}


def balance(cog, supports, margin=.0):
    """Is the centre of gravity over the base? supports: x positions of the feet (or any contact) on the ground.
    Returns inside, and the overhang beyond the base edge (positive = falling, negative = safe)."""
    _check(*cog, *supports, margin)
    if not supports:
        raise ValueError("at least one support")
    lo, hi = min(supports) - margin, max(supports) + margin
    x = cog[0]
    over = max(lo - x, x - hi)
    return {"inside": over <= 0, "overhang": round(over, 3), "base": (lo, hi)}


def cog_of(masses):
    """Weighted centre from (x, y, weight) — use head .08, torso .5, each arm .05, each leg .16 (anatomy 151)."""
    tw = sum(m[2] for m in masses)
    if tw <= 0:
        raise ValueError("positive weights")
    return (sum(m[0] * m[2] for m in masses) / tw, sum(m[1] * m[2] for m in masses) / tw)


def twins(left, right, tol=.04):
    """Disney 'twinning': two limb chains (same length lists of points) that mirror each other about the body's
    vertical axis. Returns True when every matched joint mirrors within tol of the limb length (a stiff pose)."""
    if len(left) != len(right) or len(left) < 2:
        raise ValueError("two chains of the same length")
    cx = (left[0][0] + right[0][0]) / 2
    L = sum(math.dist(left[i], left[i + 1]) for i in range(len(left) - 1)) or 1.
    return all(math.dist((2 * cx - a[0], a[1]), b) / L < tol for a, b in zip(left, right))


def shape_language(poly):
    """Read a closed silhouette as round (soft, friendly), square (solid, dependable) or pointed (sharp, lively).
    Uses circularity 4*pi*A/P^2 and the share of sharp corners."""
    pts = [tuple(map(float, p)) for p in poly]
    n = len(pts)
    if n < 3:
        raise ValueError("polygon of three or more points")
    A = .5 * abs(sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)))
    Pm = sum(math.dist(pts[i], pts[(i + 1) % n]) for i in range(n))
    circ = 4 * math.pi * A / (Pm * Pm or 1)
    sharp = right = 0
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        v1, v2 = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        d = math.hypot(*v1) * math.hypot(*v2) or 1
        ang = math.degrees(math.acos(max(-1, min(1, (v1[0] * v2[0] + v1[1] * v2[1]) / d))))
        sharp += ang < 75
        right += 75 <= ang <= 105
    if sharp / n > .2 and sharp >= 2:
        kind = "pointed"
    elif circ > .82:
        kind = "round"
    elif right >= 3 and circ > .6:
        kind = "square"
    else:
        kind = "round" if circ > .7 else "pointed"
    return {"kind": kind, "circularity": round(circ, 3), "sharp_corners": sharp, "right_corners": right}


def proportion_report(measured, canon_name, build="male", tol=.08):
    """measured: dict with crown, chin, sole (y values), optional shoulder_width, hip_width, crotch, knee.
    Returns the measured head count, the canon it reads as, and each landmark's error in head lengths."""
    for k in ("crown", "chin", "sole"):
        if k not in measured:
            raise ValueError(f"missing {k}")
    hl = measured["chin"] - measured["crown"]
    height = measured["sole"] - measured["crown"]
    if hl <= 0 or height <= hl:
        raise ValueError("crown < chin < sole expected")
    heads = height / hl
    reads = min(CANONS, key=lambda c: abs(CANONS[c]["heads"] - heads))
    want = landmarks(height, canon(canon_name)["heads"], build)
    errs, notes = {}, []
    for k in ("crotch", "knee", "navel", "shoulder_width", "hip_width"):
        if k in measured:
            ref = want[k] if k.endswith("width") else want[k]
            got = measured[k] - (0 if k.endswith("width") else measured["crown"])
            e = (got - ref) / hl
            errs[k] = round(e, 3)
            if abs(e) > tol * (3 if k.endswith("width") else 1) * 2:
                notes.append(f"{k}: {'+' if e > 0 else ''}{e:.2f} HL")
    return {"heads": round(heads, 2), "reads_as": reads, "errors_hl": errs, "fix": notes}
