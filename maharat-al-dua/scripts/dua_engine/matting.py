"""Scale-Aligned Temporal Matting + structural background isolation.

1. Every frame where the element is visible and opaque is warped back into the element's own
   reference geometry on a 2x grid (the zoom / drift becomes zero for the element, while the
   footage behind it keeps moving). Sub-pixel shifts between frames give real extra detail on the
   2x grid (multi-frame super-resolution), not just interpolation.
2. Per pixel: an opaque overlay pixel is constant over all observations; footage is not.
   a_raw = 1 - (robust spread - noise) / (local footage spread - noise).
3. Structure: the element's colours are clustered (fill, outline, extra inks). Pieces of fill that are
   not walled in by the element's own outline, pieces of outline not touching any fill, and isolated
   specks without temporal evidence are footage leaks and are removed (white petal behind a hamza,
   gold highlights near a gold word).
Output: clean layer masks on the 2x grid + palette + per-pixel colour, ready for font match / vector.
"""
from __future__ import annotations

import cv2
import numpy as np

NOISE = 7.0  # codec noise floor (0..255 colour distance)


def warp_to_grid(frame, M_ref_to_frame, box, k=2):
    """Sample `frame` on a k-times grid over `box` (reference coords)."""
    x0, y0, x1, y1 = box
    gw, gh = (x1 - x0) * k, (y1 - y0) * k
    G = np.array([[1.0 / k, 0, x0 + 0.5 / k - 0.5], [0, 1.0 / k, y0 + 0.5 / k - 0.5], [0, 0, 1]])
    A = (np.vstack([np.asarray(M_ref_to_frame, np.float64), [0, 0, 1]]) @ G)[:2]
    return cv2.warpAffine(frame, A, (gw, gh), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                          borderMode=cv2.BORDER_REFLECT)


def select_motion_frames(track, tier_a, max_n=24, op_min=0.85):
    """Tier B: frames where the element moved relative to the screen (zoom phases, slides, spins).
    Warped back to the reference geometry, the footage behind it is displaced a lot, so these frames
    only vote on 'is this pixel footage?', never on the element's colour."""
    ks = []
    for k, v in sorted(track.items()):
        if not v["visible"] or v["opacity"] < op_min or not (0.3 <= v["s"] <= 3.0):
            continue
        moved = abs(v["s"] - 1) > 0.04 or np.hypot(v["tx"], v["ty"]) > 4 or abs(v["rot"]) > 0.03
        if moved:
            ks.append(k)
    if len(ks) > max_n:
        ks = [ks[i] for i in np.linspace(0, len(ks) - 1, max_n).astype(int)]
    return ks


def select_frames(track, max_n=40, s_lo=0.93, s_hi=1.35, op_min=0.92):
    """Opaque, near-reference-scale, non-blurred frames, spread to maximise background diversity."""
    ks = sorted(k for k, v in track.items() if v["visible"] and v["opacity"] >= op_min and s_lo <= v["s"] <= s_hi)
    if not ks:
        return []
    good = []
    for k in ks:
        p, n = track.get(k - 1), track.get(k + 1)
        ds = max(abs(track[k]["s"] - (p or track[k])["s"]), abs(track[k]["s"] - (n or track[k])["s"]))
        if ds < 0.03:
            good.append(k)
    good = good or ks
    if len(good) <= max_n:
        return good
    # greedy farthest-point sampling in (time, scale, shift) space
    feats = np.array([[k / 30.0, track[k]["s"] * 20, track[k]["tx"] / 4, track[k]["ty"] / 4] for k in good])
    chosen = [0]
    d = np.linalg.norm(feats - feats[0], axis=1)
    while len(chosen) < max_n:
        i = int(np.argmax(d))
        chosen.append(i)
        d = np.minimum(d, np.linalg.norm(feats - feats[i], axis=1))
    return sorted(good[i] for i in chosen)


def _lab(img):
    return cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)


def _norm_conv(val, w, sigma):
    num = cv2.GaussianBlur(val * w, (0, 0), sigma)
    den = cv2.GaussianBlur(w.astype(np.float32), (0, 0), sigma)
    return num / np.maximum(den, 1e-4), den


def _predict_at_scale(med, s):
    """What the element looks like on the grid when it was seen at scale s (s<1: lost detail)."""
    if s >= 0.97:
        return med
    sig = 0.9 * np.sqrt(max(1e-6, (1.0 / s) ** 2 - 1.0)) * 2.0
    return cv2.GaussianBlur(med, (0, 0), sig)


def temporal_alpha(obs, obs_b=None, scales_b=None):
    """obs: (N,h,w,3) float32 tier-A observations; obs_b: tier-B (motion) observations with their scales.
    Returns med, spread q, local footage spread S, a_raw, evidence."""
    med = np.median(obs, axis=0)
    dev = np.linalg.norm(obs - med[None], axis=3)
    n = len(obs)
    q = np.percentile(dev, 80, axis=0) if n >= 5 else dev.max(axis=0)
    if obs_b is not None and len(obs_b) >= 3:
        devb = []
        # compared at a coarser scale: a static photo behind the text is a large-area effect, while thin
        # outlines seen at small scale are hard to predict exactly; the coarse vote keeps them intact
        for o, s in zip(obs_b, scales_b):
            pred = cv2.GaussianBlur(_predict_at_scale(med, s), (0, 0), 2.0)
            ob = cv2.GaussianBlur(o, (0, 0), 2.0)
            g = cv2.dilate(pred, np.ones((5, 5), np.uint8)) - cv2.erode(pred, np.ones((5, 5), np.uint8))
            slack = 0.5 * np.linalg.norm(g, axis=2) + NOISE
            devb.append(np.maximum(0, np.linalg.norm(ob - pred, axis=2) - slack))
        qb = np.percentile(np.stack(devb), 60, axis=0)
        # the coarse vote is pulled back 2 px from its edges so it never eats thin outlines next to it
        veto = cv2.erode((qb > 3 * NOISE).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        qb = np.where(veto, qb, 0)
        q = np.maximum(q, qb)
    h, w = q.shape
    sig = max(6.0, 0.04 * max(h, w))
    bg_sure = q > 4 * NOISE
    if bg_sure.sum() < 50:
        S = np.full_like(q, max(3 * NOISE, float(np.percentile(q, 95))))
    else:
        S, den = _norm_conv(q, bg_sure.astype(np.float32), sig)
        S[den < 1e-3] = float(np.median(q[bg_sure]))
    S = np.maximum(S, 2 * NOISE)
    a_raw = 1.0 - np.clip((q - NOISE) / (S - NOISE), 0, 1)
    evidence = np.clip((S - 2 * NOISE) / (6 * NOISE), 0, 1)  # 0 = static footage here, 1 = strong motion
    return med, q, S, a_raw, evidence


def _kmeans_palette(lab_px, kmax=4, tol=11.0):
    if len(lab_px) < 8:
        return np.array([lab_px.mean(0)]) if len(lab_px) else np.zeros((1, 3), np.float32)
    data = lab_px.astype(np.float32)
    if len(data) > 60000:
        data = data[np.random.default_rng(0).choice(len(data), 60000, replace=False)]
    best = None
    for k in range(1, kmax + 1):
        crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_MAX_ITER, 50, 0.2)
        _, lab, cen = cv2.kmeans(data, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
        err = np.linalg.norm(data - cen[lab.ravel()], axis=1)
        best = cen
        if np.percentile(err, 75) < tol:
            break
    # drop tiny clusters
    d = np.linalg.norm(data[:, None, :] - best[None], axis=2)
    cnt = np.bincount(d.argmin(1), minlength=len(best))
    return best[cnt > 0.01 * len(data)]


def _components(mask, conn=8):
    n, lbl, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=conn)
    return n, lbl, st


def structural_clean(med, a_raw, evidence, k=2, outline_hint=None, prior=None):
    """Turn the temporal estimate into clean layers. Returns dict with masks and palette."""
    h, w = a_raw.shape
    lab = _lab(med)
    strong = (a_raw > 0.85) & (evidence > 0.5)
    cand = a_raw > 0.6
    # palette only from 'core' pixels (uniform 3x3 neighbourhood): codec/AA edge mixtures excluded
    loc = cv2.dilate(lab, np.ones((3, 3), np.uint8)) - cv2.erode(lab, np.ones((3, 3), np.uint8))
    core = np.linalg.norm(loc, axis=2) < 18
    sample = lab[strong & core] if (strong & core).sum() > 200 else (lab[strong] if strong.sum() > 200 else lab[cand])
    pal = _kmeans_palette(sample, kmax=5, tol=9.0)
    tol = 22.0

    def assign(p):
        dist = np.linalg.norm(lab[..., None, :] - p[None, None], axis=3)
        return dist.argmin(2), dist.min(2)

    lid, dmin = assign(pal)
    # main ink = the brightest cluster holding a real share of the confident pixels
    basis = strong if strong.sum() > 200 else cand
    cnt = np.array([((lid == i) & basis).sum() for i in range(len(pal))], np.float64)
    share = cnt / max(1.0, cnt.sum())
    big = [i for i in range(len(pal)) if share[i] >= 0.03] or [int(np.argmax(cnt))]
    fill_id = max(big, key=lambda i: pal[i, 0] + 0.5 * np.hypot(pal[i, 1] - 128, pal[i, 2] - 128))
    fillm = cand & (lid == fill_id) & (dmin < tol)
    # outline = a consistent darker colour in the 1-2 px ring around the main ink
    outline_id = None
    k5 = np.ones((5, 5), np.uint8)
    # judged per piece (letters, dots, a footage patch...): a big white petal must not outvote the letters
    n_c, lbl_c, st_c, _ = cv2.connectedComponentsWithStats(fillm.astype(np.uint8), connectivity=8)
    ring_px, votes, total = [], 0, 0
    for c in range(1, n_c):
        if st_c[c, cv2.CC_STAT_AREA] < 6 * k:
            continue
        x, y, ww, hh = st_c[c, :4]
        x0, y0, x1, y1 = max(0, x - 3), max(0, y - 3), min(w, x + ww + 3), min(h, y + hh + 3)
        comp = lbl_c[y0:y1, x0:x1] == c
        # ring 2 px out from the ink (the first pixel is anti-aliasing / codec mush)
        halo = cv2.dilate(comp.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool) & \
            ~cv2.dilate(comp.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~fillm[y0:y1, x0:x1]
        if halo.sum() < 4:
            continue
        hl = lab[y0:y1, x0:x1][halo]
        total += 1
        p35 = np.percentile(hl[:, 0], 35)
        if p35 < pal[fill_id, 0] - 80:
            dark = hl[hl[:, 0] <= p35 + 20]
            if np.median(np.linalg.norm(dark - np.median(dark, 0), axis=1)) < 25:
                votes += 1
                ring_px.append(dark)
    if total and (votes / total >= 0.5 or (outline_hint is True and votes)):
        rl = np.median(np.concatenate(ring_px), axis=0)
        d = np.linalg.norm(pal - rl, axis=1)
        j = int(np.argmin(d))
        if d[j] < 15:
            pal[j] = rl
            outline_id = j
        else:
            pal = np.vstack([pal, rl[None]])
            outline_id = len(pal) - 1
        lid, dmin = assign(pal)
    fg = cand & (dmin < tol)
    if outline_id is not None:
        Lo = pal[outline_id, 0]
        inner_ids = [i for i in range(len(pal)) if pal[i, 0] - Lo > 55]
        # mid-tone clusters (footage that slipped in) are not part of an outlined element
        fg = fg & (np.isin(lid, inner_ids) | (lid == outline_id))
    report = {"palette_lab": pal.round(2).tolist(), "outline": outline_id is not None}

    if outline_id is not None:
        om = (fg & (lid == outline_id)).astype(np.uint8)
        Lfill, Lo_ = pal[fill_id, 0], pal[outline_id, 0]
        ab_f = pal[fill_id, 1:]
        # fill-like = brighter than the fill/outline midpoint with the fill's hue; thin strokes whose peak
        # was softened by the codec stay in (they are not in the strict palette cluster)
        fill_like = cand & (lab[..., 0] > (Lfill + Lo_) / 2) & (np.linalg.norm(lab[..., 1:] - ab_f, axis=2) < 30)
        im = ((fg & (lid != outline_id)) | fill_like).astype(np.uint8)
        # outline thickness from the inner boundary
        dt_in = cv2.distanceTransform(1 - im, cv2.DIST_L2, 3)
        wv = dt_in[om > 0]
        w_est = float(np.percentile(wv[wv > 0], 90)) if (wv > 0).sum() > 10 else 3.0 * k
        om &= (dt_in <= max(2.0, w_est * 1.5)).astype(np.uint8)
        # wall = outline closed by 1px; outside = flood from the border through non-wall
        wall = cv2.dilate(om, np.ones((3, 3), np.uint8))
        ff = np.pad(1 - wall, 1, constant_values=1).astype(np.uint8)
        mask_ff = np.zeros((h + 4, w + 4), np.uint8)
        cv2.floodFill(ff, mask_ff, (0, 0), 2)
        enclosed = (ff[1:-1, 1:-1] != 2)
        # secondary inks only count where the outline walls them in (a footage tone that slipped
        # into the palette touches the outline from OUTSIDE and is reachable from the border)
        im = (im.astype(bool) & (fill_like | (lid == fill_id) | enclosed)).astype(np.uint8)
        n, lbl, st = _components(im)
        keep = np.zeros_like(im)
        dropped = 0
        om_d = cv2.dilate(om, np.ones((3, 3), np.uint8)) > 0
        dt_o = cv2.distanceTransform((~om_d).astype(np.uint8), cv2.DIST_L2, 3)  # distance to the outline
        ratios = {}
        for c in range(1, n):
            comp = lbl == c
            c8 = comp.astype(np.uint8)
            # ring 1-3 px out (skips the anti-aliasing pixel): must be the element's own outline
            border = (cv2.dilate(c8, np.ones((7, 7), np.uint8)) > 0) & ~(cv2.dilate(c8, np.ones((3, 3), np.uint8)) > 0) & ~(im > 0)
            ratios[c] = float((border & om_d).sum()) / max(1, border.sum())
        # the deepest a real stroke gets from its own outline (half stroke width), from fully walled pieces
        wl = np.isin(lbl, [c for c, r in ratios.items() if r >= 0.9])
        reach = float(np.percentile(dt_o[wl], 99)) * 1.25 + 1.0 if wl.sum() > 50 else 1e9
        for c in range(1, n):
            comp = lbl == c
            ratio = ratios[c]
            # a thin sliver hugging the outline from OUTSIDE (bright footage / misregistered edge):
            # mostly outside the wall and no thicker than 2 px -> not ink
            if (comp & enclosed).sum() < 0.3 * comp.sum():
                thick = cv2.distanceTransform(np.pad(comp, 1).astype(np.uint8), cv2.DIST_L2, 3).max()
                if thick <= 2.0:
                    dropped += int(comp.sum())
                    continue
            if ratio >= 0.7:
                part = comp.copy()
            elif ratio >= 0.25:
                part = comp & enclosed
            else:
                dropped += int(comp.sum())
                continue
            if ratio < 0.97:
                # a petal glued to a letter through an outline gap: outside the wall AND deeper than any
                # real stroke -> cut it, plus its unwalled rim
                bad = part & ~enclosed & (dt_o > reach)
                if bad.any():
                    # only regions far deeper than any stroke count (a petal), never a bold letter body
                    n3, l3, _ = _components(bad)
                    deep = np.zeros_like(bad)
                    for j in range(1, n3):
                        blob = l3 == j
                        if dt_o[blob].max() > 2.0 * reach:
                            deep |= blob
                    bad = deep
                if bad.any():
                    grown = cv2.dilate(bad.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & ~enclosed
                    for _ in range(int(reach) + 1):
                        grown = cv2.dilate(grown.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & part & ~enclosed & ~om_d
                        grown |= bad
                    part &= ~grown
            keep[part] = 1
            dropped += int(comp.sum() - part.sum())
        # outline pieces must touch kept fill
        n2, lbl2, _ = _components(om)
        near = cv2.dilate(keep, np.ones((5, 5), np.uint8)) > 0
        okeep = np.zeros_like(om)
        for c in range(1, n2):
            comp = lbl2 == c
            if (comp & near).any():
                okeep[comp] = 1
            else:
                dropped += int(comp.sum())
        Lf, Lo = pal[[i for i in range(len(pal)) if i != outline_id]][:, 0].max(), pal[outline_id, 0]
        # sub-pixel fill coverage: between the fill and its own outline the pixel is a plain mix of the two
        region = cv2.dilate(keep, np.ones((3, 3), np.uint8)) > 0
        # local peak normalisation: a thin stroke softened by the codec still reaches full coverage
        Lpk = np.maximum(cv2.dilate(lab[..., 0], np.ones((5, 5), np.uint8)), Lo + 60)
        Lpk = np.minimum(Lpk, Lf)
        cov = np.clip((lab[..., 0] - Lo) / np.maximum(1.0, Lpk - Lo), 0, 1) * region
        inner = cov > 0.5
        outer = (okeep.astype(bool) | inner)
        for _ in range(2):
            outer |= cv2.morphologyEx(outer.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)
        # fill tiny holes between outline and fill (codec mush)
        outer = cv2.morphologyEx(outer.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool) | outer
        report.update({"outline_px_2x": round(w_est, 2), "leak_px_removed": dropped})
    else:
        # no outline: keep components with temporal evidence or attached to the main body. Where the
        # footage gave no evidence (static behind the element), the robust tracking mask is the prior.
        if prior is not None:
            pr = cv2.dilate(prior.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8)) > 0
            fg = fg & (pr | (evidence > 0.5))
            # stay with the element's own hue family (gold stays gold)
            if fg.sum() > 50:
                ab = np.median(lab[fg & pr][:, 1:], axis=0) if (fg & pr).sum() > 20 else None
                if ab is not None and np.hypot(ab[0] - 128, ab[1] - 128) > 20:
                    fg &= np.linalg.norm(lab[..., 1:] - ab, axis=2) < 35
        m = fg.astype(np.uint8)
        n, lbl, st = _components(m)
        areas = st[1:, cv2.CC_STAT_AREA] if n > 1 else np.array([])
        main = areas.max() if len(areas) else 0
        keep = np.zeros_like(m)
        dropped = 0
        for c in range(1, n):
            comp = lbl == c
            ev = float(np.median(evidence[comp]))
            area = st[c, cv2.CC_STAT_AREA]
            body_near = area >= 0.02 * main
            if (ev > 0.45 and area >= 4 * k * k) or (body_near and area >= 30 * k * k):
                keep[comp] = 1
            else:
                dropped += int(area)
        cov = a_raw * (cv2.dilate(keep, np.ones((3, 3), np.uint8)) > 0)
        inner = cov > 0.5
        outer = inner.copy()
        report.update({"outline_px_2x": 0.0, "leak_px_removed": dropped})

    # per-layer colour masks inside the kept region (for multi-ink elements)
    layers = []
    for i in range(len(pal)):
        if i == outline_id:
            continue
        mm = inner & (lid == i)
        if mm.sum() > 4:
            layers.append({"lab": pal[i].round(2).tolist(), "bgr": _lab2bgr(pal[i]), "px": int(mm.sum())})
    return {"inner": inner, "cov": cov.astype(np.float32), "outer": outer, "palette": pal, "outline_id": outline_id, "lid": lid,
            "layers": layers, "outline_bgr": None if outline_id is None else _lab2bgr(pal[outline_id]),
            "report": report}


def _lab2bgr(lab):
    px = np.array([[lab]], np.float32).clip(0, 255).astype(np.uint8)
    return [int(v) for v in cv2.cvtColor(px, cv2.COLOR_LAB2BGR)[0, 0]]


def fit_shadow(a_raw, outer, evidence, k=2, med=None):
    """Shadow = blurred, shifted copy of the outer silhouette, seen only outside it.
    Least-squares over a small grid. Returns dict or None."""
    outside = ~cv2.dilate(outer.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    near = cv2.dilate(outer.astype(np.uint8), np.ones((16 * k + 1,) * 2, np.uint8)).astype(bool) & outside
    trust = near & (evidence > 0.6)
    if trust.sum() < 200:
        return None
    y = a_raw[trust].copy()
    if med is not None:
        # a shadow darkens: constant pixels that are NOT dark are static footage, not shadow
        L = _lab(med)[..., 0][trust]
        y *= np.clip((170 - L) / 80.0, 0, 1)
    if y.mean() < 0.04:
        return None
    best = None
    base = outer.astype(np.float32)
    for sig in (1.0, 1.5, 2.0, 3.0, 4.0, 5.5, 7.0):
        bl = cv2.GaussianBlur(base, (0, 0), sig * k)
        for dy in range(-2, 7):
            for dx in range(-4, 5):
                Msh = np.float32([[1, 0, dx * k], [0, 1, dy * k]])
                x = cv2.warpAffine(bl, Msh, base.shape[::-1])[trust]
                den = float(x @ x)
                if den < 1e-6:
                    continue
                op = float(np.clip((x @ y) / den, 0, 0.95))
                err = float(np.mean((y - op * x) ** 2))
                if best is None or err < best[0]:
                    best = (err, sig, dx, dy, op)
    if best is None or best[4] < 0.06:
        return None
    err, sig, dx, dy, op = best
    return {"sigma_src_px": sig, "dx_src_px": dx, "dy_src_px": dy, "opacity": round(op, 3), "mse": round(err, 5)}


def fill_colour_model(med, inner):
    """Flat colour or vertical/horizontal linear gradient for the fill (whichever fits)."""
    ys, xs = np.nonzero(inner)
    if len(xs) < 10:
        return {"type": "flat", "bgr": [255, 255, 255]}
    er = cv2.erode(inner.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    if er.sum() > 30:
        ys, xs = np.nonzero(er)
    c = med[ys, xs].astype(np.float64)
    flat = c.mean(0)
    e0 = float(np.mean(np.linalg.norm(c - flat, axis=1)))
    best = {"type": "flat", "bgr": [int(round(v)) for v in flat], "err": round(e0, 2)}
    for axis, v in (("vertical", ys), ("horizontal", xs)):
        X = np.c_[np.ones(len(v)), (v - v.min()) / max(1, v.max() - v.min())]
        coef, *_ = np.linalg.lstsq(X, c, rcond=None)
        e = float(np.mean(np.linalg.norm(c - X @ coef, axis=1)))
        if e < 0.7 * best.get("err", e0) and e0 > 6:
            best = {"type": axis, "from_bgr": [int(round(x)) for x in coef[0]],
                    "to_bgr": [int(round(x)) for x in coef[0] + coef[1]], "err": round(e, 2),
                    "span": [int(v.min()), int(v.max())]}
    return best
