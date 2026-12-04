"""Automatic font identification from the owner's font library (fonts-library-v1, 1,076 fonts).

The extracted fill silhouette of one text element (2x grid) is compared with the same text shaped by
HarfBuzz/RAQM (RTL, ar) in every library font that has the needed glyphs:
  stage 1  coarse IoU at 64 px height, box-fitted (all fonts, ~2-4 s),
  stage 2  top-K re-rendered at the exact pixel size, sub-pixel shift + scale search, IoU + SSIM.
The winner gives size, origin, stroke and colours so the element can be re-typeset crisp at any scale.
"""
from __future__ import annotations

import os
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    from fontTools.ttLib import TTFont
except Exception:  # optional
    TTFont = None

SS = 4  # supersampling for text rendering


def load_library(root, index_path=None, arabic_only=True):
    import json
    idx_p = index_path or os.path.join(root, "library_index.json")
    with open(idx_p, encoding="utf-8") as f:
        idx = json.load(f)
    out = []
    for e in idx:
        p = os.path.join(root, e["file"])
        if not os.path.exists(p) or e.get("glyph_font"):
            continue
        if arabic_only and not e.get("arabic", False):
            continue
        out.append({"name": e["name"], "path": p, "file": e["file"], "licence": e.get("licence", "unknown")})
    return out


@lru_cache(maxsize=4096)
def _cmap(path):
    if TTFont is None:
        return None
    try:
        f = TTFont(path, fontNumber=0, lazy=True)
        return frozenset(f.getBestCmap() or {})
    except Exception:
        return None


def has_glyphs(path, text):
    cm = _cmap(path)
    if cm is None:
        return True
    need = {ord(c) for c in text if not c.isspace() and ord(c) not in (0x200C, 0x200D, 0x200F, 0x200E)}
    return need <= cm


@lru_cache(maxsize=8192)
def _font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def is_rtl(text):
    return any("֐" <= c <= "ࣿ" or "ﭐ" <= c <= "﻿" for c in text)


def _draw_spaced(draw, off, text, font, spacing, **kw):
    x, y = off
    for ch in text:
        draw.text((x, y), ch, font=font, **kw)
        x += font.getlength(ch) + spacing


def render_mask(path, text, size_px, stroke_px=0.0, ss=SS, spacing_em=0.0):
    """Shape and draw `text`; returns (fill, outer, origin) as float masks at 1/ss of the
    supersampled canvas, cropped to the ink box (outer includes stroke). origin = ink box
    top-left relative to the PIL draw origin (in output px)."""
    s = max(1, int(round(size_px * ss)))
    font = _font(path, s)
    kw = {"direction": "rtl", "language": "ar"} if is_rtl(text) else {}
    sw = int(round(stroke_px * ss))
    spacing = spacing_em * s
    l, t, r, b = font.getbbox(text, stroke_width=sw, **kw)
    if spacing and not kw:
        r = r + spacing * max(0, len(text) - 1) + (1 if spacing > 0 else 0)
    W, H = int(r - l + 4 * ss), int(b - t + 4 * ss)
    if W <= 0 or H <= 0 or W * H > 6e7:
        return None
    off = (-l + 2 * ss, -t + 2 * ss)
    fill = Image.new("L", (W, H), 0)
    if spacing and not kw:
        _draw_spaced(ImageDraw.Draw(fill), off, text, font, spacing, fill=255)
    else:
        ImageDraw.Draw(fill).text(off, text, font=font, fill=255, **kw)
    outer = None
    if sw > 0:
        outer = Image.new("L", (W, H), 0)
        if spacing and not kw:
            _draw_spaced(ImageDraw.Draw(outer), off, text, font, spacing, fill=255, stroke_width=sw, stroke_fill=255)
        else:
            ImageDraw.Draw(outer).text(off, text, font=font, fill=255, stroke_width=sw, stroke_fill=255, **kw)
    fa = np.asarray(fill, np.float32) / 255.0
    oa = None if outer is None else np.asarray(outer, np.float32) / 255.0
    ref = oa if oa is not None else fa
    ys, xs = np.nonzero(ref > 0.02)
    if len(xs) == 0:
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    # pad crop to a multiple of ss so the downsample is exact
    x0 -= x0 % ss
    y0 -= y0 % ss
    x1 += (-x1) % ss
    y1 += (-y1) % ss
    fa = fa[y0:y1, x0:x1]
    oa = None if oa is None else oa[y0:y1, x0:x1]
    h, w = fa.shape[0] // ss, fa.shape[1] // ss
    fa = cv2.resize(fa, (w, h), interpolation=cv2.INTER_AREA)
    oa = None if oa is None else cv2.resize(oa, (w, h), interpolation=cv2.INTER_AREA)
    origin = ((x0 - off[0]) / ss, (y0 - off[1]) / ss)
    return fa, oa, origin


def _ink_crop(m, thr=0.5):
    ys, xs = np.nonzero(m > thr)
    if len(xs) == 0:
        return None, None
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)


def _moments(m):
    ys, xs = np.nonzero(m > 0.5)
    if len(xs) < 5:
        return None
    return {"area": float(len(xs)), "cx": float(xs.mean()), "cy": float(ys.mean()),
            "sx": float(xs.std()), "sy": float(ys.std())}


def iou(a, b):
    a, b = a > 0.5, b > 0.5
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def _ssim(a, b):
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    C1, C2 = 0.01 ** 2, 0.03 ** 2
    mu_a, mu_b = cv2.GaussianBlur(a, (7, 7), 1.5), cv2.GaussianBlur(b, (7, 7), 1.5)
    sa = cv2.GaussianBlur(a * a, (7, 7), 1.5) - mu_a ** 2
    sb = cv2.GaussianBlur(b * b, (7, 7), 1.5) - mu_b ** 2
    sab = cv2.GaussianBlur(a * b, (7, 7), 1.5) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + C1) * (2 * sab + C2)) / ((mu_a ** 2 + mu_b ** 2 + C1) * (sa + sb + C2))
    return float(m.mean())


def match(target, text, fonts, top_k=12, coarse_h=64, log=None):
    """target: float/bool fill mask on the element's 2x grid. Returns ranked list of candidates."""
    tcrop, tbox = _ink_crop(target.astype(np.float32))
    if tcrop is None:
        return []
    Th, Tw = tcrop.shape
    sc = coarse_h / Th
    cw = max(8, int(round(Tw * sc)))
    tc = cv2.resize(tcrop.astype(np.float32), (cw, coarse_h), interpolation=cv2.INTER_AREA)
    coarse = []
    spacings = (0.0,) if is_rtl(text) else (0.0, 0.05, 0.1, 0.18, 0.28, 0.4, 0.55)
    for f in fonts:
        if not has_glyphs(f["path"], text):
            continue
        best_f = None
        for sp in spacings:
            try:
                r = render_mask(f["path"], text, 64, ss=1, spacing_em=sp)
            except Exception:
                break
            if r is None:
                break
            fcrop, _ = _ink_crop(r[0], 0.35)
            if fcrop is None:
                break
            fh, fw = fcrop.shape
            ratio = (fw * Th / fh) / Tw
            if abs(np.log(ratio)) > 0.35:
                continue
            fc = cv2.resize(fcrop, (cw, coarse_h), interpolation=cv2.INTER_AREA)
            score = iou(fc, tc) * (1 - abs(np.log(ratio)))
            if best_f is None or score > best_f[0]:
                best_f = (score, dict(f, spacing_em=sp), ratio)
        if best_f:
            coarse.append(best_f)
    coarse.sort(key=lambda x: -x[0])
    if log:
        log(f"  fontmatch: {len(coarse)} fonts shaped, refining top {min(top_k, len(coarse))}")
    out = []
    for score0, f, ratio in coarse[:top_k]:
        best = _refine(f, text, tcrop, tbox, target.shape)
        if best:
            best.update({"name": f["name"], "file": f["file"], "path": f["path"], "licence": f["licence"],
                         "coarse": round(score0, 4), "spacing_em": f.get("spacing_em", 0.0)})
            out.append(best)
    out.sort(key=lambda d: -d["score"])
    return out


def _refine(f, text, tcrop, tbox, shape):
    """Area + centroid initialisation (robust to stray pixels), then scale and sub-pixel shift search."""
    sp = f.get("spacing_em", 0.0)
    tgt = np.zeros(shape, np.float32)
    tgt[tbox[1]:tbox[3], tbox[0]:tbox[2]] = tcrop
    tgt_b = tgt > 0.5
    mt = _moments(tgt)
    r = render_mask(f["path"], text, 100, spacing_em=sp)
    if r is None or mt is None:
        return None
    mf = _moments(r[0])
    if mf is None:
        return None
    size_area = 100.0 * np.sqrt(mt["area"] / mf["area"])
    # robust ink-box height (1st..99th percentile rows) as a second, independent size estimate
    def rh(m):
        ys = np.nonzero(m > 0.5)[0]
        return np.percentile(ys, 99) - np.percentile(ys, 1) + 1
    def rw(m):
        xs = np.nonzero(m > 0.5)[1]
        return np.percentile(xs, 99) - np.percentile(xs, 1) + 1
    size_box = 100.0 * 0.5 * (rh(tgt) / rh(r[0]) + rw(tgt) / rw(r[0]))
    cache = {}

    def place(size, dx, dy):
        key = round(size, 3)
        if key not in cache:
            rr = render_mask(f["path"], text, size, spacing_em=sp)
            if rr is None:
                return None, None
            cache[key] = (rr, _moments(rr[0]))
        (fm, _, origin), m2 = cache[key]
        ox, oy = mt["cx"] - m2["cx"] + dx, mt["cy"] - m2["cy"] + dy
        M = np.float32([[1, 0, ox], [0, 1, oy]])
        return cv2.warpAffine(fm, M, (shape[1], shape[0]), flags=cv2.INTER_LINEAR), (ox, oy, origin)

    tgt_s = cv2.GaussianBlur(tgt_b.astype(np.float32), (0, 0), 1.5)

    def objective(p):
        ps = cv2.GaussianBlur((p > 0.5).astype(np.float32), (0, 0), 1.5)
        return float(np.minimum(ps, tgt_s).sum() / max(1e-6, np.maximum(ps, tgt_s).sum()))

    best = None
    for size0 in (size_area, size_box):
        for ds in np.linspace(0.94, 1.06, 9):
            for dx0 in (-4.0, 0.0, 4.0):
                for dy0 in (-4.0, 0.0, 4.0):
                    p, info = place(size0 * ds, dx0, dy0)
                    if p is None:
                        continue
                    sc = objective(p)
                    if best is None or sc > best[0]:
                        best = (sc, size0 * ds, dx0, dy0)
    if best is None:
        return None
    # coordinate descent: scale (fine), x, y in shrinking steps
    for step_s, step_p in ((0.02, 2.0), (0.01, 1.0), (0.004, 0.5), (0.0015, 0.25)):
        improved = True
        while improved:
            improved = False
            sc0, size, dx, dy = best
            for cand in ((size * (1 + step_s), dx, dy), (size * (1 - step_s), dx, dy), (size, dx + step_p, dy),
                         (size, dx - step_p, dy), (size, dx, dy + step_p), (size, dx, dy - step_p)):
                p, _ = place(*cand)
                if p is None:
                    continue
                sc = objective(p)
                if sc > best[0] + 1e-4:
                    best = (sc, *cand)
                    improved = True
    _, size, dx, dy = best
    placed, (ox, oy, origin) = place(size, dx, dy)
    sc = iou(placed, tgt_b)
    ss = _ssim(placed, tgt)
    return {"score": round(sc, 4), "ssim": round(ss, 4), "size_grid": round(size, 4),
            "draw_origin_grid": [round(float(ox - origin[0]), 4), round(float(oy - origin[1]), 4)],
            "placed": placed}


def render_element(cand, text, grid_shape, k_out, stroke_grid=0.0):
    """Re-typeset at factor k_out relative to the element's 2x grid (k_out=1 -> grid resolution).
    Returns (fill, outer) float masks of shape grid_shape*k_out; outer is None without stroke."""
    size = cand["size_grid"] * k_out
    H, W = int(round(grid_shape[0] * k_out)), int(round(grid_shape[1] * k_out))
    gx, gy = cand["draw_origin_grid"][0] * k_out, cand["draw_origin_grid"][1] * k_out
    sp = cand.get("spacing_em", 0.0)
    rf = render_mask(cand["path"], cand.get("text", text), size, spacing_em=sp)
    if rf is None:
        return None, None
    fm, _, of = rf
    fill = cv2.warpAffine(fm, np.float32([[1, 0, gx + of[0]], [0, 1, gy + of[1]]]), (W, H), flags=cv2.INTER_LINEAR)
    outer = None
    if stroke_grid > 0:
        ro = render_mask(cand["path"], cand.get("text", text), size, stroke_px=stroke_grid * k_out, spacing_em=sp)
        if ro is not None:
            _, om, oo = ro
            outer = cv2.warpAffine(om, np.float32([[1, 0, gx + oo[0]], [0, 1, gy + oo[1]]]), (W, H),
                                   flags=cv2.INTER_LINEAR)
    return fill, outer
