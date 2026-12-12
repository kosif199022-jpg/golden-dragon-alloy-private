"""Shape, alpha and image metrics, robust statistics and the error certificate."""
import json, numpy as np
from scipy import ndimage

def robust(v):
    """Median, MAD, quartiles, trimmed range and a confidence word for a sample."""
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    if v.size == 0: return dict(n=0, confidence='none')
    med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
    tol = 3 * mad if mad > 0 else 0.05 * abs(med) + 1e-9      # MAD of 0: most values equal the median
    keep = v[np.abs(v - med) <= tol]
    q1, q3 = np.percentile(keep, [25, 75])
    conf = 'high' if keep.size >= 50 and mad / max(abs(med), 1e-9) < 0.25 else 'medium' if keep.size >= 15 else 'low'
    return dict(n=int(v.size), inliers=int(keep.size), median=med, mad=mad, q1=float(q1), q3=float(q3),
                lo=float(keep.min()), hi=float(keep.max()), confidence=conf)

def sdf(mask):
    mask = mask.astype(bool)
    return (ndimage.distance_transform_edt(mask) - ndimage.distance_transform_edt(~mask)).astype(np.float32)

def _edge(m): return m & ~ndimage.binary_erosion(m)

def topology(mask):
    mask = mask.astype(bool)
    _, comps = ndimage.label(mask, structure=np.ones((3, 3)))
    bg, nb = ndimage.label(~mask)
    border = set(np.unique(np.r_[bg[0], bg[-1], bg[:, 0], bg[:, -1]])) - {0}
    holes = len(set(range(1, nb + 1)) - border)
    return dict(components=int(comps), holes=int(holes), euler=int(comps - holes))

def shape(ref_cov, cand_cov, ref_baseline=None, cand_baseline=None):
    ref, cand = ref_cov >= 0.5, cand_cov >= 0.5
    inter, union = (ref & cand).sum(), (ref | cand).sum()
    rb, cb = _edge(ref), _edge(cand)
    if rb.any() and cb.any():
        d = np.r_[ndimage.distance_transform_edt(~cb)[rb], ndimage.distance_transform_edt(~rb)[cb]]
    else:
        d = np.array([np.inf])
    band = np.abs(sdf(ref)) <= 3
    sdf_err = float(np.mean(np.abs(sdf(ref)[band] - sdf(cand)[band]))) if band.any() else 0.0
    out = dict(iou=float(inter / union) if union else 1.0,
               dice=float(2 * inter / (ref.sum() + cand.sum())) if ref.sum() + cand.sum() else 1.0,
               chamfer_px=float(d.mean()), hausdorff95_px=float(np.quantile(d, 0.95)), hausdorff_max_px=float(d.max()),
               sdf_band_err_px=sdf_err, coverage_mae=float(np.mean(np.abs(ref_cov - cand_cov))),
               topology_ref=topology(ref), topology_cand=topology(cand))
    out['topology_match'] = out['topology_ref'] == out['topology_cand']
    if ref_baseline is not None and cand_baseline is not None:
        out['baseline_err_px'] = float(abs(ref_baseline - cand_baseline))
    return out

def psnr(a, b, mask=None):
    a, b = a.astype(float), b.astype(float)
    e = (a - b) ** 2
    if mask is not None: e = e[mask.astype(bool)]
    m = float(e.mean()) if e.size else 0.0
    return 99.0 if m == 0 else float(10 * np.log10(255 ** 2 / m))

def delta_e(a_bgr, b_bgr, mask=None):
    import cv2
    la = cv2.cvtColor(a_bgr, cv2.COLOR_BGR2LAB).astype(float); lb = cv2.cvtColor(b_bgr, cv2.COLOR_BGR2LAB).astype(float)
    la[..., 0] *= 100 / 255; lb[..., 0] *= 100 / 255
    d = np.linalg.norm(la - lb, axis=2)
    if mask is not None: d = d[mask.astype(bool)]
    return dict(mean=float(d.mean()) if d.size else 0.0, p95=float(np.quantile(d, 0.95)) if d.size else 0.0)

# agreed acceptance bounds at the working size (owner advice 2026-12-12; tune to sample quality)
BOUNDS = dict(iou_min=0.98, hausdorff95_max_px=2.0, baseline_max_px=0.5)

def certificate(kind, level, metrics, bounds, extra=None, path=None):
    checks = {}
    for k, lim in bounds.items():
        name, sense = k.rsplit('_', 1)[0], k.rsplit('_', 1)[1]
        key = {'iou': 'iou', 'hausdorff95_max': 'hausdorff95_px', 'baseline_max': 'baseline_err_px', 'hausdorff95': 'hausdorff95_px', 'baseline': 'baseline_err_px'}.get(name, name)
        v = metrics.get(key)
        if v is None: continue
        ok = v >= lim if sense == 'min' else v <= lim
        checks[k] = dict(value=v, bound=lim, ok=bool(ok))
    cert = dict(gate=kind, level=level, passed=all(c['ok'] for c in checks.values()) if checks else None,
                checks=checks, metrics=metrics, **(extra or {}))
    if path:
        json.dump(cert, open(path, 'w'), ensure_ascii=False, indent=1, default=float)
    return cert
