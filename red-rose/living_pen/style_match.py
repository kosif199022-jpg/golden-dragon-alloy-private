"""Style-match gate: measure a finished character against reference art.

Measures only numbers (saturation, value range, contrast, line darkness,
line colour, shading softness, highlights, hue spread). Reference images
stay private on the owner's machine. Only the derived numeric ranges may be
committed (see MITCH_REFERENCE_STATS), never the pictures.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image

METRICS = ("sat_mean", "sat_p90", "lum_p3", "lum_p97", "lum_std", "dark_frac",
           "dark_sat", "soft_grad", "edge_frac", "hi_frac", "hue_bins")


def auto_mask(img: Image.Image, bg_tol: float = 0.10, min_part: float = 0.02) -> np.ndarray:
    """Character mask on a light page: not near-white, small islands (text) removed."""
    from scipy.ndimage import binary_closing, binary_fill_holes, label
    a = np.asarray(img.convert("RGB"), np.float32) / 255
    near_white = (a.min(-1) > 1 - bg_tol) & (a.max(-1) - a.min(-1) < 0.08)
    m = binary_fill_holes(binary_closing(~near_white, iterations=2))
    lab, n = label(m)
    if n == 0:
        return m
    sizes = np.bincount(lab.ravel())[1:]
    keep = np.nonzero(sizes >= max(sizes.max() * min_part, 50))[0] + 1
    return np.isin(lab, keep)


def measure(img: Image.Image, mask: np.ndarray | None = None, norm_height: int = 400) -> dict[str, float]:
    import colorsys  # noqa: F401  (documentation: HSV as in colorsys)
    from scipy.ndimage import sobel
    img = img.convert("RGB")
    if mask is None:
        mask = auto_mask(img)
    ys, xs = np.nonzero(mask)
    if len(xs) < 100:
        raise ValueError("mask too small to measure")
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    crop = img.crop(box)
    mcrop = Image.fromarray(mask[box[1]:box[3], box[0]:box[2]].astype(np.uint8) * 255)
    s = norm_height / crop.height
    size = (max(8, round(crop.width * s)), norm_height)
    crop = crop.resize(size, Image.LANCZOS)
    m = np.asarray(mcrop.resize(size, Image.NEAREST)) > 127
    a = np.asarray(crop, np.float32) / 255
    mx, mn = a.max(-1), a.min(-1)
    sat = np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    gx, gy = sobel(lum, 1), sobel(lum, 0)
    grad = np.hypot(gx, gy)
    inside = m
    L = lum[inside]
    dark = inside & (lum < 0.22)
    soft = inside & (lum >= 0.22) & (grad < 0.6)
    # hue spread: count 24 hue bins holding >= 2 % of the saturated pixels
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hue = (np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) + 360) % 360
    hs = hue[inside & (sat > 0.25)]
    bins = np.bincount((hs // 15).astype(int), minlength=24) if len(hs) else np.zeros(24)
    return {
        "sat_mean": float(sat[inside].mean()),
        "sat_p90": float(np.percentile(sat[inside], 90)),
        "lum_p3": float(np.percentile(L, 3)),
        "lum_p97": float(np.percentile(L, 97)),
        "lum_std": float(L.std()),
        "dark_frac": float(dark.sum() / inside.sum()),
        "dark_sat": float(sat[dark].mean()) if dark.any() else 0.0,
        "soft_grad": float(np.median(grad[soft])) if soft.any() else 0.0,
        "edge_frac": float((grad[inside] > 0.6).mean()),
        "hi_frac": float((L > 0.9).mean()),
        "hue_bins": float((bins >= 0.02 * max(1, len(hs))).sum()),
    }


def reference_stats(rows: Sequence[dict[str, float]]) -> dict[str, dict[str, float]]:
    out = {}
    for k in METRICS:
        v = np.array([r[k] for r in rows], float)
        out[k] = {"min": float(v.min()), "p25": float(np.percentile(v, 25)), "median": float(np.median(v)),
                  "p75": float(np.percentile(v, 75)), "max": float(v.max())}
    return out


def compare(sample: dict[str, float], ref: dict[str, dict[str, float]], strict: bool = True) -> dict[str, Any]:
    """Pass a metric when it lies inside the reference interquartile band
    (strict, the default: the middle half of the reference art), or that
    band widened by 25 % of the full reference range (strict=False)."""
    rows, fails = {}, []
    for k in METRICS:
        r = ref[k]
        span = max(r["max"] - r["min"], 1e-6)
        pad = 0.0 if strict else 0.25 * span
        lo, hi = r["p25"] - pad, r["p75"] + pad
        v = sample[k]
        ok = lo <= v <= hi
        rows[k] = {"value": round(v, 4), "band": [round(lo, 4), round(hi, 4)], "median": round(r["median"], 4),
                   "ok": bool(ok), "gap": round(0.0 if ok else (lo - v if v < lo else v - hi) / span, 3)}
        if not ok:
            fails.append(k)
    return {"ok": not fails, "passed": len(METRICS) - len(fails), "total": len(METRICS), "fails": fails, "metrics": rows}


def build_reference(paths: Sequence[Path]) -> dict[str, Any]:
    rows = [measure(Image.open(p)) for p in paths]
    return {"count": len(rows), "stats": reference_stats(rows)}


if __name__ == "__main__":  # pragma: no cover
    import sys
    print(json.dumps(build_reference([Path(p) for p in sys.argv[1:]]), indent=2))
