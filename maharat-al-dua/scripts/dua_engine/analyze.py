"""Step 1 - analyse any dua reel automatically (no hand-set coordinates or thresholds per video).

  probe + audio stream-copy + PCM MD5
  shots and transitions (cut / dip_black / dip_white / dissolve / fx) with their exact frames
  overlay detection: HUD (same pixels over many shots) and per-shot lines (stable, outlined inks)
  per element: ECC track frame by frame (zoom / slide / spin / fade), scale-aligned temporal matting,
               structural leak removal, outline width, shadow, fill colour model
  camera motion of the footage per shot (with overlays masked out)
Writes WORK/analysis.json, WORK/elements/<id>.npz, WORK/elements.json (fill in `text` + `role`),
and WORK/review/detect_sheet.jpg (numbered crops for reading the text).
"""
from __future__ import annotations

import os
import time

import cv2
import numpy as np

from . import matting, shots as shotmod, track as trackmod
from .common import FrameCache, imwrite, jload, jsave, probe, extract_audio_copy, read_all

K = 2  # grid factor (2x source pixels)


def log(*a):
    print(*a, flush=True)


# ----------------------------------------------------------------- detection
def _bright_sat_dark(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    S, V = hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)
    bright = (V > 195) & (S < 70)
    sat = (S > 110) & (V > 110)
    dark = V < 75
    return bright, sat, dark


def _ink_candidates(med, q, stable_thr=12.0):
    """Outlined-ink evidence: bright or saturated pixels within 2 px of dark pixels, stable over time."""
    bright, sat, dark = _bright_sat_dark(med)
    near_dark = cv2.dilate(dark.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    near_ink = cv2.dilate((bright | sat).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    stable = q < stable_thr
    hsv = cv2.cvtColor(med, cv2.COLOR_BGR2HSV)
    vivid = (hsv[..., 1] > 140) & (hsv[..., 2] > 120)  # coloured calligraphy without an outline (gold, green)
    ink = (((bright | sat) & near_dark) | (dark & near_ink) | vivid) & stable
    return ink, stable


def _crop_mask(mask, bx, med=None):
    out = np.zeros_like(mask, dtype=bool)
    x0, y0, x1, y1 = [int(v) for v in bx]
    x0, y0 = max(0, x0), max(0, y0)
    m = mask[y0:y1, x0:x1].copy()
    if med is not None:
        # coloured ink has ONE hue: drop vivid footage pixels of other hues from the tracking mask
        hsv = cv2.cvtColor(med[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
        viv = m & (hsv[..., 1] > 140) & (hsv[..., 2] > 120)
        if viv.sum() > 30:
            h = hsv[..., 0][viv].astype(int)
            hist = np.bincount(h, minlength=180)
            hs = np.convolve(np.r_[hist[-8:], hist, hist[:8]], np.ones(17), "valid")[:180]
            peak = int(np.argmax(hs))
            if hs[peak] > 0.4 * viv.sum():
                d = np.minimum(np.abs(hsv[..., 0].astype(int) - peak), 180 - np.abs(hsv[..., 0].astype(int) - peak))
                m &= ~(viv & (d > 10))
    out[y0:y1, x0:x1] = m
    return out


def _boxes_from(mask, min_area, kernel=(21, 7), pad=6):
    m = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, kernel))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        dens = mask[y:y + h, x:x + w].mean()
        if a >= min_area and w >= 6 and h >= 6 and dens > 0.06:
            out.append([x - pad, y - pad, x + w + pad, y + h + pad])
    return out


def detect_elements(half, shots, fps):
    """half: (N,h,w,3) uint8 at 0.5 scale. Returns list of element proposals in HALF coords."""
    n, h, w, _ = half.shape
    props = []
    # per-shot medians / spreads over the middle of each shot
    meds, spreads = [], []
    for sh in shots:
        a, b = sh["start"], sh["end"]
        L = b - a
        m0, m1 = a + int(L * 0.3), a + max(int(L * 0.7), int(L * 0.3) + 1)
        idx = np.arange(m0, m1)[:: max(1, (m1 - m0) // 12)]
        stack = half[idx].astype(np.float32)
        med = np.median(stack, 0)
        q = np.percentile(np.linalg.norm(stack - med[None], axis=3), 80, axis=0) if len(idx) > 2 else np.zeros((h, w))
        if len(idx) > 2:
            q = np.maximum(q, np.linalg.norm(stack[0] - stack[-1], axis=2) * 1.2)
        meds.append(med.astype(np.uint8))
        spreads.append(q)
    hud = np.zeros((h, w), bool)
    long_shots = [i for i, sh in enumerate(shots) if sh["end"] - sh["start"] >= 6]
    if len(long_shots) >= 3:
        M = np.stack([meds[i].astype(np.float32) for i in long_shots])
        cm = np.median(M, 0)
        cross = np.percentile(np.linalg.norm(M - cm[None], axis=3), 75, axis=0)
        ink, _ = _ink_candidates(cm.astype(np.uint8), cross, stable_thr=16.0)
        hud = ink
        for bx in _boxes_from(hud, min_area=60, kernel=(15, 9)):
            props.append({"kind": "hud", "box_half": bx, "shots": [shots[i]["id"] for i in long_shots],
                          "ink_half": _crop_mask(hud, bx)})
    hud_zone = cv2.dilate(hud.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    for i, sh in enumerate(shots):
        if sh["end"] - sh["start"] < 6:
            continue
        ink, _ = _ink_candidates(meds[i], spreads[i])
        ink &= ~hud_zone
        for bx in _boxes_from(ink, min_area=80, kernel=(25, 9)):
            props.append({"kind": "line", "box_half": bx, "shots": [sh["id"]], "ink_half": _crop_mask(ink, bx, meds[i])})
    return props


# ----------------------------------------------------------------- per element
def _ref_mask_full(half_med, box_half, shape_full, kind):
    H, W = shape_full
    x0, y0, x1, y1 = [int(v) for v in box_half]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(half_med.shape[1], x1), min(half_med.shape[0], y1)
    crop = half_med[y0:y1, x0:x1]
    bright, sat, dark = _bright_sat_dark(crop)
    m = (bright | sat | (dark & (cv2.dilate((bright | sat).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)))
    full = np.zeros((H, W), np.uint8)
    up = cv2.resize(m.astype(np.uint8), ((x1 - x0) * 2, (y1 - y0) * 2), interpolation=cv2.INTER_NEAREST)
    full[y0 * 2:y0 * 2 + up.shape[0], x0 * 2:x0 * 2 + up.shape[1]] = up[:H - y0 * 2, :W - x0 * 2]
    return full


def analyse(src, work, max_obs=40):
    t_start = time.time()
    os.makedirs(work, exist_ok=True)
    info = probe(src)
    fps, N, W, H = info["fps"], info["nb_frames"], info["width"], info["height"]
    log(f"probe: {W}x{H} @ {fps:.3f} fps, {N} frames, {info['duration']:.3f}s, audio={info['audio']}")
    audio_ext = ".m4a" if (info["audio"] or {}).get("codec") == "aac" else ".mka"
    audio_path = os.path.join(work, "src_audio" + audio_ext)
    audio_md5 = extract_audio_copy(src, audio_path) if info["audio"] else None

    log("decoding frames ...")
    gray = read_all(src, gray=True)
    N = len(gray)
    half = read_all(src, scale=0.5)
    small = np.stack([cv2.resize(f, (90, 160), interpolation=cv2.INTER_AREA) for f in half])

    shots, trans, sig = shotmod.detect(small, fps)
    log(f"shots: {len(shots)}  transitions: " + ", ".join(f"{t['kind']}@{t['at']}" for t in trans))

    props = detect_elements(half, shots, fps)
    log(f"elements proposed: {len(props)} ({sum(p['kind'] == 'hud' for p in props)} hud)")

    shot_by_id = {s["id"]: s for s in shots}
    elements = []
    need_frames = set()
    for ei, p in enumerate(props):
        if p["kind"] == "hud":
            longest = max((shot_by_id[s] for s in p["shots"]), key=lambda s: s["end"] - s["start"])
            ref = (longest["start"] + longest["end"]) // 2
            t0, t1 = 0, N
            maxm = 10 ** 6
        else:
            sh = shot_by_id[p["shots"][0]]
            ref = (sh["start"] + sh["end"]) // 2
            t0, t1 = max(0, sh["start"] - 8), min(N, sh["end"] + 8)
            maxm = 8
        ink = cv2.dilate(p["ink_half"].astype(np.uint8), np.ones((3, 3), np.uint8))
        rmask = cv2.resize(ink, (W, H), interpolation=cv2.INTER_NEAREST)
        if rmask.sum() < 30:
            continue
        tr = trackmod.track(gray, ref, rmask, t0, t1, max_misses=maxm)
        for _ in range(2):  # robust re-weighting: drop footage pixels from the tracking mask, re-track
            rmask = trackmod.refine_mask(gray, tr, ref, rmask)
            tr = trackmod.track(gray, ref, rmask, t0, t1, max_misses=maxm)
        elements.append({"id": f"e{len(elements) + 1:02d}", "kind": p["kind"], "ref": int(ref), "t0": t0, "t1": t1,
                         "ref_mask": rmask, "track": tr, "max_misses": maxm})
        log(f"  {elements[-1]['id']} {p['kind']:4s} ref={ref} visible={sum(v['visible'] for v in tr.values())}")

    # pass 1 + 2: matting with the tracked geometry, then re-track on the clean silhouette
    for pass_no in (1, 2):
        sel = {}
        for e in elements:
            ys, xs = np.nonzero(e["ref_mask"])
            pad = 10
            e["box"] = [int(max(0, xs.min() - pad)), int(max(0, ys.min() - pad)),
                        int(min(W, xs.max() + 1 + pad)), int(min(H, ys.max() + 1 + pad))]
            sel[e["id"]] = matting.select_frames(e["track"], max_n=max_obs)
            e["tier_b"] = matting.select_motion_frames(e["track"], sel[e["id"]])
            need_frames.update(sel[e["id"]])
            need_frames.update(e["tier_b"])
        log(f"pass {pass_no}: reading {len(need_frames)} full-colour frames ...")
        cache = FrameCache(src).get(need_frames)
        for e in elements:
            idx = [i for i in sel[e["id"]] if i in cache]
            if len(idx) < 3:
                vv = [v for v in e["track"].values() if v["visible"]]
                e["drop"] = (f"too few clean observations (visible {len(vv)}, opacity median "
                             f"{np.median([v['opacity'] for v in vv]) if vv else 0:.2f}, s median "
                             f"{np.median([v['s'] for v in vv]) if vv else 0:.3f})")
                continue
            obs = np.stack([matting.warp_to_grid(cache[i], e["track"][i]["M"], e["box"], K) for i in idx]).astype(np.float32)
            ib = [i for i in e["tier_b"] if i in cache]
            obs_b = [matting.warp_to_grid(cache[i], e["track"][i]["M"], e["box"], K).astype(np.float32) for i in ib]
            med, q, S, a_raw, ev = matting.temporal_alpha(obs, obs_b, [e["track"][i]["s"] for i in ib])
            x0, y0, x1, y1 = e["box"]
            prior = cv2.resize(e["ref_mask"][y0:y1, x0:x1].astype(np.float32), ((x1 - x0) * K, (y1 - y0) * K),
                               interpolation=cv2.INTER_LINEAR) > 0.5
            st = matting.structural_clean(med, a_raw, ev, K, prior=prior)
            e.update({"obs_frames": idx, "med": med, "a_raw": a_raw, "evidence": ev, "struct": st})
            if pass_no == 1:
                # new reference silhouette in source coords -> re-track
                x0, y0, x1, y1 = e["box"]
                outer_src = cv2.resize(st["outer"].astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
                inner_src = cv2.resize(st["inner"].astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
                rm = np.zeros((H, W), np.uint8)
                rm[y0:y1, x0:x1] = (outer_src > 0.5)
                if rm.sum() < 30:
                    e["drop"] = "empty after matting"
                    continue
                old = e["ref_mask"] > 0
                agree = (old & (rm > 0)).sum() / max(1, (old | (rm > 0)).sum())
                if agree < 0.5:
                    continue  # matte disagrees with the robust tracking mask: keep the proven track
                inn = np.zeros((H, W), bool)
                inn[y0:y1, x0:x1] = inner_src > 0.6
                out_ring = (rm > 0) & ~inn
                e["ref_mask"] = rm
                old_cc = np.mean([v["cc"] for v in e["track"].values() if v["visible"]] or [0])
                new_tr = trackmod.track(gray, e["ref"], rm, e["t0"], e["t1"],
                                            inner=inn if inn.sum() > 8 else None,
                                            outer=out_ring if (st["outline_id"] is not None and out_ring.sum() > 8) else None,
                                            max_misses=e["max_misses"])
                new_cc = np.mean([v["cc"] for v in new_tr.values() if v["visible"]] or [0])
                nv_old = sum(v["visible"] for v in e["track"].values())
                nv_new = sum(v["visible"] for v in new_tr.values())
                if new_cc >= old_cc - 0.02 and nv_new >= 0.9 * nv_old:
                    e["track"] = new_tr
                else:
                    e["ref_mask"] = old.astype(np.uint8)
        for e in elements:
            if "drop" in e:
                log(f"  drop {e['id']}: {e['drop']}")
        elements = [e for e in elements if "drop" not in e]
        need_frames = set()

    # shadows + colour models
    for e in elements:
        st = e["struct"]
        e["shadow"] = matting.fit_shadow(e["a_raw"], st["outer"], e["evidence"], K, e["med"])
        e["fill_model"] = matting.fill_colour_model(e["med"], st["inner"])

    # camera motion of the footage (overlays masked)
    excl = np.zeros((H, W), np.uint8)
    for e in elements:
        excl |= cv2.dilate(e["ref_mask"], np.ones((15, 15), np.uint8))
    qsmall = np.stack([cv2.resize(g, (W // 4, H // 4), interpolation=cv2.INTER_AREA) for g in gray])
    cam = shotmod.camera_motion(qsmall, shots, excl, scale=0.25)

    # save
    el_dir = os.path.join(work, "elements")
    os.makedirs(el_dir, exist_ok=True)
    meta = []
    for e in elements:
        st = e["struct"]
        np.savez_compressed(os.path.join(el_dir, e["id"] + ".npz"), med=e["med"].astype(np.float32),
                            a_raw=e["a_raw"].astype(np.float32), evidence=e["evidence"].astype(np.float32),
                            inner=st["inner"], cov=st["cov"], outer=st["outer"], lid=st["lid"].astype(np.uint8))
        vis = [k for k, v in e["track"].items() if v["visible"]]
        meta.append({
            "id": e["id"], "kind": e["kind"], "ref": e["ref"], "box": e["box"], "grid_k": K,
            "visible": [int(min(vis)), int(max(vis))] if vis else None,
            "obs_frames": e["obs_frames"], "palette_lab": st["report"]["palette_lab"],
            "outline": st["report"]["outline"], "outline_bgr": st["outline_bgr"],
            "outline_px_grid": st["report"]["outline_px_2x"], "leak_px_removed": st["report"]["leak_px_removed"],
            "layers": st["layers"], "fill_model": e["fill_model"], "shadow": e["shadow"],
            "track": {str(k): {kk: (round(vv, 5) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                      for k, v in sorted(e["track"].items())},
        })
    analysis = {"source": os.path.abspath(src), "probe": info, "audio_copy": audio_path, "audio_pcm_md5": audio_md5,
                "shots": shots, "transitions": trans, "camera": cam, "signals": sig, "elements": meta,
                "seconds": round(time.time() - t_start, 1)}
    jsave(os.path.join(work, "analysis.json"), analysis)

    # editable element sheet (keep earlier answers if re-run)
    ep = os.path.join(work, "elements.json")
    old = {d["id"]: d for d in (jload(ep)["elements"] if os.path.exists(ep) else [])}
    sheet = {"note": "Read each crop in review/detect_sheet.jpg. Fill `text` exactly as written in the source "
                     "(with tashkeel; fix clear spelling errors and list them in `fixes`). role: text | handle | "
                     "ornament | drop. Ornaments/medallions keep text empty (vector route).",
             "elements": []}
    for m in meta:
        o = old.get(m["id"], {})
        sheet["elements"].append({"id": m["id"], "kind": m["kind"], "box": m["box"], "role": o.get("role", "text"),
                                  "text": o.get("text", ""), "fixes": o.get("fixes", []),
                                  "route": o.get("route", "auto")})
    jsave(ep, sheet)
    review_sheet(src, analysis, os.path.join(work, "review", "detect_sheet.jpg"))
    log(f"analysis done in {analysis['seconds']} s -> {work}")
    return analysis


def review_sheet(src, analysis, out):
    els = analysis["elements"]
    if not els:
        return
    refs = {e["ref"] for e in els}
    cache = FrameCache(src).get(refs)
    cells = []
    for e in els:
        fr = cache[e["ref"]]
        x0, y0, x1, y1 = e["box"]
        crop = fr[y0:y1, x0:x1]
        sc = 560 / max(1, crop.shape[1])
        crop = cv2.resize(crop, (560, max(20, int(crop.shape[0] * sc))), interpolation=cv2.INTER_CUBIC)
        bar = np.full((34, 560, 3), 40, np.uint8)
        cv2.putText(bar, f"{e['id']} {e['kind']} f{e['ref']} box={e['box']}", (6, 23), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (0, 255, 255), 2, cv2.LINE_AA)
        cells.append(np.vstack([bar, crop]))
    imwrite(out, np.vstack(cells))
