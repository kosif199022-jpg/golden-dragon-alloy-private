#!/usr/bin/env python3
"""Pixel-exact residual clone prototype.

Model = editable vector contours + signed distance field + sparse residual.
The vector layer is an approximation.  Adding the stored residual to its
render reconstructs the native raster exactly (integer arithmetic).
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def sha256_array(a: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def estimate_coverage(rgba: np.ndarray):
    """Estimate foreground coverage by projecting pixels on bg->fg axis."""
    rgb = rgba[..., :3].astype(np.float64)
    alpha = rgba[..., 3].astype(np.float64) / 255.0
    h, w = alpha.shape
    corners = np.concatenate([
        rgb[: max(2, h // 20), : max(2, w // 20)].reshape(-1, 3),
        rgb[: max(2, h // 20), -max(2, w // 20):].reshape(-1, 3),
        rgb[-max(2, h // 20):, : max(2, w // 20)].reshape(-1, 3),
        rgb[-max(2, h // 20):, -max(2, w // 20):].reshape(-1, 3),
    ])
    bg = np.median(corners, axis=0)
    dist = np.linalg.norm(rgb - bg, axis=2)
    # Robust foreground colour: median of the most distant 0.5% pixels.
    cut = np.quantile(dist, 0.995)
    fg = np.median(rgb[dist >= cut], axis=0)
    axis = fg - bg
    denom = float(axis @ axis) or 1.0
    cov = ((rgb - bg) @ axis) / denom
    cov = np.clip(cov, 0.0, 1.0)
    # A genuinely transparent source already carries coverage in alpha.
    if np.min(alpha) < 0.98:
        cov = np.maximum(cov * alpha, alpha * (dist > 8))
    return cov.astype(np.float64), np.rint(bg).astype(int), np.rint(fg).astype(int)


def _point_line_distance(p, a, b):
    ab = b - a
    den = float(ab @ ab)
    if den == 0:
        return float(np.linalg.norm(p - a))
    t = np.clip(float((p - a) @ ab) / den, 0.0, 1.0)
    return float(np.linalg.norm(p - (a + t * ab)))


def simplify_open(points: np.ndarray, epsilon: float) -> np.ndarray:
    """Douglas-Peucker simplification."""
    if len(points) <= 2:
        return points
    keep = np.zeros(len(points), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        d = [_point_line_distance(points[k], points[i], points[j])
             for k in range(i + 1, j)]
        k = int(np.argmax(d)) + i + 1
        if d[k - i - 1] > epsilon:
            keep[k] = True
            stack.extend([(i, k), (k, j)])
    return points[keep]


def simplify_closed(points: np.ndarray, epsilon: float) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) > 1 and np.allclose(pts[0], pts[-1]):
        pts = pts[:-1]
    if len(pts) < 4:
        return pts
    # Split the ring at its diameter-ish pair, simplify both arcs.
    centre = pts.mean(axis=0)
    i = int(np.argmax(np.linalg.norm(pts - centre, axis=1)))
    j = int(np.argmax(np.linalg.norm(pts - pts[i], axis=1)))
    if i > j:
        i, j = j, i
    arc1 = simplify_open(pts[i:j + 1], epsilon)
    arc2 = simplify_open(np.vstack([pts[j:], pts[:i + 1]]), epsilon)
    out = np.vstack([arc1[:-1], arc2[:-1]])
    return out if len(out) >= 3 else pts


def extract_contours(coverage: np.ndarray, epsilon: float = 0.75):
    """Subpixel iso-coverage (0.5) contours by marching squares (scikit-image; the original used matplotlib's
    contour, whose .collections API was removed in matplotlib 3.10). Padded so contours at the border close."""
    from skimage import measure
    pad = np.pad(coverage, 1)
    raw = []
    for c in measure.find_contours(pad, 0.5):
        if len(c) >= 4:
            # (row, col) at pixel centres in the padded image -> (x, y) image-corner coordinates
            raw.append(np.c_[c[:, 1] - 1 + 0.5, c[:, 0] - 1 + 0.5].astype(np.float64))
    simplified = [simplify_closed(p, epsilon) for p in raw]
    simplified = [p for p in simplified if len(p) >= 3]
    return raw, simplified


def render_contours(shape, contours, supersample: int = 4) -> np.ndarray:
    """Even-odd scanline rasterizer; returns coverage in [0,1]."""
    h, w = shape
    ss = int(supersample)
    cov = np.zeros((h * ss, w * ss), dtype=np.float64)
    edges = []
    for poly in contours:
        p = np.asarray(poly, dtype=np.float64) * ss
        for a, b in zip(p, np.roll(p, -1, axis=0)):
            if abs(a[1] - b[1]) > 1e-12:
                edges.append((a, b))
    rows: list[list] = [[] for _ in range(h * ss)]
    for a, b in edges:
        y0 = max(0, int(math.floor(min(a[1], b[1]))))
        y1 = min(h * ss - 1, int(math.ceil(max(a[1], b[1]))))
        for y in range(y0, y1 + 1):
            rows[y].append((a, b))
    for y in range(h * ss):
        yc = y + 0.5
        xs = []
        for a, b in rows[y]:
            if (a[1] <= yc < b[1]) or (b[1] <= yc < a[1]):
                t = (yc - a[1]) / (b[1] - a[1])
                xs.append(a[0] + t * (b[0] - a[0]))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            x0 = max(0, int(math.floor(xs[i])))
            x1 = min(w * ss, int(math.ceil(xs[i + 1])))
            if x1 > x0:
                cov[y, x0:x1] = 1.0
    return cov.reshape(h, ss, w, ss).mean(axis=(1, 3))


def boundary(mask: np.ndarray) -> np.ndarray:
    eroded = ndimage.binary_erosion(mask)
    return mask & ~eroded


def shape_metrics(reference_cov, candidate_cov):
    ref = reference_cov >= 0.5
    cand = candidate_cov >= 0.5
    inter = np.logical_and(ref, cand).sum()
    union = np.logical_or(ref, cand).sum()
    rb, cb = boundary(ref), boundary(cand)
    # Distance from every pixel to the opposite boundary.
    d_to_cand = ndimage.distance_transform_edt(~cb)
    d_to_ref = ndimage.distance_transform_edt(~rb)
    d1 = d_to_cand[rb]
    d2 = d_to_ref[cb]
    both = np.concatenate([d1, d2]) if len(d1) and len(d2) else np.array([0.0])
    return {
        "iou": float(inter / union) if union else 1.0,
        "dice": float(2 * inter / (ref.sum() + cand.sum())) if ref.sum() + cand.sum() else 1.0,
        "coverage_mae": float(np.mean(np.abs(reference_cov - candidate_cov))),
        "chamfer_px": float(both.mean()),
        "hausdorff95_px": float(np.quantile(both, 0.95)),
        "hausdorff_max_px": float(both.max()),
        "reference_ink_px": int(ref.sum()),
        "candidate_ink_px": int(cand.sum()),
    }


def font_measurements(coverage: np.ndarray):
    mask = coverage >= 0.5
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise ValueError("no foreground found")
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]
    row_ink = mask.sum(axis=1).astype(np.float64)
    smooth = ndimage.uniform_filter1d(row_ink, size=5)
    # Arabic joining strokes create a strong horizontal band; use its peak
    # in the lower two thirds as the measured baseline estimate.
    start = int(mask.shape[0] * 0.35)
    # Earliest strong horizontal band: descender bowls can form a later,
    # slightly stronger band and must not be mistaken for the baseline.
    threshold = 0.85 * smooth[start:].max()
    baseline = int(start + np.argmax(smooth[start:]))
    for y in range(max(start, 1), mask.shape[0] - 1):
        if smooth[y] >= threshold and smooth[y] >= smooth[y - 1] \
                and smooth[y] >= smooth[y + 1]:
            baseline = y
            break
    labels, ncomp = ndimage.label(mask, structure=np.ones((3, 3)))
    comp_sizes = ndimage.sum(mask, labels, range(1, ncomp + 1)) if ncomp else []
    bg_labels, nbg = ndimage.label(~mask)
    border = set(np.unique(np.concatenate([
        bg_labels[0], bg_labels[-1], bg_labels[:, 0], bg_labels[:, -1]])))
    holes = sum(1 for i in range(1, nbg + 1) if i not in border)
    edt = ndimage.distance_transform_edt(mask)
    ridge = mask & (edt >= ndimage.maximum_filter(edt, size=3) - 1e-9) & (edt > 1.0)
    widths = 2.0 * edt[ridge]
    col_ink = mask.sum(axis=0)
    return {
        "bbox_xyxy": bbox,
        "width_px": bbox[2] - bbox[0],
        "height_px": bbox[3] - bbox[1],
        "baseline_y_px": baseline,
        "ascender_px": int(baseline - bbox[1]),
        "descender_px": int(bbox[3] - 1 - baseline),
        "ink_area_px": int(mask.sum()),
        "ink_density_in_bbox": float(mask[bbox[1]:bbox[3], bbox[0]:bbox[2]].mean()),
        "connected_components": int(ncomp),
        "component_sizes_px": [int(x) for x in sorted(comp_sizes, reverse=True)],
        "holes": int(holes),
        "euler_number": int(ncomp - holes),
        "stroke_width_px": {
            "p10": float(np.quantile(widths, 0.10)) if len(widths) else 0.0,
            "median": float(np.median(widths)) if len(widths) else 0.0,
            "p90": float(np.quantile(widths, 0.90)) if len(widths) else 0.0,
            "ridge_samples": int(len(widths)),
        },
        "row_ink_peak": int(row_ink.max()),
        "column_ink_peak": int(col_ink.max()),
    }


@dataclass
class CloneResult:
    source: np.ndarray
    coverage: np.ndarray
    sdf: np.ndarray
    raw_contours: list
    contours: list
    vector_rgba: np.ndarray
    residual: np.ndarray
    reconstructed: np.ndarray
    certificate: dict


def build_clone(source_rgba: np.ndarray, epsilon: float = 0.75,
                supersample: int = 4) -> CloneResult:
    source = np.asarray(source_rgba, dtype=np.uint8)
    coverage, bg, fg = estimate_coverage(source)
    raw, contours = extract_contours(coverage, epsilon)
    vector_cov = render_contours(coverage.shape, contours, supersample)
    vector_rgb = np.rint(
        bg[None, None, :] * (1 - vector_cov[..., None]) +
        fg[None, None, :] * vector_cov[..., None]).astype(np.uint8)
    vector_rgba = np.dstack([vector_rgb,
                             np.full(coverage.shape, 255, np.uint8)])
    residual = source.astype(np.int16) - vector_rgba.astype(np.int16)
    reconstructed = np.clip(vector_rgba.astype(np.int16) + residual,
                            0, 255).astype(np.uint8)
    mask = coverage >= 0.5
    sdf = (ndimage.distance_transform_edt(mask) -
           ndimage.distance_transform_edt(~mask)).astype(np.float32)
    metrics = shape_metrics(coverage, vector_cov)
    exact = np.all(reconstructed == source, axis=2)
    cert = {
        "model": "vector-contours + SDF + sparse-integer-residual",
        "epsilon_px": epsilon,
        "supersample": supersample,
        "background_rgb": bg.tolist(),
        "foreground_rgb": fg.tolist(),
        "raw_contour_points": int(sum(len(p) for p in raw)),
        "vector_contour_points": int(sum(len(p) for p in contours)),
        "contours": len(contours),
        "measurements": font_measurements(coverage),
        "vector_only_metrics": metrics,
        "residual": {
            "nonzero_pixels": int(np.any(residual != 0, axis=2).sum()),
            "nonzero_values": int(np.count_nonzero(residual)),
            "max_abs_value": int(np.abs(residual).max()),
            "mean_abs_value": float(np.abs(residual).mean()),
        },
        "reconstruction": {
            "exact_pixels_percent": float(exact.mean() * 100.0),
            "max_abs_channel_error": int(np.abs(
                reconstructed.astype(int) - source.astype(int)).max()),
            "source_sha256_rgba_bytes": sha256_array(source),
            "reconstructed_sha256_rgba_bytes": sha256_array(reconstructed),
            "byte_exact": bool(np.array_equal(source, reconstructed)),
        },
    }
    return CloneResult(source, coverage, sdf, raw, contours, vector_rgba,
                       residual, reconstructed, cert)


def contours_to_svg(contours, width, height, fg_rgb, bg_rgb):
    paths = []
    for poly in contours:
        pts = " L ".join(f"{x:.3f} {y:.3f}" for x, y in poly)
        paths.append(f"M {pts} Z")
    d = " ".join(paths)
    bg = "#%02x%02x%02x" % tuple(bg_rgb)
    fg = "#%02x%02x%02x" % tuple(fg_rgb)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="{bg}"/>'
            f'<path d="{d}" fill="{fg}" fill-rule="evenodd"/></svg>\n')


def save_package(result: CloneResult, out_dir: str | Path):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result.source).save(out / "source.png")
    Image.fromarray(result.vector_rgba).save(out / "vector_only.png")
    Image.fromarray(result.reconstructed).save(out / "reconstructed_exact.png")
    # Sparse residual: coordinates + int16 RGBA deltas.  This is lossless.
    ys, xs = np.nonzero(np.any(result.residual != 0, axis=2))
    np.savez_compressed(
        out / "residual_sparse.npz",
        shape=np.array(result.source.shape),
        y=ys.astype(np.int32), x=xs.astype(np.int32),
        delta=result.residual[ys, xs].astype(np.int16),
        sdf=result.sdf.astype(np.float16),
        coverage=(result.coverage * 65535).astype(np.uint16),
    )
    cert = dict(result.certificate)
    cert["files"] = {
        "source": "source.png", "vector_only": "vector_only.png",
        "svg": "clone.svg", "residual": "residual_sparse.npz",
        "reconstructed": "reconstructed_exact.png",
    }
    h, w = result.coverage.shape
    (out / "clone.svg").write_text(contours_to_svg(
        result.contours, w, h, cert["foreground_rgb"], cert["background_rgb"]))
    model = {
        "width": w, "height": h,
        "background_rgb": cert["background_rgb"],
        "foreground_rgb": cert["foreground_rgb"],
        "contours": [[[float(x), float(y)] for x, y in p]
                     for p in result.contours],
        "measurements": cert["measurements"],
    }
    (out / "model.json").write_text(json.dumps(model, ensure_ascii=False, indent=2))
    (out / "certificate.json").write_text(
        json.dumps(cert, ensure_ascii=False, indent=2))
    return cert
