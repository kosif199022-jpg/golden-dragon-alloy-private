"""fontclone: measure a line of lettering, find the font, fit its parameters in a correction loop, certify the error.

Parameters fitted per font: size, dx, dy (subpixel), horizontal stretch sx, shear, stroke offset delta (px, via SDF).
The loop stops when the certificate bounds pass or the loss stops improving. A fitted model draws NEW words
(level 'modelled'); its accuracy on new words is only claimed from held-out benchmarks (bench_fontclone).
"""
import json, os, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, features
from scipy import ndimage, optimize
from . import metrics as M


# ---------- target coverage ----------
def coverage_from_image(bgr, ink='auto'):
    """Coverage in [0,1] of the lettering. ink: 'white' / 'dark' text on any background, or 'auto' (flat backgrounds)."""
    if ink == 'auto':
        from .residual_clone import estimate_coverage
        rgba = np.dstack([bgr[..., ::-1], np.full(bgr.shape[:2], 255, np.uint8)])
        return estimate_coverage(rgba)[0]
    g = bgr.min(axis=2).astype(float) if ink == 'white' else 255 - bgr.max(axis=2).astype(float)
    k = max(9, (min(g.shape) // 6) | 1)
    top = g - cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))   # remove large bright areas (sky, light)
    lo, hi = np.percentile(g, 60), max(np.percentile(g, 99.5), np.percentile(g, 60) + 30)
    cov = np.clip((g - lo) / (hi - lo), 0, 1) * (top > 0.35 * (hi - lo))
    return clean(cov)

def clean(cov, min_frac=0.002):
    """Drop blobs that are not lettering: touching the crop border, or tiny specks far from the text band."""
    m = cov >= 0.5; lab, n = ndimage.label(m, structure=np.ones((3, 3)))
    if n == 0: return cov
    sizes = ndimage.sum(m, lab, range(1, n + 1)); total = sizes.sum()
    border = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}
    big = [i + 1 for i in np.argsort(sizes)[::-1] if sizes[i] >= 0.02 * total]
    ys = np.concatenate([np.nonzero(lab == b)[0] for b in big]) if big else np.nonzero(m)[0]
    y0, y1 = np.percentile(ys, 1), np.percentile(ys, 99); hgt = y1 - y0
    keep = np.zeros(n + 1, bool)
    for i in range(1, n + 1):
        if i in border and sizes[i - 1] < 0.05 * total: continue
        cy = np.nonzero(lab == i)[0].mean()
        if sizes[i - 1] < min_frac * total and not (y0 - 0.6 * hgt <= cy <= y1 + 0.6 * hgt): continue
        keep[i] = True
    soft = ndimage.grey_dilation(keep[lab].astype(np.float32), size=(3, 3))     # keep each blob's antialiased rim
    return cov * soft

# ---------- measurement ----------
def measure(cov):
    from .residual_clone import font_measurements
    m = font_measurements(cov)
    mask = cov >= 0.5
    from skimage.morphology import skeletonize
    sk = skeletonize(mask); dt = ndimage.distance_transform_edt(mask)
    w = 2 * dt[sk]
    m['stroke_width_robust'] = M.robust(w)
    # pen angle: thickness as a function of stroke direction, w(theta) ~ a + b|sin(theta - phi)|
    gy, gx = np.gradient(ndimage.gaussian_filter(dt, 1.0))
    th = np.arctan2(gy[sk], gx[sk]) + np.pi / 2           # stroke tangent is normal to the thickness gradient
    best = None
    for phi in np.radians(np.arange(0, 180, 3)):
        A = np.c_[np.ones_like(th), np.abs(np.sin(th - phi))]
        coef, res, *_ = np.linalg.lstsq(A, w, rcond=None)
        r = float(np.sum((A @ coef - w) ** 2))
        if best is None or r < best[0]: best = (r, phi, coef)
    m['pen_angle_deg'] = round(float(np.degrees(best[1])), 1); m['pen_contrast'] = round(float(best[2][1]), 2)
    lab, n = ndimage.label(mask, structure=np.ones((3, 3))); sizes = ndimage.sum(mask, lab, range(1, n + 1))
    m['marks_and_dots'] = int((sizes < 0.03 * mask.sum()).sum())
    m.update(M.topology(mask))
    ys, xs = np.nonzero(mask)
    h = ys.max() - ys.min() + 1
    m['ratios'] = dict(ascender_over_h=round(m['ascender_px'] / h, 3), descender_over_h=round(m['descender_px'] / h, 3),
                       stroke_median_over_h=round(m['stroke_width_robust'].get('median', 0) / h, 4), width_over_h=round((xs.max() - xs.min() + 1) / h, 3))
    return m

# ---------- rendering ----------
REF_H = 480          # reference raster height of the ink (px); every fitted parameter is one warp of its SDF
SSW = 2              # supersampling of the warp

class Glyphs:
    """Text rendered ONCE at high resolution as a signed distance field. Size, position, stretch, shear and stroke
    offset are then a single affine warp of the field: fast, smooth in every parameter, subpixel exact."""
    def __init__(self, font_path, text, rtl=True, ref_h=REF_H):
        self.font_path, self.text, self.rtl = font_path, text, rtl
        f = ImageFont.truetype(font_path, ref_h, layout_engine=ImageFont.Layout.RAQM)
        kw = dict(direction='rtl', language='ar') if rtl else {}
        anchor = 'rs' if rtl else 'ls'
        l, t, r, b = f.getbbox(text, anchor=anchor, **kw)
        pad = 40
        W, H = r - l + 2 * pad, b - t + 2 * pad
        im = Image.new('L', (W, H), 0)
        self.ax, self.ay = pad - l, pad - t                       # anchor point (end of baseline) in the raster
        ImageDraw.Draw(im).text((self.ax, self.ay), text, font=f, fill=255, anchor=anchor, **kw)
        a = np.asarray(im, np.float32) / 255
        self.sdf = (ndimage.distance_transform_edt(a >= 0.5) - ndimage.distance_transform_edt(a < 0.5)).astype(np.float32)
        self.sdf += (a - 0.5)                                        # subpixel correction from antialiasing
        ys, xs = np.nonzero(a >= 0.5)
        self.ink_h = float(ys.max() - ys.min() + 1); self.ink_w = float(xs.max() - xs.min() + 1)
        self.ink = (xs.min(), ys.min(), xs.max(), ys.max())

    def render(self, shape, p):
        """p: k (canvas px per raster px), xr, yb (anchor on canvas), sx, shear, delta (stroke offset, canvas px)."""
        H, W = shape; k, sx, sh = p['k'], p.get('sx', 1.0), p.get('shear', 0.0)
        # canvas = A @ (raster - anchor) + (xr, yb);  A = k * [[sx, -sh], [0, 1]]
        A = np.array([[k * sx, -k * sh], [0, k]], np.float64) * SSW
        t = np.array([p['xr'], p['yb']]) * SSW - A @ np.array([self.ax, self.ay])
        Mx = np.c_[A, t].astype(np.float32)
        s = cv2.warpAffine(self.sdf, Mx, (W * SSW, H * SSW), flags=cv2.INTER_LINEAR, borderValue=-1e3)
        s = s * (k * SSW) + p.get('delta', 0.0) * SSW              # distance in supersampled canvas px
        c = np.clip(0.5 + s, 0, 1)
        return c.reshape(H, SSW, W, SSW).mean(axis=(1, 3))

_gcache = {}
def glyphs(font_path, text, rtl=True):
    key = (font_path, text, rtl)
    if key not in _gcache:
        _gcache[key] = Glyphs(font_path, text, rtl)
        if len(_gcache) > 24: _gcache.pop(next(iter(_gcache)))
    return _gcache[key]

def render(font_path, text, shape, p, rtl=True):
    """Public renderer; p uses size = ink height in canvas px (k derived from it)."""
    g = glyphs(font_path, text, rtl); q = dict(p); q['k'] = p['size'] / g.ink_h
    return g.render(shape, q)

def soft_iou(a, b): return float(np.minimum(a, b).sum() / max(np.maximum(a, b).sum(), 1e-9))

# ---------- font search ----------
def _norm_mask(cov, h=64):
    m = cov >= 0.5; ys, xs = np.nonzero(m)
    if len(xs) == 0: return None
    c = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.uint8)
    w = max(4, int(round(c.shape[1] * h / c.shape[0])))
    return cv2.resize(c, (min(w, 2000), h), interpolation=cv2.INTER_AREA) > 0

def _iou_box(a, b):
    if a is None or b is None: return 0.0
    b = cv2.resize(b.astype(np.uint8), (a.shape[1], a.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    aspect = min(a.shape[1], b.shape[1]) / max(a.shape[1], b.shape[1])
    return float((a & b).sum() / max((a | b).sum(), 1))

def covers(font_path, text):
    from fontTools.ttLib import TTFont
    try:
        cmap = TTFont(font_path, lazy=True).getBestCmap()
    except Exception:
        return False
    return all(ord(c) in cmap for c in text if not c.isspace())

def segment_words(cov, n, rtl=True):
    """Split a line into n word boxes at the n-1 widest blank-column gaps (Arabic letters such as alef leave small
    gaps inside words; the gaps between words are the widest). Returns boxes in reading order."""
    cols = (cov >= 0.5).any(axis=0); xs = np.nonzero(cols)[0]
    if n <= 1 or len(xs) == 0: return [(int(xs.min()), int(xs.max()) + 1)] if len(xs) else []
    gaps = []; x = xs.min()
    while x <= xs.max():
        if not cols[x]:
            g0 = x
            while x <= xs.max() and not cols[x]: x += 1
            gaps.append((x - g0, g0, x))
        x += 1
    cuts = sorted(sorted(gaps, reverse=True)[:n - 1], key=lambda g: g[1])
    edges = [xs.min()] + [ (g[1] + g[2]) // 2 for g in cuts] + [xs.max() + 1]
    boxes = [(int(edges[i]), int(edges[i + 1])) for i in range(len(edges) - 1)]
    return boxes[::-1] if rtl else boxes

def word_score(cov, font_path, text, rtl=True, work_h=72):
    """Mean aligned IoU of each word on its own segment (font judged by letter shapes, not by its spacing)."""
    words = text.split(' '); boxes = segment_words(cov, len(words), rtl)
    if len(boxes) != len(words): return 0.0
    ys, xs = np.nonzero(cov >= 0.5); y0, y1 = ys.min(), ys.max() + 1
    s = work_h / (y1 - y0); scores = []
    for w, (a, b) in zip(words, boxes):
        crop = cov[max(0, y0 - 4):y1 + 4, max(0, a - 4):b + 4]
        small = cv2.resize(crop.astype(np.float32), (max(8, int(crop.shape[1] * s)), max(8, int(crop.shape[0] * s))), interpolation=cv2.INTER_AREA)
        if not (small >= 0.5).any(): return 0.0
        g = Glyphs(font_path, w, rtl, ref_h=96); p = _init(small, g); best = 0
        for dl in (-1.0, 0.0, 1.0):
            q = dict(p); q['delta'] = dl; q['k'] = q['size'] / g.ink_h
            best = max(best, soft_iou(small, g.render(small.shape, q)))
        scores.append(best)
    return float(np.mean(scores))

def search(cov, text, fonts, top=5, rtl=True, work_h=72, log=None):
    """Stage 1: every font that covers the text is aligned word by word (ink height, width via stretch, ink box,
    small stroke-offset sweep) at a reduced size, and ranked by the mean soft IoU of its words."""
    out = []
    for fp in fonts:
        if not covers(fp, text): continue
        try: out.append((word_score(cov, fp, text, rtl, work_h), fp))
        except Exception: continue
    out.sort(reverse=True)
    return out[:top]

# ---------- fit (correction loop) ----------
KEYS = ['size', 'xr', 'yb', 'sx', 'shear', 'delta']

def _init(cov, g):
    ys, xs = np.nonzero(cov >= 0.5)
    h_t, w_t = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    p = dict(size=float(h_t), xr=0.0, yb=0.0, sx=1.0, shear=0.0, delta=0.0)
    k = h_t / g.ink_h; p['sx'] = float(np.clip(w_t / (g.ink_w * k), 0.75, 1.3))
    x0, y0, x1, y1 = g.ink
    p['yb'] = float(ys.min() + (g.ay - y0) * k)
    p['xr'] = float(xs.max() + 1 + (g.ax - x1 - 1) * k * p['sx']) if g.rtl else float(xs.min() + (g.ax - x0) * k * p['sx'])
    return p

class Line:
    """A line = words, each its own SDF raster, placed by the font's own layout plus a fitted per-word offset."""
    def __init__(self, font_path, text, rtl=True):
        self.full = glyphs(font_path, text, rtl)
        self.words = text.split(' ')
        f = ImageFont.truetype(font_path, REF_H, layout_engine=ImageFont.Layout.RAQM)
        kw = dict(direction='rtl', language='ar') if rtl else {}
        self.g = [glyphs(font_path, w, rtl) for w in self.words]
        self.off = [f.getlength(' '.join(self.words[:i]) + (' ' if i else ''), **kw) for i in range(len(self.words))]
        self.rtl = rtl
    def render(self, shape, p, dxs=None):
        dxs = dxs if dxs is not None else [0.0] * len(self.words)
        k = p['size'] / self.full.ink_h; out = None
        for g, o, dx in zip(self.g, self.off, dxs):
            q = dict(p); q['k'] = k
            q['xr'] = p['xr'] + (-o if self.rtl else o) * k * p.get('sx', 1.0) + dx
            c = g.render(shape, q); out = c if out is None else np.maximum(out, c)
        return out

def _word_init(cov, L, p0):
    """Place every word on its own segment of the source (widest gaps), with the size from the line's ink height and
    the stretch from the median word-width ratio, so spacing differences go to per-word offsets."""
    p = dict(p0); boxes = segment_words(cov, len(L.words), L.rtl)
    if len(boxes) != len(L.words): return p, [0.0] * len(L.words)
    k = p['size'] / L.full.ink_h; ratios = []
    for g, (a, b) in zip(L.g, boxes): ratios.append((b - a) / max(g.ink_w * k, 1))
    p['sx'] = float(np.clip(np.median(ratios), 0.7, 1.4))
    dxs = []
    for g, o, (a, b) in zip(L.g, L.off, boxes):
        q = dict(p); q['k'] = k; q['xr'] = p['xr'] - o * k * p['sx'] if L.rtl else p['xr'] + o * k * p['sx']
        c = g.render(cov.shape, q); cx = np.nonzero((c >= 0.5).any(axis=0))[0]
        dxs.append(float((a + b) / 2 - (cx.min() + cx.max() + 1) / 2) if len(cx) else 0.0)
    return p, dxs

def _fit_from(cov, L, p0, dxs, words, max_rounds, bounds, log, maxfev=700):
    base = np.array([p0[k] for k in KEYS]); scale = np.array([p0['size'] * 0.02, 1.0, 1.0, 0.02, 0.03, 0.4])
    dxs = list(dxs)
    def unpack(z):
        q = dict(zip(KEYS, (base + z * scale).tolist()))
        q['sx'] = min(max(q['sx'], 0.7), 1.4); q['shear'] = min(max(q['shear'], -0.45), 0.45)
        q['delta'] = min(max(q['delta'], -0.025 * q['size']), 0.025 * q['size'])
        return q
    def loss_g(z): return 1 - soft_iou(cov, L.render(cov.shape, unpack(z), dxs))
    z = np.zeros(len(KEYS)); best = loss_g(z); trace = [dict(round=0, loss=round(best, 5))]
    for d in (-2, -1, 1, 2, 3):
        zz = z.copy(); zz[5] = d; v = loss_g(zz)
        if v < best: best, z = v, zz
    for rnd in range(1, max_rounds + 1):
        r = optimize.minimize(loss_g, z, method='Powell', options=dict(xtol=1e-3, ftol=1e-6, maxfev=maxfev)); z = r.x
        if words and len(L.words) > 1:     # per-word spacing: bounded search of each word's dx
            q = unpack(z); span = 0.25 * q['size']
            for i in range(len(L.words)):
                def lw(dx, i=i):
                    d2 = list(dxs); d2[i] = dx; return 1 - soft_iou(cov, L.render(cov.shape, q, d2))
                rr = optimize.minimize_scalar(lw, bounds=(dxs[i] - span, dxs[i] + span), method='bounded', options=dict(xatol=0.05))
                if rr.fun < lw(dxs[i]) - 1e-5: dxs[i] = float(rr.x)
        cur = loss_g(z); c = L.render(cov.shape, unpack(z), dxs); met = M.shape(cov, c)
        trace.append(dict(round=rnd, loss=round(cur, 5), iou=round(met['iou'], 4), hausdorff95_px=round(met['hausdorff95_px'], 2),
                          word_dx=[round(v, 2) for v in dxs]))
        if log: log(f'  round {rnd}: loss {cur:.4f} IoU {met["iou"]:.4f} H95 {met["hausdorff95_px"]:.2f}px')
        if met['iou'] >= bounds['iou_min'] and met['hausdorff95_px'] <= bounds['hausdorff95_max_px']: best = cur; break
        if best - cur < 1e-5: best = min(best, cur); break
        best = cur
    q = unpack(z); q['word_dx'] = dxs
    return best, q, trace

COARSE_H = 48

def _moments(c):
    w = np.clip(c, 0, 1).astype(np.float64); ys, xs = np.mgrid[:c.shape[0], :c.shape[1]]; m = w.sum()
    my, mx = (w * ys).sum() / m, (w * xs).sum() / m
    return mx, my, np.sqrt((w * (xs - mx) ** 2).sum() / m), np.sqrt((w * (ys - my) ** 2).sum() / m)

def _moment_correct(cov, L, p, dxs, iters=3):
    """Analytic correction: match the ink's second moments (spread in x and y) and centroid between clone and
    source. Size and stretch are coupled for a search; moments separate them in closed form."""
    p = dict(p)
    tx, ty, tsx, tsy = _moments(cov)
    for _ in range(iters):
        c = L.render(cov.shape, p, dxs); cx, cy, csx, csy = _moments(c)
        fy = tsy / csy; fx = tsx / csx
        p['size'] *= fy; p['sx'] = float(np.clip(p['sx'] * fx / fy, 0.7, 1.4))
        c = L.render(cov.shape, p, dxs); cx, cy, _, _ = _moments(c)
        p['xr'] += tx - cx; p['yb'] += ty - cy
    return p, dxs

def fit(cov, font_path, text, rtl=True, max_rounds=4, bounds=None, log=None, words=True, coarse=True):
    """Two starts, measured against each other: (A) the line as the font sets it, (B) each word placed on its own
    segment of the source. Both run the same correction loop; the lower error wins and the losing start is kept
    in the trace. Word offsets stay 0 unless they lower the error."""
    bounds = bounds or M.BOUNDS
    L = Line(font_path, text, rtl)
    ys = np.nonzero((cov >= 0.5).any(axis=1))[0]; h = ys.max() - ys.min() + 1
    if coarse and h > 1.6 * COARSE_H:
        # coarse-to-fine: solve on a reduced copy, then one short refinement at full size
        s = COARSE_H / h
        small = cv2.resize(cov.astype(np.float32), (max(8, int(round(cov.shape[1] * s))), max(8, int(round(cov.shape[0] * s)))), interpolation=cv2.INTER_AREA)
        sx_, sy_ = small.shape[1] / cov.shape[1], small.shape[0] / cov.shape[0]
        q, _, tr = fit(small, font_path, text, rtl, max_rounds, dict(bounds, iou_min=0.0), None, words, coarse=False)
        sc = (sx_ + sy_) / 2
        p1 = dict(size=q['size'] / sy_, xr=q['xr'] / sx_, yb=q['yb'] / sy_, sx=q['sx'], shear=q['shear'] * sy_ / sx_, delta=q['delta'] / sc)
        d1 = [d / sx_ for d in q['word_dx']]
        if log: log(f' coarse {small.shape[1]}x{small.shape[0]} -> refine at full size')
        loss, q2, tr2 = _fit_from(cov, L, p1, d1, words, 1, bounds, log, maxfev=260)
        return q2, L.render(cov.shape, q2, q2['word_dx']), [dict(stage='coarse')] + tr + [dict(stage='refine')] + tr2
    p0 = _init(cov, L.full)
    runs = []
    if log: log(' start A (line)')
    runs.append(('line',) + _fit_from(cov, L, p0, [0.0] * len(L.words), words, max_rounds, bounds, log))
    if words and len(L.words) > 1:
        pw, dw = _word_init(cov, L, p0)
        if log: log(' start B (words on source segments)')
        runs.append(('words',) + _fit_from(cov, L, pw, dw, True, max_rounds, bounds, log))
    runs.sort(key=lambda r: r[1])
    name, loss, q, trace = runs[0]
    trace = [dict(start=name)] + trace + [dict(other_starts={r[0]: round(r[1], 5) for r in runs[1:]})]
    return q, L.render(cov.shape, q, q['word_dx']), trace

def psf_match(src, clean):
    """Estimate the source's blur (Gaussian PSF) by least squares on coverage and pass the clone through it, so the
    clone is compared with the source through the same imaging chain (forward model)."""
    best = (float(np.mean((src - clean) ** 2)), 0.0, clean)
    for sg in (0.4, 0.6, 0.8, 1.0, 1.3, 1.6, 2.0):
        b = cv2.GaussianBlur(clean.astype(np.float32), (0, 0), sg)
        e = float(np.mean((src - b) ** 2))
        if e < best[0]: best = (e, sg, b)
    return best[1], best[2]

def baseline_of(cov):
    from .residual_clone import font_measurements
    return font_measurements(cov)['baseline_y_px']

def clone(cov, text, fonts, rtl=True, top=3, log=print, bounds=None, full=True):
    bounds = bounds or M.BOUNDS
    cands = search(cov, text, fonts, top=top * 2, rtl=rtl)
    seen, uniq = set(), []
    for sc, fp in cands:
        key = round(sc, 5)
        if key in seen: continue          # identical score on the same text = the same outlines (renamed font)
        seen.add(key); uniq.append((sc, fp))
    cands = uniq[:top]
    if log: log('candidates: ' + ', '.join(f'{os.path.basename(f)} {s:.3f}' for s, f in cands))
    def _score(fp, q, c):
        sig, cb = psf_match(cov, c)
        met = M.shape(cov, cb); met['raw_vs_source'] = {k: v for k, v in M.shape(cov, c).items() if isinstance(v, float)}
        met['psf_sigma_px'] = sig
        met['baseline_err_px'] = float(abs(baseline_of(c) - baseline_of(cov)))
        return met
    def _passes(met):
        return met['iou'] >= bounds['iou_min'] and met['hausdorff95_px'] <= bounds['hausdorff95_max_px']
    # stage 1: fast coarse-to-fine fit ranks the candidates (cheap, can stop in a shallow minimum)
    best = None
    for s, fp in cands:
        if log: log(f'rank-fit {os.path.basename(fp)}')
        q, c, tr = fit(cov, fp, text, rtl, bounds=bounds, log=log, coarse=True)
        met = _score(fp, q, c)
        if best is None or met['iou'] > best[2]['iou']: best = (fp, q, met, tr, c, s)
        if _passes(met): break
    # stage 2: the winner alone gets the full-resolution two-start fit (accurate, slow); keep whichever is better
    if not _passes(best[2]) and full:
        fp, s = best[0], best[5]
        if log: log(f'full fit {os.path.basename(fp)}')
        q, c, tr = fit(cov, fp, text, rtl, bounds=bounds, log=log, coarse=False)
        met = _score(fp, q, c)
        if met['iou'] > best[2]['iou']: best = (fp, q, met, [dict(stage='rank')] + best[3] + [dict(stage='full')] + tr, c, s)
    fp, q, met, tr, c, s = best
    m = cov >= 0.5
    touches = bool(m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any())
    if touches: met['warning'] = 'lettering touches the crop edge: widen the box, the measurement may be cut'
    model = dict(font=fp, font_name=os.path.basename(fp), text=text, rtl=rtl, params=q, search_score=s,
                 measurements=measure(cov), canvas=list(cov.shape))
    cert = M.certificate('fontclone', 'modelled-vs-source', met, bounds,
                         extra=dict(model=dict(font=os.path.basename(fp), params=q), correction_trace=tr,
                                    candidates=[(round(a, 4), os.path.basename(b)) for a, b in cands],
                                    note='level exact needs --exact (vector + residual); dua reel text must use the modelled level (RD_RULES 13: no source text pixels).'))
    return model, c, cert

def draw_new(model, text, shape=None, xr=None, yb=None, spacing='font'):
    """New words with the fitted model. Word spacing: the font's own ('font') or the source's median extra gap ('source')."""
    p = {k: v for k, v in model['params'].items() if k != 'word_dx'}
    if xr is not None: p['xr'] = xr
    if yb is not None: p['yb'] = yb
    L = Line(model['font'], text, model.get('rtl', True)); n = len(L.words)
    dx = model['params'].get('word_dx') or [0.0]
    gap = float(np.median(np.diff(dx))) if len(dx) > 1 else 0.0
    dxs = [i * gap for i in range(n)] if spacing == 'source' else [0.0] * n
    return L.render(tuple(shape or model['canvas']), p, dxs)

def diff_image(ref, cand):
    """green = both, red = source only (missing in clone), blue = clone only (extra)."""
    r, c = ref >= 0.5, cand >= 0.5
    im = np.full(ref.shape + (3,), 255, np.uint8)
    im[r & c] = (60, 160, 60); im[r & ~c] = (40, 40, 220); im[~r & c] = (220, 120, 40)
    return im

# ---------- fallback: vector trace of the source lettering ----------
def trace(cov, settings=((0.6, 0.8), (0.4, 0.5), (0.3, 0.35), (0.0, 0.25), (0.0, 0.0))):
    """No font passes: rebuild the lettering as NEW vector contours measured from the source coverage (subpixel
    iso-line, smoothing, Douglas-Peucker). Correction loop: start smooth and light, tighten until the certificate
    passes; the lightest passing setting wins (fewest points)."""
    from .residual_clone import extract_contours, render_contours
    tried = []; out = None
    for smooth, eps in settings:
        src = ndimage.gaussian_filter(cov.astype(np.float64), smooth) if smooth else cov
        raw, contours = extract_contours(src, eps)
        c = render_contours(cov.shape, contours if eps else raw, 4)
        sig, cb = psf_match(cov, c)
        met = M.shape(cov, cb); met['psf_sigma_px'] = sig
        met['raw_vs_source'] = {k: v for k, v in M.shape(cov, c).items() if isinstance(v, float)}
        met['baseline_err_px'] = float(abs(baseline_of(c) - baseline_of(cov)))
        cert = M.certificate('fontclone', 'vector-trace-of-source', met, M.BOUNDS)
        pts = int(sum(len(p) for p in (contours if eps else raw)))
        tried.append(dict(smooth=smooth, epsilon=eps, points=pts, iou=round(met['iou'], 4), h95=met['hausdorff95_px'], passed=cert['passed']))
        out = (contours if eps else raw, c, cert, smooth, eps, pts)
        if cert['passed']: break
    contours, c, cert, smooth, eps, pts = out
    cert.update(points=pts, contours=len(contours), smooth=smooth, epsilon=eps, correction_trace=tried,
                note='drawn as new vector paths measured from the source (no source pixels are used).')
    return contours, c, cert

def contours_svg(contours, w, h, fill='#ffffff'):
    d = ' '.join('M ' + ' L '.join(f'{x:.2f} {y:.2f}' for x, y in p) + ' Z' for p in contours)
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><path fill="{fill}" fill-rule="evenodd" d="{d}"/></svg>'
