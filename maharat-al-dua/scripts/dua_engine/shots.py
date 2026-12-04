"""Shot boundaries, transition types and per-shot camera motion, measured frame by frame.

Transition kinds (what the renderer can replay):
  cut         hard cut at frame `at` (first frame of the new shot)
  dip_black   fade through black: `out0..out1` fades down, `in0..in1` fades up, `gain` = luma curve
  dip_white   flash: same as dip_black but towards white
  dissolve    linear mix from `a` to `b`, `alpha` = measured mix curve
  fx          fast motion/blur transition (zoom-blur, whip, spin): camera curve + `blur` curve
"""
from __future__ import annotations

import cv2
import numpy as np


def frame_signals(small):
    """small: (N,h,w,3) uint8. Returns diff, luma, hist-distance, sharpness arrays."""
    f = small.astype(np.float32)
    n = len(f)
    luma = f.mean(axis=(1, 2, 3))
    diff = np.zeros(n, np.float32)
    diff[1:] = np.abs(f[1:] - f[:-1]).mean(axis=(1, 2, 3)) / 255.0
    hd = np.zeros(n, np.float32)
    hists = []
    for fr in small:
        hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
        hists.append(cv2.normalize(h, None).flatten())
    for i in range(1, n):
        hd[i] = cv2.compareHist(hists[i - 1], hists[i], cv2.HISTCMP_BHATTACHARYYA)
    sharp = np.array([cv2.Laplacian(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), cv2.CV_32F).var() for fr in small],
                     np.float32)
    return diff, luma, hd, sharp


def _mix_alpha(fa, fb, ft):
    d = (fb - fa).ravel()
    den = float(d @ d) + 1e-6
    al = float(((ft - fa).ravel() @ d) / den)
    res = np.abs(ft - ((1 - al) * fa + al * fb)).mean()
    return al, res


def detect(small, fps):
    """Return (shots, transitions, signals). Each shot: {id,start,end} (end exclusive)."""
    n = len(small)
    diff, luma, hd, sharp = frame_signals(small)
    med = float(np.median(diff[1:])) if n > 1 else 0.0
    mad = float(np.median(np.abs(diff[1:] - med))) + 1e-4
    score = diff * 0.6 + hd * 0.4
    smed = float(np.median(score[1:]))
    smad = float(np.median(np.abs(score[1:] - smed))) + 1e-4
    trans = []
    used = np.zeros(n, bool)

    # 1) dips to black / white
    dark = luma < 14.0
    bright = luma > 238.0
    for mask, kind in ((dark, "dip_black"), (bright, "dip_white")):
        i = 0
        while i < n:
            if mask[i]:
                j = i
                while j + 1 < n and mask[j + 1]:
                    j += 1
                if 0 < i and j < n - 1:
                    ref_out = luma[max(0, i - int(fps)):i].max() if i > 0 else luma[i]
                    ref_in = luma[j + 1:min(n, j + 1 + int(fps))].max()
                    a = i
                    while a - 1 > 0 and abs(luma[a - 1] - luma[i]) < abs(ref_out - luma[i]) * 0.97 and \
                            (luma[a - 1] - luma[a]) * (1 if kind == "dip_black" else -1) > 0.3:
                        a -= 1
                    b = j
                    while b + 1 < n - 1 and abs(luma[b + 1] - luma[j]) < abs(ref_in - luma[j]) * 0.97 and \
                            (luma[b + 1] - luma[b]) * (1 if kind == "dip_black" else -1) > 0.3:
                        b += 1
                    gain = [round(float(luma[k] / max(1.0, (ref_out if k <= (i + j) // 2 else ref_in))), 4)
                            for k in range(a, b + 1)]
                    trans.append({"kind": kind, "at": j + 1, "out0": a, "out1": i, "in0": j, "in1": b,
                                  "gain": gain, "seconds": round((b - a + 1) / fps, 3)})
                    used[a:b + 1] = True
                i = j + 1
            else:
                i += 1

    # 2) hard cuts
    thr = max(smed + 8 * smad, 0.08)
    for t in range(1, n):
        if used[t]:
            continue
        nb = max(score[t - 1] if t > 1 else 0, score[t + 1] if t + 1 < n else 0)
        if score[t] > thr and score[t] > 2.2 * nb:
            trans.append({"kind": "cut", "at": t, "seconds": 0.0})
            used[t] = True

    # 3) gradual transitions (dissolve / fx): runs of elevated score not explained above
    elev = (score > max(smed + 4 * smad, 0.03)) & ~used
    t = 1
    while t < n:
        if elev[t]:
            a = t
            while t + 1 < n and elev[t + 1]:
                t += 1
            b = t
            if b - a + 1 >= 3 and hd[a:b + 1].sum() > 0.25:
                fa = small[max(0, a - 1)].astype(np.float32)
                fb = small[min(n - 1, b + 1)].astype(np.float32)
                alphas, ress = [], []
                for k in range(a, b + 1):
                    al, r = _mix_alpha(fa, fb, small[k].astype(np.float32))
                    alphas.append(al)
                    ress.append(r)
                base = np.abs(fb - fa).mean() + 1e-3
                mono = np.all(np.diff(alphas) > -0.08)
                if np.mean(ress) / base < 0.18 and mono:
                    trans.append({"kind": "dissolve", "a": a, "b": b, "at": int(np.searchsorted(alphas, 0.5) + a),
                                  "alpha": [round(x, 4) for x in alphas], "seconds": round((b - a + 1) / fps, 3)})
                else:
                    peak = a + int(np.argmax(hd[a:b + 1]))
                    sref = float(np.median(sharp[max(0, a - 10):a])) if a > 0 else float(sharp[a])
                    blur = [round(float(1.0 - min(1.0, sharp[k] / max(sref, 1e-3))), 4) for k in range(a, b + 1)]
                    trans.append({"kind": "fx", "a": a, "b": b, "at": peak, "blur": blur,
                                  "seconds": round((b - a + 1) / fps, 3)})
                used[a:b + 1] = True
        t += 1

    trans.sort(key=lambda d: d["at"])
    bounds = [0] + [d["at"] for d in trans] + [n]
    shots = []
    for i in range(len(bounds) - 1):
        if bounds[i + 1] > bounds[i]:
            shots.append({"id": len(shots) + 1, "start": int(bounds[i]), "end": int(bounds[i + 1])})
    sig = {"diff": diff.round(4).tolist(), "luma": luma.round(2).tolist(), "hist": hd.round(4).tolist(),
           "sharp": sharp.round(1).tolist()}
    return shots, trans, sig


def camera_motion(gray_small, shots, exclude_mask=None, scale=1.0):
    """Per-frame similarity of the background relative to the first frame of its shot.
    gray_small: (N,h,w) uint8 at `scale` of the source. Returns list of [s, rot, tx, ty] in SOURCE px,
    about the frame centre."""
    n, h, w = gray_small.shape
    cx, cy = w / 2.0, h / 2.0
    mask = np.full((h, w), 255, np.uint8)
    if exclude_mask is not None:
        mask[cv2.resize(exclude_mask.astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0] = 0
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-5)
    out = [[1.0, 0.0, 0.0, 0.0] for _ in range(n)]
    for sh in shots:
        acc = np.eye(3)
        for t in range(sh["start"] + 1, sh["end"]):
            W = np.eye(2, 3, dtype=np.float32)
            try:
                # template = frame t, input = frame t-1 (masked): W maps t -> t-1
                _, W = cv2.findTransformECC(gray_small[t].astype(np.float32), gray_small[t - 1].astype(np.float32),
                                            W, cv2.MOTION_AFFINE, crit, mask, 5)
                step = np.linalg.inv(np.vstack([W, [0, 0, 1]]))  # t-1 -> t
            except cv2.error:
                step = np.eye(3)
            acc = step @ acc
            # express about centre: acc maps first-frame coords -> frame-t coords
            s = float(np.sqrt(abs(np.linalg.det(acc[:2, :2]))))
            rot = float(np.arctan2(acc[1, 0], acc[0, 0]))
            c = acc[:2, :2] @ np.array([cx, cy]) + acc[:2, 2]
            out[t] = [round(s, 5), round(rot, 5), round(float(c[0] - cx) / scale, 3), round(float(c[1] - cy) / scale, 3)]
    return out
