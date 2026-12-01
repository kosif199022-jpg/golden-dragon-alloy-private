"""Chinese ink (shuimo / الحبر الصيني) engine for Living Pen.

Turns an authorised local reference image into three native layers and animates
them as a painting that is drawn in front of the viewer:

1. brush lines  - contours traced from the reference and redrawn as tapered
                  swept-nib strokes with ``story_painter.apply_mark`` (thick in the
                  middle, lifting at both ends, like a loaded brush);
2. ink wash     - luminance quantised into three wash tones whose edges bleed
                  through a fibre-noise field (wet ink spreading in rice paper);
3. one accent   - a single crimson seal colour on the red parts of the reference
                  (dress, roses, scarf), so the palette stays paper/ink/accent
                  (about 60/30/10).

Animation per scene: strokes appear in drawing order, the wash spreads, the
accent blooms, a slow camera push runs throughout, and the next scene arrives
through an ink-bleed wipe. Original implementation (NumPy + OpenCV + the existing
brush); it does not call any image generator. Reference and output stay local.
"""
import math

import numpy as np

from .story_painter import apply_mark

PAPER = np.array([241, 234, 216], np.float32)
INK = np.array([22, 20, 24], np.float32)
ACCENT = np.array([168, 26, 44], np.float32)
WASH_TONES = (0.24, 0.48, 0.78)          # ink opacity of light / mid / dark wash


def _cv2():
    try:
        import cv2
    except ImportError as exc:  # fail closed, no silent substitute
        raise ImportError("opencv-python is required for ink_wash (pen bootstrap)") from exc
    return cv2


def _fibre(h, w, seed):
    """Rice-paper fibre field in 0..1: low-frequency blotches plus streaky fibres."""
    cv2 = _cv2()
    rng = np.random.default_rng(seed)
    low = cv2.resize(rng.random((h // 48 + 2, w // 48 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    fib = rng.random((h, w)).astype(np.float32)
    fib = cv2.GaussianBlur(fib, (0, 0), sigmaX=6, sigmaY=.8)
    f = .65 * low + .35 * fib
    return (f - f.min()) / max(1e-6, float(f.max() - f.min()))


class InkScene:
    """Precomputed layers of one reference, at output resolution."""

    def __init__(self, rgb, width=1080, height=1920, seed=7, max_strokes=900, detail=1.0, style="mono"):
        cv2 = _cv2()
        if style not in ("mono", "color"):
            raise ValueError("style must be mono or color")
        self.style = style
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError("RGB image required")
        if not (64 <= width <= 2160 and 64 <= height <= 3840):
            raise ValueError("output size out of bounds")
        self.w, self.h, self.seed = width, height, seed
        # cover-fit the reference with 12% margin for the camera move
        sh, sw = rgb.shape[:2]
        k = max(width / sw, height / sh) * 1.12
        big = cv2.resize(rgb, (round(sw * k), round(sh * k)), interpolation=cv2.INTER_LANCZOS4)
        self.H, self.W = big.shape[:2]
        f32 = big.astype(np.float32) / 255
        gray = cv2.cvtColor(big, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        self.fibre = _fibre(self.H, self.W, seed)
        # --- wash: three tones, soft wet edges ------------------------------
        smooth = cv2.bilateralFilter((gray * 255).astype(np.uint8), 9, 40, 9).astype(np.float32) / 255
        dens = np.clip((1 - smooth - .08) / .8, 0, 1) ** 1.15
        wash = np.zeros_like(dens)
        # thresholds by area, not absolute grey: ~55% stays bare paper, then light/mid/dark
        # night scenes keep more ink (mood), bright scenes more paper; paper share 45..58%
        paper_share = float(np.clip(.40 + .28 * float(gray.mean()), .45, .58))
        thresholds = [float(np.quantile(dens, q)) for q in (paper_share, paper_share + .24, paper_share + .37)]
        self.wash_thresholds = thresholds
        for i, (thr, op) in enumerate(zip(thresholds, WASH_TONES)):
            edge = np.clip((dens - thr + (self.fibre - .5) * .10) / .07, 0, 1)
            wash = np.maximum(wash, edge * op)
        self.wash = cv2.GaussianBlur(wash, (0, 0), 2.2)
        # wet-front order: dark wash arrives first, light last, modulated by fibres
        self.wash_order = np.clip(1 - dens * .75 + (self.fibre - .5) * .35, 0, 1)
        # --- accent: red/crimson regions of the reference -------------------
        hsv = cv2.cvtColor(big, cv2.COLOR_RGB2HSV).astype(np.float32)
        hue, sat, val = hsv[..., 0], hsv[..., 1] / 255, hsv[..., 2] / 255
        # true crimson only (OpenCV hue 0..180): skin and brown hair sit at 5..20 and are excluded
        red = ((hue <= 4) | (hue >= 165)) & (sat > .55) & (val > .2) & (val < .92)
        red = cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(red, 8)
        keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 0.0004 * red.size   # drop speckles
        red = keep[lab]
        acc = cv2.GaussianBlur(red.astype(np.float32), (0, 0), 3.0)
        self.accent = np.clip(acc * 1.25, 0, 1) * (.55 + .45 * self.fibre)
        # --- lines: contours -> tapered brush strokes ------------------------
        g8 = cv2.GaussianBlur((smooth * 255).astype(np.uint8), (0, 0), 1.6 / detail)
        lo, hi = (38, 96) if style == "mono" else (60, 140)     # colour: only confident contours
        edges = cv2.Canny(g8, lo, hi)
        if style == "mono":
            edges = cv2.dilate(edges, np.ones((2, 2), np.uint8))   # colour mode: single clean contour, no doubles
        contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        strokes = []
        for c in contours:
            length = cv2.arcLength(c, False)
            if length < (40 if style == "mono" else 70) * detail:
                continue
            pts = cv2.approxPolyDP(c, 1.6, False)[:, 0, :].astype(np.float32)
            if len(pts) < 3:
                continue
            darkness = 1 - float(np.mean(smooth[pts[:, 1].astype(int).clip(0, self.H - 1), pts[:, 0].astype(int).clip(0, self.W - 1)]))
            strokes.append((length, darkness, pts))
        strokes.sort(key=lambda s: -s[0] * (.6 + s[1]))
        self.strokes = strokes[:max_strokes]
        # drawing order: big forms first, then top-to-bottom within detail
        self.strokes.sort(key=lambda s: (s[0] < 160, float(s[2][:, 1].mean()) * .002 - s[0] * 1e-4))
        if style == "color":
            # coloured ink: edge-preserving pigment layer that keeps the reference readable,
            # pigment granulation from the paper fibres and darker wet edges of each wash
            pig = cv2.bilateralFilter(big, 9, 28, 7)
            pig = cv2.bilateralFilter(pig, 7, 20, 5).astype(np.float32)
            soft = cv2.GaussianBlur(pig, (0, 0), 4)
            wet_edge = np.clip(soft - pig, 0, 40) * .35                 # pigment pools at edges
            gran = (self.fibre[..., None] - .5) * 10
            hsv2 = cv2.cvtColor(np.clip(pig, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
            hsv2[..., 1] = np.clip(hsv2[..., 1] * 1.08, 0, 255)          # ink pigments slightly richer
            pig = cv2.cvtColor(hsv2.astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
            self.pigment = np.clip(pig - wet_edge - gran, 0, 255)
            self.color_order = np.clip(gray * .7 + (self.fibre - .5) * .3, 0, 1)  # darks first, lights last
        self.lines = np.zeros((self.H, self.W, 3), np.float32)   # accumulated ink alpha (channel 0 used)
        self._marks_done = []                                      # per stroke: marks drawn so far
        self._plan = [self._marks(i) for i in range(len(self.strokes))]
        self.total_marks = sum(len(m) for m in self._plan)
        self._drawn = 0

    def _marks(self, i):
        length, dark, pts = self.strokes[i]
        seg = np.diff(pts, axis=0)
        seglen = np.hypot(seg[:, 0], seg[:, 1])
        cum = np.concatenate([[0], np.cumsum(seglen)])
        total = cum[-1]
        rng = np.random.default_rng(self.seed * 7919 + i)
        base = (1.3 + 2.6 * min(1, length / 700)) * (.75 + .5 * dark) * (self.W / 1200)
        if self.style == "color":
            base *= .36                       # fine pen line: colour carries the form, faces stay clean
        n = max(2, int(total / max(1.0, base * .55)))
        out = []
        for s in np.linspace(0, total, n):
            j = min(len(seglen) - 1, int(np.searchsorted(cum, s, side="right") - 1))
            t = (s - cum[j]) / max(seglen[j], 1e-6)
            x, y = pts[j] + seg[j] * t
            u = s / total
            press = math.sin(math.pi * min(1, max(0, u))) ** .55          # brush lands and lifts
            r = max(.6, base * (.35 + .75 * press) * (1 + .12 * rng.standard_normal()))
            d = seg[j] / max(seglen[j], 1e-6) * r * .6
            op = min(1, .55 + .4 * dark) * (.75 + .25 * press) * (1 if self.style == "mono" else .62)
            if 0 <= x < self.W and 0 <= y < self.H:
                out.append((float(x), float(y), float(d[0]), float(d[1]), float(min(16, r)), float(op), 255., 255., 255.))
        return out

    def coverage(self, img=None):
        """Measured share of paper / ink / accent in the finished painting."""
        if self.style == "color":
            lines = np.clip(self.lines[..., 0] / 255, 0, 1)
            return dict(line_ink=round(float(np.mean(lines > .25)), 3), colour=round(1 - float(np.mean(lines > .25)), 3))
        lines = np.clip(self.lines[..., 0] / 255, 0, 1)
        ink = np.maximum(self.wash, lines)
        acc = self.accent * .82
        return dict(paper=round(float(np.mean((ink < .12) & (acc < .2))), 3),
                    ink=round(float(np.mean((ink >= .12) & (acc < .2))), 3),
                    accent=round(float(np.mean(acc >= .2)), 3))

    def draw_until(self, fraction):
        """Advance the brush to ``fraction`` of all marks (monotonic, incremental)."""
        target = int(round(np.clip(fraction, 0, 1) * self.total_marks))
        if target < self._drawn:
            raise ValueError("drawing cannot go backwards")
        k = 0
        flat_index = 0
        for marks in self._plan:
            if flat_index + len(marks) <= self._drawn:
                flat_index += len(marks)
                continue
            for m in marks:
                if flat_index >= target:
                    break
                if flat_index >= self._drawn:
                    apply_mark(self.lines, m)
                    k += 1
                flat_index += 1
            if flat_index >= target:
                break
        self._drawn = target
        return k

    def compose(self, wash_t, accent_t, line_scale=1.0):
        """Full-resolution painting (H, W, 3 float) at wash/accent progress 0..1."""
        if self.style == "color":
            lines = np.clip(self.lines[..., 0] / 255 * line_scale, 0, 1)[..., None]
            spread = np.clip((wash_t * 1.3 - self.color_order) / .18, 0, 1) if wash_t < 1 else 1.0
            sat = .55 + .45 * accent_t                                   # colour deepens as it dries
            paper = PAPER * (.97 + .045 * self.fibre[..., None])
            grey = self.pigment.mean(axis=2, keepdims=True)
            pig = grey + (self.pigment - grey) * sat
            a = (np.asarray(spread)[..., None] if np.ndim(spread) else spread) * .97
            img = paper * (1 - a) + pig * a
            return img * (1 - lines) + INK * lines
        lines = np.clip(self.lines[..., 0] / 255 * line_scale, 0, 1)
        spread = np.clip((wash_t * 1.25 - self.wash_order) / .12, 0, 1) if wash_t < 1 else 1.0
        wash = self.wash * spread
        acc_spread = np.clip((accent_t * 1.3 - (1 - self.fibre) * .6) / .25, 0, 1) if accent_t < 1 else 1.0
        acc = self.accent * acc_spread * .82
        paper = PAPER * (.965 + .05 * self.fibre[..., None])
        img = paper * (1 - wash[..., None]) + INK * wash[..., None]
        img = img * (1 - acc[..., None]) + ACCENT * acc[..., None]
        ink_alpha = np.maximum(lines, 0)[..., None]
        img = img * (1 - ink_alpha) + INK * ink_alpha
        return img

    def frame(self, img, zoom, pan=(0.0, 0.0)):
        """Camera: crop w x h out of the oversized painting with zoom about the centre."""
        cv2 = _cv2()
        cx = self.W / 2 + pan[0] * (self.W - self.w) / 2
        cy = self.H / 2 + pan[1] * (self.H - self.h) / 2
        s = zoom
        m = np.float32([[s, 0, self.w / 2 - s * cx], [0, s, self.h / 2 - s * cy]])
        out = cv2.warpAffine(img, m, (self.w, self.h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return out


def ease(q):
    q = min(1.0, max(0.0, q))
    return q * q * q * (q * (q * 6 - 15) + 10)


def ink_wipe_mask(h, w, t, seed=3, origin=(.5, .55)):
    """0..1 mask of an ink blot spreading from ``origin``; t in 0..1."""
    cv2 = _cv2()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.hypot((xx / w - origin[0]) * w / h, yy / h - origin[1])
    rng = np.random.default_rng(seed)
    noise = cv2.resize(rng.random((h // 64 + 2, w // 64 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    radius = ease(t) * 1.05
    return np.clip((radius - d - (noise - .5) * .18) / .05, 0, 1)
