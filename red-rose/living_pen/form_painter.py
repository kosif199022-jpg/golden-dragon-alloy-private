"""Form painter: how the Living Pen reached the Disney-style lake girl (2026-11-30).

The owner rejected two flat cartoon passes ("same problem, I want Disney features"). What changed the result was
not more ink but a different way of painting, learned from the books and from measuring the owner's reference:

1. Forms, not lines (Illusion of Life p.452; Hammond p.10). Every shape is a supersampled mask; its blurred mask is a
   height field ("pillow"); the height gradient gives a normal; a three-stop ramp shadow -> base -> light follows the
   key light; a warm rim appears on edges that face a back light; the outline is soft and same-hue, never black.
2. The Disney eye (Illusion p.445-446; Hammond p.23-24, 29; Sketching Manga p.14, 38): a circle-based iris clipped by
   the eye white so the heavy upper lid covers its top; a dark ring on the iris and a big pupil; two catchlights;
   lid shadow across the eyeball; lash line thick at the outer corner with flicks; white visible around the iris for
   excitement.
3. Expression as moving masses (Illusion p.452; Hammond p.56; Sketching Manga p.42-43): the smile lifts the cheek mass
   into the lower lid; every line of a happy face turns upward; a blink inside a held pose (Illusion p.450).
4. Hair as wavy clumps drawn in the direction of growth, lighter at the outside, darker near the head (Hammond
   p.40-41), each clump painted as a form, then strands with the pen's spline.
5. Measure, don't guess (Hammond p.116 acetate grids): trace landmarks on a labelled grid at scale 1, then overlay the
   render's silhouette edges on the reference and fix what is off. Hart p.22: ear top at brow level.
6. Order by depth, not by type: back hair, body, braid, face, front hair, hat; static world layers painted once
   (behind / in front / overhead), only living parts painted per frame.

Everything here is native Red Rose code: numpy + Pillow + living_pen.strokes (the pen's centripetal spline).
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .strokes import Stroke

SS = 2
LKEY = np.array([-.52, -.62, .58]); LKEY = LKEY / np.linalg.norm(LKEY)

METHOD = [
    {"step": "measure", "do": "grid the reference at scale 1 with exact labels; read landmarks (eyes, nose, mouth, ear, hands, knees)",
     "source": "hammond p.116", "check": "silhouette overlay of the render on the reference; fix offsets over ~10 px"},
    {"step": "forms", "do": "paint each part as a form: pillow normal, shadow/base/light ramp, rim on back-lit edges, same-hue soft edge",
     "source": "disney p.452; hammond p.10", "check": "lit side brighter than the shadow side; no black outline"},
    {"step": "face", "do": "Disney eye, small shaded nose with no line, freckles, blush, open smile with upper teeth only",
     "source": "disney p.445-446, 452; hammond p.23-24, 29, 56; manga p.14, 38, 42-43; hart p.22", "check": "eye exercise passes"},
    {"step": "hair", "do": "wavy clumps along growth, painted as forms, pen strands on top, dark core behind for depth",
     "source": "hammond p.40-41", "check": "no flat sheet; highlights on the outside of each clump"},
    {"step": "layers", "do": "back hair, body, braid, face, front hair, hat; trunk behind the hat; world painted once in 3 layers",
     "source": "workshop", "check": "nothing in front that should be behind (tree trunk over the hat was a real bug)"},
    {"step": "life", "do": "anticipation, strike, follow-through on hair; blink inside the hold; splash with ballistic drops",
     "source": "disney p.450", "check": "strip of 12 frames reads as a story"},
]


# ------------------------------------------------------------------ colour and geometry helpers
def C(c):
    if isinstance(c, str):
        h = c.lstrip("#")
        return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.
    c = np.asarray(c, np.float32)
    return c / 255. if c.max() > 1.0001 else c


def mix(a, b, t):
    return C(a) * (1 - t) + C(b) * t


def _box(a, r, ax):
    n = a.shape[ax]
    pad = [(0, 0)] * a.ndim; pad[ax] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=ax, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax)
    lo = np.take(c, np.arange(0, n), axis=ax)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def blur(a, r):
    """Near-Gaussian blur of radius r: three separable box passes."""
    rb = max(1, int(round(r / 1.73)))
    for _ in range(3):
        a = _box(_box(a, rb, 0), rb, 1)
    return a


def _dd(pts):
    out = []
    for p in pts:
        p = (float(p[0]), float(p[1]))
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-3:
            out.append(p)
    while len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-3:
        out.pop()
    return out


def smooth(pts, closed=False, step=2.0):
    """Sample the pen's centripetal spline through control points."""
    P = _dd(pts)
    if closed:
        P = P + [P[0]]
    st = Stroke(P)
    m = max(8, int(st.length / step))
    return [tuple(p) for p in st.at_distance(np.linspace(0, st.length, m))[0]]


def ellipse(cx, cy, rx, ry, rot=0., n=48):
    c, s = math.cos(rot), math.sin(rot)
    out = []
    for i in range(n + 1):
        a = math.tau * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def limb(path, radii):
    """Outline polygon around a centreline with a radius per point (capsule-like ends)."""
    P = np.array(path, float); n = len(P)
    T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii)[:, None]
    left, right = P + N * r, P - N * r
    cap_e = [tuple(P[-1] + r[-1, 0] * (math.cos(a) * N[-1] + math.sin(a) * T[-1])) for a in np.linspace(0, math.pi, 9)]
    cap_s = [tuple(P[0] + r[0, 0] * (-math.cos(a) * N[0] - math.sin(a) * T[0])) for a in np.linspace(0, math.pi, 9)]
    return [tuple(p) for p in left] + cap_e + [tuple(p) for p in right[::-1]] + cap_s


# ------------------------------------------------------------------ the painter
class FormCanvas:
    """Float RGB canvas (optionally with alpha) drawn at k times the design size."""

    def __init__(self, W, H, k=2.0, rgb=None, alpha=False, bg=None):
        self.k = k
        self.w, self.h = int(round(W * k)), int(round(H * k))
        self.rgb = rgb.copy() if rgb is not None else np.zeros((self.h, self.w, 3), np.float32)
        if bg is not None:
            self.rgb[:] = C(bg)
        self.a = np.zeros((self.h, self.w), np.float32) if alpha else None

    def mask(self, poly, pad=4):
        P = [(x * self.k, y * self.k) for x, y in poly]
        xs = [p[0] for p in P]; ys = [p[1] for p in P]
        x0, y0 = int(math.floor(min(xs) - pad)), int(math.floor(min(ys) - pad))
        w, h = int(math.ceil(max(xs) + pad)) - x0, int(math.ceil(max(ys) + pad)) - y0
        if w <= 1 or h <= 1 or w > 12000 or h > 12000:
            return x0, y0, np.zeros((1, 1), np.float32)
        im = Image.new("L", (w * SS, h * SS))
        ImageDraw.Draw(im).polygon([((x - x0) * SS, (y - y0) * SS) for x, y in P], fill=255)
        return x0, y0, np.asarray(im.resize((w, h), Image.Resampling.BOX), np.float32) / 255.

    def _win(self, x0, y0, m):
        h, w = m.shape
        X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(self.w, x0 + w), min(self.h, y0 + h)
        if X1 <= X0 or Y1 <= Y0:
            return None
        return (slice(Y0, Y1), slice(X0, X1)), (slice(Y0 - y0, Y1 - y0), slice(X0 - x0, X1 - x0))

    def full(self, poly):
        """Whole-canvas mask of a polygon, used to clip children (iris inside the eye white)."""
        out = np.zeros((self.h, self.w), np.float32)
        x0, y0, m = self.mask(poly)
        win = self._win(x0, y0, m)
        if win:
            out[win[0]] = np.maximum(out[win[0]], m[win[1]])
        return out

    def _clip(self, clip, x0, y0, m):
        if clip is None:
            return m
        out = np.zeros_like(m)
        win = self._win(x0, y0, m)
        if win:
            out[win[1]] = clip[win[0]]
        return m * out

    def comp(self, x0, y0, m, col, alpha=1.0):
        win = self._win(x0, y0, m)
        if not win:
            return
        (cy, cx), (my, mx) = win
        a = (m[my, mx] * alpha)[..., None]
        col = np.asarray(col, np.float32)
        if col.ndim == 3:
            col = col[my, mx]
        self.rgb[cy, cx] = self.rgb[cy, cx] * (1 - a) + col * a
        if self.a is not None:
            self.a[cy, cx] = self.a[cy, cx] * (1 - a[..., 0]) + a[..., 0]

    def paint(self, shape, base, sh=None, hi=None, relief=0., L=LKEY, gain=.95, rim=None, rim_k=.55,
              albedo=None, edge=None, edge_a=.35, edge_w=1.0, alpha=1.0, clip=None, ao=0.):
        """Paint one form. shape = polygon in design units, or (x0, y0, mask) in canvas pixels."""
        k = self.k
        x0, y0, m = self.mask(shape, int(relief * k * 2.2) + 6) if isinstance(shape, list) else shape
        m = self._clip(clip, x0, y0, m)
        if m.max() <= 0:
            return x0, y0, m
        base, sh, hi = C(base), C(sh if sh is not None else base), C(hi if hi is not None else base)
        h, w = m.shape
        if relief > 0:
            gy, gx = np.gradient(blur(m, relief * k))
            S = relief * k * 2.3
            nx, ny = -gx * S, -gy * S
            inv = 1 / np.sqrt(nx * nx + ny * ny + 1)
            nx, ny, nz = nx * inv, ny * inv, inv
            t = np.clip(.5 + (nx * L[0] + ny * L[1] + nz * L[2] - L[2]) * gain, 0, 1)
        else:
            nx = ny = np.zeros((h, w), np.float32); nz = np.ones((h, w), np.float32)
            t = np.full((h, w), .5, np.float32)
        lo = t < .5
        u = np.where(lo, t / .5, (t - .5) / .5)[..., None]
        col = np.where(lo[..., None], sh * (1 - u) + base * u, base * (1 - u) + hi * u)
        if ao > 0:
            col = col * (1 - ao * (1 - np.clip(blur(m, 3 * k) * 1.6 - .3, 0, 1)))[..., None]
        if albedo is not None:
            col = col * albedo(x0, y0, w, h) / np.maximum(base, 1e-3)
        if rim is not None and relief > 0:
            lxy = math.hypot(L[0], L[1])
            facing = np.clip((nx * L[0] + ny * L[1]) / ((np.sqrt(nx * nx + ny * ny) + 1e-6) * lxy), 0, 1)
            r = np.clip((1 - nz) * 1.8, 0, 1) ** 2 * facing ** 1.5 * rim_k
            col = col + (C(rim) - col) * r[..., None]
        if edge is not None:
            e = np.clip((1 - blur(m, edge_w * k)) * 2.4 - .25, 0, 1) * m
            col = col + (C(edge) - col) * (e * edge_a)[..., None]
        self.comp(x0, y0, m, col, alpha)
        return x0, y0, m

    def soft(self, shape, col, alpha=1.0, r=4., clip=None):
        x0, y0, m = self.mask(shape, int(r * self.k * 2.5) + 4) if isinstance(shape, list) else shape
        m = blur(m, r * self.k) if r > 0 else m
        self.comp(x0, y0, self._clip(clip, x0, y0, m), C(col), alpha)

    def flat(self, shape, col, alpha=1.0, clip=None):
        x0, y0, m = self.mask(shape) if isinstance(shape, list) else shape
        self.comp(x0, y0, self._clip(clip, x0, y0, m), C(col), alpha)

    def stroke(self, pts, radii, col, alpha=1.0, soft=0., clip=None, step=1.5):
        """A pen stroke: the spline through pts swept with a radius profile (lashes, brows, strands)."""
        pts = _dd(pts)
        if len(pts) < 2:
            return
        poly = limb(smooth(pts, step=step) if len(pts) > 2 else pts, radii)
        (self.soft(poly, col, alpha, soft, clip) if soft > 0 else self.flat(poly, col, alpha, clip))

    def dot(self, x, y, r, col, alpha=1.0, soft=0., clip=None):
        e = ellipse(x, y, r, r, n=max(10, int(r * 3)))
        (self.soft(e, col, alpha, soft, clip) if soft > 0 else self.flat(e, col, alpha, clip))

    def blob(self, ellipses, pad=8):
        """Union mask of ellipses (cx, cy, rx, ry): clouds, bushes, crowns of trees."""
        parts = [self.mask(ellipse(cx, cy, rx, ry, n=max(24, int(rx))), pad) for cx, cy, rx, ry in ellipses]
        x0 = min(p[0] for p in parts); y0 = min(p[1] for p in parts)
        x1 = max(p[0] + p[2].shape[1] for p in parts); y1 = max(p[1] + p[2].shape[0] for p in parts)
        m = np.zeros((y1 - y0, x1 - x0), np.float32)
        for px, py, pm in parts:
            sl = m[py - y0:py - y0 + pm.shape[0], px - x0:px - x0 + pm.shape[1]]
            np.maximum(sl, pm, out=sl)
        return x0, y0, m

    def over_layer(self, layer, dx=0, dy=0):
        rgb, a = layer.rgb, layer.a
        if dx or dy:
            rgb = np.roll(rgb, (dy, dx), (0, 1)); a = np.roll(a, (dy, dx), (0, 1))
        self.rgb = self.rgb * (1 - a[..., None]) + rgb

    def array(self, size=None):
        a = (np.clip(self.rgb, 0, 1) * 255 + .5).astype(np.uint8)
        if size:
            return np.asarray(Image.fromarray(a).resize(size, Image.Resampling.LANCZOS))
        return a


# ------------------------------------------------------------------ the Disney eye
def _resample(pts, n):
    P = np.array(pts, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    t = np.linspace(0, d[-1], n)
    return [(float(np.interp(v, d, P[:, 0])), float(np.interp(v, d, P[:, 1]))) for v in t]


def disney_eye(cv, top, bot, iris, r, gaze=(0, 0), blink=0., smile=0., side=-1, iris_col="#65733C",
               sclera="#FFF7DF", lash=(40, 24, 18), X=None, flicks=3, scale=None):
    """Build one eye. top: outer corner -> over the top -> inner corner; bot: inner -> under -> outer.

    side = -1 when the outer corner is on the left of the image, +1 on the right. Returns a report of the parts.
    """
    X = X or (lambda p: p)
    s = scale if scale is not None else r / 21.   # sizes below were tuned on r = 21
    T = lambda pts: [X(p) for p in pts]  # noqa: E731
    bot_s = [(x, y - 4 * s * smile * math.sin(math.pi * i / (len(bot) - 1))) for i, (x, y) in enumerate(bot)]
    n = 12
    tp = _resample(top, n); bt = _resample(bot_s[::-1], n)
    if math.hypot(bt[0][0] - tp[0][0], bt[0][1] - tp[0][1]) > math.hypot(bt[-1][0] - tp[0][0], bt[-1][1] - tp[0][1]):
        bt = bt[::-1]
    lid = [(a[0] + (b[0] - a[0]) * min(.97, blink), a[1] + (b[1] - a[1]) * min(.97, blink)) for a, b in zip(tp, bt)]
    white = T(smooth(top + bot_s[1:-1], closed=True, step=1.2))
    lidw = [w * s for w in (3.4, 3.2, 2.9, 2.6, 2.2, 1.9, 1.6, 1.4, 1.2, 1.0, .9, .7)]
    rep = {"open": blink < .9}
    if blink < .9:
        vis = cv.full(T(lid + bt[::-1])); whM = cv.full(white) * vis
        cv.paint(white, sclera, "#E7D2C0", "#FFFDF4", relief=7 * s, clip=vis)
        ix, iy = iris[0] + gaze[0], iris[1] + gaze[1]
        cv.flat(T(ellipse(ix, iy, r * .92, r, n=40)), mix(iris_col, "#000000", .62), clip=whM)                       # dark limbal ring
        cv.paint(T(ellipse(ix, iy, r * .80, r * .87, n=40)), iris_col, mix(iris_col, "#000000", .38),
                 mix(iris_col, "#FFFFFF", .25), relief=5 * s, L=np.array([.3, .55, .78]), clip=whM)
        cv.soft(T(ellipse(ix + 1, iy + r * .42, r * .52, r * .34)), mix(iris_col, "#FFFF99", .45), .55, 2.5 * s, clip=whM)
        for j in range(16):
            a = j * math.tau / 16 + .2
            cv.stroke(T([(ix + r * .46 * math.cos(a), iy + r * .5 * math.sin(a)), (ix + r * .78 * math.cos(a), iy + r * .84 * math.sin(a))]),
                      [.9 * s, .5 * s], mix(iris_col, "#000000", .4), .45, clip=whM)
        cv.paint(T(ellipse(ix + .5, iy + .5, r * .54, r * .57, n=32)), "#171611", "#171611", "#2C2A22", relief=3 * s, clip=whM)
        cv.soft(T([(p[0], p[1] - 2 * s) for p in tp] + [(p[0], p[1] + 9 * s) for p in tp[::-1]]), "#8C5A4C", .42, 3 * s, clip=whM)
        cv.dot(*X((ix - r * .34, iy - r * .38)), r * .25, "#FFFFFF", .97, soft=.6 * s, clip=whM)
        cv.dot(*X((ix + r * .36, iy + r * .30)), r * .11, "#FFFFFF", .9, soft=.4 * s, clip=whM)
        cv.stroke(lid and T(lid), lidw, lash, .95)
        rep.update(iris=(ix, iy), r=r)
    else:
        cv.stroke(T([(p[0], p[1] + 2 * s) for p in bt]), lidw, lash, .95)
    ox, oy = tp[0]
    for dx, dy, ln in [(v[0] * s, v[1] * s, v[2] * s) for v in ((0, 0, 15), (4, -6, 13), (9, -10, 10))][:flicks]:
        p0 = (ox + (-dx if side > 0 else dx), oy + dy * (1 - blink))
        cv.stroke(T([p0, (p0[0] + side * ln * .45, p0[1] - ln * .4 * (1 - blink * .5)), (p0[0] + side * ln * .9, p0[1] - ln * .55 * (1 - blink * .5))]),
                  [1.9 * s, 1.2 * s, .2 * s], lash, .9)
    cv.stroke(T(bot_s[1:-1]), [w * s for w in (.4, .9, 1.1, 1.1, .9, .4)][:max(2, len(bot_s) - 2)], "#9A5A48", .45, soft=.6 * s)
    rep["lid"] = lid
    return rep


# ------------------------------------------------------------------ measuring against a reference
def ref_grid(image, box, step=20, scale=1.6):
    """Crop a reference and draw a labelled grid in design coordinates (labels are exact, not display pixels)."""
    im = image.convert("RGB").crop(box)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(im)
    for x in range(box[0] - box[0] % step + step, box[2], step):
        X = (x - box[0]) * scale
        d.line([(X, 0), (X, im.height)], fill=(255, 0, 0) if x % 100 == 0 else (0, 255, 255), width=1)
        d.text((X + 2, 2), str(x), fill=(255, 255, 255))
    for y in range(box[1] - box[1] % step + step, box[3], step):
        Y = (y - box[1]) * scale
        d.line([(0, Y), (im.width, Y)], fill=(255, 0, 0) if y % 100 == 0 else (0, 255, 255), width=1)
        d.text((2, Y + 2), str(y), fill=(255, 255, 255))
    return im


def silhouette_overlay(render, bg_rgb, reference, tol=20):
    """Red silhouette edges of a render (drawn on a flat bg colour) over a darkened reference of the same size."""
    a = np.asarray(render.convert("RGB"), np.float32)
    m = np.abs(a - np.asarray(bg_rgb, np.float32)).sum(-1) > tol
    edge = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.FIND_EDGES)) > 0
    r = np.asarray(reference.convert("RGB").resize(render.size), np.float32) * .55
    r[edge] = (255, 40, 40)
    return Image.fromarray(r.astype(np.uint8)), {"coverage": float(m.mean())}


# ------------------------------------------------------------------ measured exercises
def form_sphere():
    """VAL-16: one sphere painted as a form (back key light), compared with the same mask painted flat."""
    cv = FormCanvas(160, 160, 1.0, bg="#6F8FA8")
    x0, y0, m = cv.paint(ellipse(80, 82, 52, 52, n=72), "#E8A273", "#B96844", "#FFD0A3", relief=26, rim="#FFD68C", rim_k=.7,
                         edge="#9A5236", edge_a=.35)
    img = cv.rgb
    lum = img @ np.array([.299, .587, .114], np.float32)
    yy, xx = np.mgrid[0:160, 0:160]
    inside = ((xx - 80) ** 2 + (yy - 82) ** 2) < 46 ** 2
    lit = inside & (xx < 70) & (yy < 72)
    dark = inside & (xx > 92) & (yy > 94)
    ring = (((xx - 80) ** 2 + (yy - 82) ** 2) > 47 ** 2) & (((xx - 80) ** 2 + (yy - 82) ** 2) < 51 ** 2)
    rim_lit = ring & (xx < 60) & (yy < 60)
    rep = {"lesson": "VAL-16", "lit": float(lum[lit].mean()), "shadow": float(lum[dark].mean()),
           "rim": float(lum[rim_lit].mean()), "darkest_inside": float(lum[inside].min())}
    rep["forms_not_lines"] = rep["lit"] > rep["shadow"] + .12 and rep["darkest_inside"] > .2
    return {"raster": cv.array()}, rep


def disney_eye_exercise():
    """CAR-10: one Disney eye; checks the lid covers the iris top, white shows around it, and catchlights exist."""
    cv = FormCanvas(120, 90, 2.0, bg="#F2B48E")
    top = [(14, 50), (22, 34), (40, 24), (62, 22), (82, 26), (96, 38), (100, 52)]
    bot = [(100, 52), (95, 64), (80, 72), (60, 75), (38, 71), (24, 62), (14, 50)]
    rep = disney_eye(cv, top, bot, iris=(60, 39), r=21, gaze=(4, 3), side=-1)
    img = cv.rgb; k = cv.k
    ix, iy = rep["iris"]; r = rep["r"]
    lum = img @ np.array([.299, .587, .114], np.float32)
    col = int(ix * k)
    column = lum[:, col]
    top_iris = iy - r                                   # where the iris top would be if uncovered
    lid_y = np.interp(ix, [p[0] for p in rep["lid"]], [p[1] for p in rep["lid"]])
    inside = [(x, y) for x in range(int((ix - r * .5) * k), int((ix + r * .5) * k)) for y in range(int((iy - r * .5) * k), int((iy + r * .2) * k))]
    bright = max(lum[y, x] for x, y in inside)
    white_left = lum[int(iy * k), int((ix - r - 6) * k)]
    out = {"lesson": "CAR-10", "lid_covers_iris_top": bool(lid_y > top_iris + 1), "catchlight": float(bright),
           "white_beside_iris": float(white_left), "pupil": float(column[int(iy * k)])}
    out["ok"] = out["lid_covers_iris_top"] and bright > .95 and white_left > .8 and out["pupil"] < .2
    return {"raster": cv.array()}, out


FORM_EXERCISES = {"form-sphere": form_sphere, "disney-eye": disney_eye_exercise}
