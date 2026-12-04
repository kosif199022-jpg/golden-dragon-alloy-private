"""Frame-by-frame tracking of one overlay element (zoom / slide / spin / fade), fully automatic.

The element's reference appearance (gray, at its reference frame) is aligned to every frame with
ECC restricted to the element's own pixels, so the footage behind it does not pull the fit.
Result per frame: similarity (scale, rotation, tx, ty) mapping REFERENCE coords -> frame coords,
an opacity estimate and an ECC confidence.
"""
from __future__ import annotations

import cv2
import numpy as np

from .common import affine_to_sim, sim_matrix

CRIT = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 80, 1e-6)


def _roi_for(M, box, W, H, pad):
    pts = np.array([[box[0], box[1]], [box[2], box[1]], [box[0], box[3]], [box[2], box[3]]], np.float64)
    q = pts @ M[:, :2].T + M[:, 2]
    x0, y0 = q.min(0) - pad
    x1, y1 = q.max(0) + pad
    x0, y0 = int(max(0, np.floor(x0))), int(max(0, np.floor(y0)))
    x1, y1 = int(min(W, np.ceil(x1))), int(min(H, np.ceil(y1)))
    return x0, y0, x1, y1


def _reacquire(frame, ref, m8, M, box, W, H, search=110):
    s, rot, _, _ = affine_to_sim(M)
    x0, y0, x1, y1 = [int(v) for v in box]
    tpl = ref[y0:y1, x0:x1]
    msk = m8[y0:y1, x0:x1]
    if abs(s - 1) > 0.02:
        tpl = cv2.resize(tpl, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        msk = cv2.resize(msk, (tpl.shape[1], tpl.shape[0]), interpolation=cv2.INTER_NEAREST)
    c = M[:, :2] @ np.array([(x0 + x1) / 2, (y0 + y1) / 2]) + M[:, 2]
    th, tw = tpl.shape
    sx0, sy0 = int(max(0, c[0] - tw / 2 - search)), int(max(0, c[1] - th / 2 - search))
    sx1, sy1 = int(min(W, c[0] + tw / 2 + search)), int(min(H, c[1] + th / 2 + search))
    win = frame[sy0:sy1, sx0:sx1].astype(np.float32)
    if win.shape[0] < th or win.shape[1] < tw or msk.sum() < 10:
        return None
    r = cv2.matchTemplate(win, tpl.astype(np.float32), cv2.TM_CCORR_NORMED, mask=(msk > 0).astype(np.float32))
    r = np.nan_to_num(r, nan=-1, posinf=-1, neginf=-1)
    _, mx, _, loc = cv2.minMaxLoc(r)
    if mx < 0.6:
        return None
    nc = np.array([sx0 + loc[0] + tw / 2, sy0 + loc[1] + th / 2])
    Mr = M.copy()
    Mr[:, 2] += nc - c
    return Mr


def contrast_opacity(frame_gray_aligned, inner, outer, ref_stats):
    """Opacity from the contrast between the element's inner (fill) and outer (outline / rim) pixels.
    Background under both is locally similar, so it cancels; fades scale the contrast linearly."""
    if inner.sum() < 8 or outer.sum() < 8:
        return 1.0
    c = float(frame_gray_aligned[inner].mean() - frame_gray_aligned[outer].mean())
    c0 = ref_stats
    if abs(c0) < 6:
        return 1.0
    return float(np.clip(c / c0, 0.0, 1.2))


def track(gray, ref_idx, ref_mask, t0, t1, inner=None, outer=None, min_cc=0.55, smooth=True, max_misses=8):
    """gray: (N,H,W) uint8 full-res frames. ref_mask: uint8 (H,W) element pixels at ref frame.
    Track over [t0, t1). Returns dict t -> {M (2x3 list), s, rot, tx, ty, cc, opacity, visible}."""
    N, H, W = gray.shape
    ys, xs = np.nonzero(ref_mask)
    if len(xs) < 10:
        return {}
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    bw, bh = box[2] - box[0], box[3] - box[1]
    ref = gray[ref_idx].astype(np.float32)
    m8 = (ref_mask > 0).astype(np.uint8) * 255
    ring_mode = inner is not None and outer is None
    if ring_mode:
        mm = (ref_mask > 0).astype(np.uint8)
        ring = (cv2.dilate(mm, np.ones((9, 9), np.uint8)) > 0) & ~(cv2.dilate(mm, np.ones((5, 5), np.uint8)) > 0)
        f_ref = float(ref[inner].mean()) if inner.sum() else 255.0
    if inner is None or outer is None:
        vals = ref[ref_mask > 0]
        thr = np.median(vals)
        inner = (ref_mask > 0) & (ref >= thr)
        outer = (ref_mask > 0) & (ref < thr)
    ref_c = float(ref[inner].mean() - ref[outer].mean()) if inner.sum() and outer.sum() else 0.0
    ys_b, xs_b = np.nonzero(ref_mask)
    by0, by1, bx0, bx1 = max(0, ys_b.min() - 8), ys_b.max() + 9, max(0, xs_b.min() - 8), xs_b.max() + 9
    ref_crop = ref[by0:by1, bx0:bx1]
    inn_c, out_c = inner[by0:by1, bx0:bx1], outer[by0:by1, bx0:bx1]
    cache_c = {}

    def ref_contrast(s):
        """Contrast the element would show at scale s with full opacity (small scale = blur, not fade)."""
        if s >= 0.97:
            return ref_c
        key = round(s, 2)
        if key not in cache_c:
            sig = 0.9 * np.sqrt(max(1e-6, (1.0 / s) ** 2 - 1.0))
            b = cv2.GaussianBlur(ref_crop, (0, 0), sig)
            cache_c[key] = float(b[inn_c].mean() - b[out_c].mean()) if inn_c.sum() and out_c.sum() else ref_c
        return cache_c[key]
    res = {ref_idx: {"M": np.eye(2, 3).tolist(), "s": 1.0, "rot": 0.0, "tx": 0.0, "ty": 0.0, "cc": 1.0,
                     "opacity": 1.0, "visible": True}}

    def run(direction):
        M = np.eye(2, 3)
        Mprev = np.eye(2, 3)
        misses = 0
        t = ref_idx + direction
        while t0 <= t < t1:
            # constant-velocity prediction in transform space (fast zooms / slides)
            if misses == 0:
                M3, P3 = np.vstack([M, [0, 0, 1]]), np.vstack([Mprev, [0, 0, 1]])
                pred = (M3 @ np.linalg.inv(P3) @ M3)[:2]
                sp, _, _, _ = affine_to_sim(pred)
                if 0.2 < sp < 8:
                    Mprev, M = M, pred
                else:
                    Mprev = M
            pad = int(max(24, 0.12 * max(bw, bh) * M[0, 0]))
            x0, y0, x1, y1 = _roi_for(M, box, W, H, pad)
            ok = (x1 - x0) >= 12 and (y1 - y0) >= 12
            cc = 0.0
            if ok:
                tmpl = gray[t, y0:y1, x0:x1].astype(np.float32)
                T = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]], np.float64)
                Winit = (np.linalg.inv(np.vstack([M, [0, 0, 1]])) @ T)[:2].astype(np.float32)
                try:
                    cc, Wr = cv2.findTransformECC(tmpl, ref, Winit.copy(), cv2.MOTION_AFFINE, CRIT, m8, 3)
                    Mn = (T @ np.linalg.inv(np.vstack([Wr.astype(np.float64), [0, 0, 1]])))[:2]
                    s, rot, _, _ = affine_to_sim(Mn)
                    if not (0.05 < s < 20) or abs(rot) > 1.6:
                        raise cv2.error("degenerate")
                except cv2.error:
                    ok = False
            if (not ok or cc < min_cc) and (x1 - x0) >= 12:
                # re-acquire: masked normalised cross-correlation over a wide window at the predicted scale,
                # then ECC again from there (fast slides / whips move more than ECC's capture range)
                Mr = _reacquire(gray[t], ref, m8, M, box, W, H)
                if Mr is not None:
                    x0, y0, x1, y1 = _roi_for(Mr, box, W, H, pad)
                    if (x1 - x0) >= 12 and (y1 - y0) >= 12:
                        tmpl = gray[t, y0:y1, x0:x1].astype(np.float32)
                        T = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]], np.float64)
                        Winit = (np.linalg.inv(np.vstack([Mr, [0, 0, 1]])) @ T)[:2].astype(np.float32)
                        try:
                            cc, Wr = cv2.findTransformECC(tmpl, ref, Winit.copy(), cv2.MOTION_AFFINE, CRIT, m8, 3)
                            Mn = (T @ np.linalg.inv(np.vstack([Wr.astype(np.float64), [0, 0, 1]])))[:2]
                            s_, rot_, _, _ = affine_to_sim(Mn)
                            ok = 0.05 < s_ < 20 and abs(rot_) < 1.6
                        except cv2.error:
                            ok = False
            if ok and cc >= min_cc:
                # project to a similarity (no shear) about the element centre
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                s, rot, _, _ = affine_to_sim(Mn)
                c = Mn[:, :2] @ np.array([cx, cy]) + Mn[:, 2]
                Ms = sim_matrix(s, c[0] - cx, c[1] - cy, rot, cx, cy)
                al = cv2.warpAffine(gray[t].astype(np.float32), Ms, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
                if ring_mode and ring.sum() > 8:
                    # no outline: fill vs the footage right around it (I = a F + (1-a) B)
                    b = float(al[ring].mean())
                    den = f_ref - b
                    op = float(np.clip((al[inner].mean() - b) / den, 0, 1.2)) if abs(den) > 12 else 1.0
                else:
                    op = contrast_opacity(al, inner, outer, ref_contrast(s))
                res[t] = {"M": Ms.tolist(), "s": float(s), "rot": float(rot), "tx": float(c[0] - cx),
                          "ty": float(c[1] - cy), "cc": float(cc), "opacity": op, "visible": op > 0.04}
                M = Ms
                misses = 0
            else:
                M = Mprev if misses == 0 else M  # undo the prediction
                res[t] = {"M": M.tolist(), "s": float(M[0, 0]), "rot": 0.0, "tx": 0.0, "ty": 0.0, "cc": float(cc),
                          "opacity": 0.0, "visible": False}
                misses += 1
                if misses >= max_misses:
                    for k in range(t + direction, t1 if direction > 0 else t0 - 1, direction):
                        res[k] = dict(res[t])
                    break
            t += direction

    run(+1)
    run(-1)
    if smooth:
        _smooth(res)
    return res


def _smooth(res, win=2):
    """Light temporal smoothing of opacity on visible runs (scale/shift stay exact: they come from ECC)."""
    ks = sorted(res)
    op = np.array([res[k]["opacity"] for k in ks])
    vis = np.array([res[k]["visible"] for k in ks])
    out = op.copy()
    for i in range(len(ks)):
        if not vis[i]:
            continue
        lo, hi = max(0, i - win), min(len(ks), i + win + 1)
        sel = vis[lo:hi]
        out[i] = np.median(op[lo:hi][sel])
    for i, k in enumerate(ks):
        o = float(out[i])
        res[k]["opacity"] = 1.0 if o > 0.94 else round(o, 4)


def refine_mask(gray, track_res, ref_idx, ref_mask, keep_q=0.6, max_frames=40):
    """Robust re-weighting: warp every tracked frame back to the reference and keep only mask pixels
    that stay put (median |residual| low). Footage pixels inside the first mask move -> dropped."""
    N, H, W = gray.shape
    ks = [k for k, v in sorted(track_res.items()) if v["visible"] and v["opacity"] > 0.9 and k != ref_idx]
    if len(ks) < 4:
        return ref_mask
    if len(ks) > max_frames:
        ks = [ks[i] for i in np.linspace(0, len(ks) - 1, max_frames).astype(int)]
    ys, xs = np.nonzero(ref_mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    ref = gray[ref_idx, y0:y1, x0:x1].astype(np.float32)
    res = []
    T = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]], np.float64)
    for k in ks:
        M = np.vstack([np.array(track_res[k]["M"], np.float64), [0, 0, 1]]) @ T
        al = cv2.warpAffine(gray[k].astype(np.float32), M[:2], (x1 - x0, y1 - y0),
                            flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        res.append(np.abs(al - ref))
    r = np.median(np.stack(res), axis=0)
    m = ref_mask[y0:y1, x0:x1] > 0
    thr = max(6.0, float(np.percentile(r[m], 100 * keep_q)) if m.sum() else 6.0)
    thr = min(thr, 14.0)
    keep = m & (r <= thr)
    out = np.zeros_like(ref_mask)
    out[y0:y1, x0:x1] = keep.astype(ref_mask.dtype)
    return out if out.sum() > 0.2 * m.sum() else ref_mask
