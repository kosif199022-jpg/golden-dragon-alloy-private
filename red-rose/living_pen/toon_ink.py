"""Hand-inked cartoon cel tools, rebuilt natively from the ideas in the owner's TOON guide (2026-12-01).

The guide describes a look in words (dip-pen line that swells and tapers, warm sepia ink, ticks instead of
hatching, an old-cartoon finish, snappy captions). The functions below are original implementations:
- ink_polygon: Catmull-Rom centreline -> filled variable-width polygon with pressure swell and pointed ends;
- pressure_field: a smooth, fixed multiplier map for swelling outlines that were drawn as even rings;
- tick_row: short dash rows for knit, fur and pores (never long hatching);
- old_cartoon_finish: soften, unsharp rim, slow fill mottle, chroma blur and off-register, bloom, warm tone,
  lifted blacks, vignette, luma-only grain;
- caption_alpha: a caption chunk arrives dim for three frames, then goes full.
NumPy only. No code, prompt text or assets from the guide are copied.
"""
import math

import numpy as np

INK = "#170b08"          # warm sepia-black, never pure digital black
FINE_INK = "#4d140a"     # the finest strokes go dark red and slightly see-through
CAPTION = "#ffe21a"


def _finite(*vals):
    return all(isinstance(v, (int, float)) and math.isfinite(v) for v in vals)


def catmull_rom(points, samples=8):
    """Centripetal-free uniform Catmull-Rom through every point; ends are duplicated."""
    pts = [tuple(map(float, p)) for p in points]
    if len(pts) < 2 or not all(_finite(*p) for p in pts) or not 1 <= samples <= 64:
        raise ValueError("need two or more finite points")
    if len(pts) == 2:
        return [tuple(pts[0][k] + (pts[1][k] - pts[0][k]) * i / samples for k in (0, 1)) for i in range(samples + 1)]
    P = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                   + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(pts[-1])
    return out


def _hash(i, seed):
    h = math.sin(i * 12.9898 + seed * 78.233) * 43758.5453
    return h - math.floor(h)


def ink_polygon(points, width, seed=0, taper=.22, swell=.35, wobble=.04, samples=8):
    """A dip-pen stroke as one closed polygon: width swells with a smooth pressure curve, both ends taper to
    points, and the edge wobbles slightly. The same seed draws the same stroke on every frame."""
    if not _finite(width, taper, swell, wobble) or width <= 0 or not 0 <= taper <= .5 or not 0 <= swell < 1 or not 0 <= wobble < .5:
        raise ValueError("invalid ink parameters")
    c = catmull_rom(points, samples)
    n = len(c)
    seg = [math.dist(c[i], c[i + 1]) for i in range(n - 1)]
    total = sum(seg)
    if total <= 0:
        raise ValueError("stroke has no length")
    acc = [0.]
    for s in seg:
        acc.append(acc[-1] + s)
    k0, k1, k2 = _hash(1, seed) * math.tau, _hash(2, seed) * math.tau, 1.3 + 1.4 * _hash(3, seed)
    left, right = [], []
    for i, (x, y) in enumerate(c):
        u = acc[i] / total
        a, b = c[max(i - 1, 0)], c[min(i + 1, n - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        dl = math.hypot(dx, dy) or 1.
        nx, ny = -dy / dl, dx / dl
        end = 1.
        if taper > 0:
            end = min(1., u / taper, (1 - u) / taper)
            end = math.sin(.5 * math.pi * max(0., end)) ** .8
        press = 1 + swell * math.sin(math.pi * u * k2 + k0) * math.sin(math.pi * u + .3)
        w = .5 * width * press * end
        wl = w * (1 + wobble * math.sin(17 * u + k1))
        wr = w * (1 + wobble * math.sin(23 * u + k0))
        left.append((x + nx * wl, y + ny * wl))
        right.append((x - nx * wr, y - ny * wr))
    return left + right[::-1]


def pressure_field(h, w, seed=0, cell=48, lo=.55, hi=1.5):
    """Smooth fixed multiplier map in [lo, hi], used to make an even outline ring swell and thin like ink."""
    if not (1 <= h <= 20000 and 1 <= w <= 20000 and 4 <= cell <= 1024 and lo < hi):
        raise ValueError("invalid field")
    rng = np.random.default_rng(seed)
    gh, gw = h // cell + 3, w // cell + 3
    g = rng.random((gh, gw)).astype(np.float32)
    ys = np.linspace(0, gh - 2.001, h, dtype=np.float32)
    xs = np.linspace(0, gw - 2.001, w, dtype=np.float32)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = ys - y0, xs - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x0 + 1] * fx
    b = g[y0 + 1][:, x0] * (1 - fx) + g[y0 + 1][:, x0 + 1] * fx
    v = a * (1 - fy[:, None]) + b * fy[:, None]
    return lo + (hi - lo) * v


def tick_row(a, b, spacing, length, angle=.35, jitter=.25, seed=0):
    """Short dashes along the segment a->b, each tilted by `angle` from the row's normal: knit, fur, pores."""
    if not _finite(*a, *b, spacing, length, angle, jitter) or spacing <= 0 or length <= 0:
        raise ValueError("invalid tick row")
    d = math.dist(a, b)
    if d == 0:
        return []
    ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
    nx, ny = -uy, ux
    ca, sa = math.cos(angle), math.sin(angle)
    tx, ty = nx * ca + ux * sa, ny * ca + uy * sa
    out = []
    for i in range(int(d // spacing) + 1):
        j = (_hash(i + 7, seed) - .5) * jitter * spacing
        cx, cy = a[0] + ux * (i * spacing + j), a[1] + uy * (i * spacing + j)
        L = length * (.75 + .5 * _hash(i + 99, seed))
        out.append(((cx - tx * L / 2, cy - ty * L / 2), (cx + tx * L / 2, cy + ty * L / 2)))
    return out


def _box(a, r, ax):
    if r < 1:
        return a
    c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax, dtype=np.float32)
    n = a.shape[ax]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
    lo = np.take(c, np.arange(0, n), axis=ax)
    return (hi - lo) / (2 * r + 1)


def _blur(a, r):
    rb = max(1, int(round(r / 1.73)))
    for _ in range(3):
        a = _box(_box(a, rb, 0), rb, 1)
    return a


def shift_chroma_edge(channel, shift):
    """Translate horizontally with edge replication, never wrap opposite edges."""
    a = np.asarray(channel)
    if a.ndim != 2 or not a.shape[1] or type(shift) is not int:
        raise ValueError("nonempty channel and integer shift required")
    return a[:, np.clip(np.arange(a.shape[1]) - shift, 0, a.shape[1] - 1)]


def old_cartoon_finish(rgb, frame=0, seed=0, strength=1.):
    """Old-cel pass on a float HxWx3 image in 0..1. Deterministic for a (frame, seed) pair."""
    a = np.asarray(rgb, np.float32)
    if (a.ndim != 3 or a.shape[2] != 3 or not 1 <= a.shape[0] * a.shape[1] <= 8_300_000
            or not np.isfinite(a).all() or np.any((a < 0) | (a > 1))
            or not 0 <= strength <= 1):
        raise ValueError("float HxWx3 image expected")
    h, w = a.shape[:2]
    k = max(1., w / 1080.)
    soft = np.stack([_blur(a[..., i], 1.0 * k) for i in range(3)], -1)
    wide = np.stack([_blur(soft[..., i], 5. * k) for i in range(3)], -1)
    out = soft + .6 * (soft - wide)                                   # unsharp: each stroke gets a faint pale rim
    m = pressure_field(h, w, seed + 1000 + frame // 12, cell=int(90 * k), lo=-1., hi=1.)
    m2 = pressure_field(h, w, seed + 1001 + frame // 12, cell=int(90 * k), lo=-1., hi=1.)
    u = (frame % 12) / 12.
    out = out * (1 + .018 * ((1 - u) * m + u * m2))[..., None]       # slow, slight mottle
    lum = out @ np.array([.299, .587, .114], np.float32)
    chroma = out - lum[..., None]
    chroma = np.stack([_blur(chroma[..., i], 2.2 * k) for i in range(3)], -1)
    sh = int(round(2 * k))
    chroma[..., 0] = shift_chroma_edge(chroma[..., 0], sh)                  # 2 px off-register
    chroma[..., 2] = shift_chroma_edge(chroma[..., 2], -sh)
    out = lum[..., None] + chroma
    br = np.clip(lum - .72, 0, 1)
    out = out + .25 * _blur(br, 9 * k)[..., None] * np.array([1., .9, .75], np.float32)
    out = out * np.array([1.03, 1., .93], np.float32)                 # warm tone
    out = .055 * np.array([1., .7, .5], np.float32) + out * (1 - .055)  # blacks lifted to deep brown
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vig = 1 - .22 * (((xx / w - .5) * 1.25) ** 2 + ((yy / h - .47) * 1.05) ** 2)
    out = out * vig[..., None]
    g = np.random.default_rng(seed * 7919 + frame).standard_normal((h, w)).astype(np.float32)
    out = out + (.022 * g)[..., None]                                 # grain in brightness only
    out = np.clip(out, 0, 1)
    return a * (1 - strength) + out * strength


def caption_alpha(frame, start_frame, end_frame, dim_frames=3, dim=.45):
    """A caption chunk arrives dim for `dim_frames`, then goes full, and leaves at once."""
    if not (isinstance(frame, int) and isinstance(start_frame, int) and isinstance(end_frame, int)) or end_frame <= start_frame:
        raise ValueError("integer frames with end after start expected")
    if frame < start_frame or frame >= end_frame:
        return 0.
    return dim if frame - start_frame < dim_frames else 1.
