"""Mask -> smooth vector outlines (SVG) and back to crisp anti-aliased masks at any resolution.

Used for custom calligraphy, medallions, frames and ornaments with no library font (Living Pen route):
the clean 2x-grid layer is upsampled with a soft kernel, contoured at the 50 % level, each contour is
smoothed along its arc (keeps corners within a fraction of a source pixel) and written as cubic
Beziers (Catmull-Rom). Rendering fills the polygons at 4x and area-averages down.
"""
from __future__ import annotations

import cv2
import numpy as np

UP = 4  # contouring resolution relative to the 2x grid


def mask_to_contours(mask, k_grid=2, smooth_src_px=0.18):
    """mask: float/bool on the element grid (k_grid px per source px).
    Returns list of float32 (n,2) contours in GRID coordinates (outer + holes, even-odd)."""
    m = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 0.6)
    big = cv2.resize(m, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    b = (big >= 0.5).astype(np.uint8)
    cs, _ = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    sig = max(0.6, smooth_src_px * k_grid * UP)
    out = []
    for c in cs:
        p = c[:, 0, :].astype(np.float32)
        if len(p) < 8:
            continue
        n = len(p)
        r = int(3 * sig)
        if n > 2 * r + 1:
            ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
            ker /= ker.sum()
            pp = np.concatenate([p[-r:], p, p[:r]])
            p = np.stack([np.convolve(pp[:, 0], ker, "valid"), np.convolve(pp[:, 1], ker, "valid")], 1)
        step = max(1, int(round(sig / 2)))
        p = p[::step]
        out.append(((p + 0.5) / UP - 0.5).astype(np.float32))
    return out


def render_contours(contours, shape_grid, k_out, ss=4):
    """Fill contours (grid coords) into a float mask of shape shape_grid*k_out, anti-aliased."""
    H, W = int(round(shape_grid[0] * k_out)), int(round(shape_grid[1] * k_out))
    canvas = np.zeros((H * ss, W * ss), np.uint8)
    shift = 4
    pts = [np.round(((c + 0.5) * k_out * ss - 0.5) * (1 << shift)).astype(np.int32).reshape(-1, 1, 2) for c in contours]
    if pts:
        cv2.fillPoly(canvas, pts, 255, lineType=cv2.LINE_8, shift=shift)
    return cv2.resize(canvas.astype(np.float32) / 255.0, (W, H), interpolation=cv2.INTER_AREA)


def _catmull(p):
    n = len(p)
    segs = []
    for i in range(n):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        c1 = p1 + (p2 - p0) / 6.0
        c2 = p2 - (p3 - p1) / 6.0
        segs.append((c1, c2, p2))
    return segs


def to_svg_path(contours, scale=1.0, offset=(0.0, 0.0)):
    parts = []
    for c in contours:
        q = c * scale + np.asarray(offset, np.float32)
        if len(q) > 400:
            q = q[::max(1, len(q) // 400)]
        d = [f"M{q[0, 0]:.2f},{q[0, 1]:.2f}"]
        for c1, c2, p2 in _catmull(q):
            d.append(f"C{c1[0]:.2f},{c1[1]:.2f} {c2[0]:.2f},{c2[1]:.2f} {p2[0]:.2f},{p2[1]:.2f}")
        d.append("Z")
        parts.append(" ".join(d))
    return " ".join(parts)


def write_svg(path, layers, width, height):
    """layers: list of (svg_path_d, '#rrggbb', opacity)."""
    body = "\n".join(f'  <path d="{d}" fill="{col}" fill-opacity="{op:.3f}" fill-rule="evenodd"/>'
                     for d, col, op in layers)
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
                f'viewBox="0 0 {width} {height}">\n{body}\n</svg>\n')


def bgr_hex(bgr):
    b, g, r = (int(np.clip(v, 0, 255)) for v in bgr)
    return f"#{r:02x}{g:02x}{b:02x}"
