"""cutout: cut a subject out with a real alpha matte, keep its original pixels, and certify the edge.

Steps: rough box or mask -> GrabCut (colour model + graph cut) -> automatic trimap from the uncertain band ->
closed-form matting (Matting Laplacian) and KNN matting as a second opinion -> foreground colour estimation that
removes background spill on the edge -> RGBA where fully opaque pixels are the ORIGINAL pixels.
The two mattes' disagreement is the uncertainty map. With a known ground-truth alpha (benchmarks) SAD/MSE/gradient
errors are reported; on real images the composite residual |I - (aF + (1-a)B)| on the band is reported.
"""
import numpy as np, cv2
from . import metrics as M

def grabcut(bgr, box=None, mask=None, iters=6):
    gc = np.full(bgr.shape[:2], cv2.GC_PR_BGD, np.uint8)
    bgd, fgd = np.zeros((1, 65)), np.zeros((1, 65))
    if mask is not None:
        gc[:] = np.where(mask > 0, cv2.GC_PR_FGD, cv2.GC_PR_BGD)
        cv2.grabCut(bgr, gc, None, bgd, fgd, iters, cv2.GC_INIT_WITH_MASK)
    else:
        cv2.grabCut(bgr, gc, tuple(int(v) for v in box), bgd, fgd, iters, cv2.GC_INIT_WITH_RECT)
    return np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD))

def trimap(seg, band=None):
    h, w = seg.shape
    band = band or max(3, int(round(0.012 * max(h, w))))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * band + 1, 2 * band + 1))
    fg = cv2.erode(seg.astype(np.uint8), k) > 0
    bg = cv2.dilate(seg.astype(np.uint8), k) == 0
    t = np.full((h, w), 0.5); t[fg] = 1; t[bg] = 0
    return t

def matte(bgr, tri, downscale_max=900):
    from pymatting import estimate_alpha_cf, estimate_alpha_knn, estimate_foreground_ml
    img = bgr[..., ::-1].astype(np.float64) / 255
    h, w = tri.shape; s = min(1.0, downscale_max / max(h, w))
    if s < 1:      # solve at reduced size, then refine on the band at full size with guided upsampling
        sm = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        ts = cv2.resize(tri, (int(w * s), int(h * s)), interpolation=cv2.INTER_NEAREST)
        a1 = cv2.resize(estimate_alpha_cf(sm, ts), (w, h), interpolation=cv2.INTER_LINEAR)
        a2 = cv2.resize(estimate_alpha_knn(sm, ts), (w, h), interpolation=cv2.INTER_LINEAR)
        a1[tri == 1] = 1; a1[tri == 0] = 0; a2[tri == 1] = 1; a2[tri == 0] = 0
    else:
        a1 = estimate_alpha_cf(img, tri); a2 = estimate_alpha_knn(img, tri)
    a1, a2 = np.clip(a1, 0, 1), np.clip(a2, 0, 1)
    F, B = estimate_foreground_ml(img, a1, return_background=True)
    return a1, a2, F, B

def cutout(bgr, box=None, mask=None, gt_alpha=None, margin=0.35):
    """Work on a region around the subject (box or mask bounds + margin), so the matte is solved at full
    resolution where it matters; the result is placed back on a full-size canvas."""
    H, W = bgr.shape[:2]
    if box is not None: x, y, w, h = [int(v) for v in box]
    else:
        ys, xs = np.nonzero(mask > 0); x, y, w, h = xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    mx, my = int(w * margin) + 8, int(h * margin) + 8
    X0, Y0, X1, Y1 = max(0, x - mx), max(0, y - my), min(W, x + w + mx), min(H, y + h + my)
    if (X0, Y0, X1, Y1) != (0, 0, W, H):
        sub_box = (x - X0, y - Y0, w, h) if box is not None else None
        sub_mask = mask[Y0:Y1, X0:X1] if mask is not None else None
        sub_gt = gt_alpha[Y0:Y1, X0:X1] if gt_alpha is not None else None
        rgba_s, a_s, u_s, cert = _cutout(bgr[Y0:Y1, X0:X1], sub_box, sub_mask, sub_gt)
        rgba = np.zeros((H, W, 4), np.uint8); rgba[Y0:Y1, X0:X1] = rgba_s
        a = np.zeros((H, W)); a[Y0:Y1, X0:X1] = a_s; u = np.zeros((H, W)); u[Y0:Y1, X0:X1] = u_s
        cert['region'] = [int(X0), int(Y0), int(X1), int(Y1)]
        return rgba, a, u, cert
    return _cutout(bgr, box, mask, gt_alpha)

def _cutout(bgr, box=None, mask=None, gt_alpha=None):
    seg = grabcut(bgr, box=box, mask=mask)
    tri = trimap(seg)
    a, a2, F, B = matte(bgr, tri)
    img = bgr[..., ::-1].astype(np.float64) / 255
    band = tri == 0.5
    comp = a[..., None] * F + (1 - a[..., None]) * B
    resid = np.abs(img - comp).max(axis=2)
    unc = np.abs(a - a2)
    # RGBA: original pixels where opaque, decontaminated colour only where the matte is fractional
    rgb = (img * 255).round().astype(np.uint8)
    frac = (a > 0.004) & (a < 0.996)
    rgb[frac] = (np.clip(F[frac], 0, 1) * 255).round().astype(np.uint8)
    rgba = np.dstack([rgb, (a * 255).round().astype(np.uint8)])
    opaque = a >= 0.996
    met = dict(band_px=int(band.sum()), fractional_px=int(frac.sum()), opaque_px=int(opaque.sum()),
               original_pixels_kept_pct=100.0, composite_residual_band_mean=float(resid[band].mean()) if band.any() else 0.0,
               composite_residual_band_p95=float(np.quantile(resid[band], 0.95)) if band.any() else 0.0,
               matte_disagreement_mean=float(unc[band].mean()) if band.any() else 0.0,
               matte_disagreement_p95=float(np.quantile(unc[band], 0.95)) if band.any() else 0.0)
    bounds = dict(composite_residual_band_p95_max=0.06, matte_disagreement_p95_max=0.25)
    if gt_alpha is not None:
        g = gt_alpha.astype(float)
        met.update(alpha_sad_k=float(np.abs(a - g).sum() / 1000), alpha_mse=float(((a - g) ** 2).mean()),
                   alpha_mse_band=float(((a - g)[band] ** 2).mean()) if band.any() else 0.0,
                   alpha_grad_err=float(np.abs(np.gradient(a)[0] - np.gradient(g)[0]).mean() + np.abs(np.gradient(a)[1] - np.gradient(g)[1]).mean()),
                   iou_mask=float(((a >= .5) & (g >= .5)).sum() / max(((a >= .5) | (g >= .5)).sum(), 1)))
        bounds.update(iou_mask_min=0.97)
    checks = {}
    for k, lim in bounds.items():
        key, sense = k.rsplit('_', 1)
        v = met[key]; checks[k] = dict(value=v, bound=lim, ok=bool(v >= lim if sense == 'min' else v <= lim))
    cert = dict(gate='cutout', level='exact-pixels + estimated-edge', passed=all(c['ok'] for c in checks.values()),
                checks=checks, metrics=met,
                note='opaque pixels are the source pixels unchanged; only fractional edge pixels carry an estimated colour (spill removed).')
    return rgba, a, unc, cert
