"""Synthetic benchmark with ground truth: proves the engine on the exact failure cases of the old scripts.

A 720x1280 reel is generated from random library fonts (seeded) with:
  - a HUD word over all shots (white fill, dark outline, soft shadow),
  - shot 1: outlined white line with tashkeel, zoom-in 0.55->1 / hold / zoom-out + fade,
            a WHITE PETAL fixed on screen right behind its top letters (the hamza-leak case),
  - shot 2: gold word without outline + shadow, fade-in, with moving GOLD SPECKS around it,
  - shot 3: outlined line sliding in from the right,
  - cut 1->2, dip-to-black 2->3, camera push-in on the footage, x264 CRF 20 (codec noise).
Then analyse -> build runs untouched (no coordinates given) and is scored against the ground truth:
font found (top-1), silhouette IoU, leaked pixels on white/black, track error, transitions.
"""
from __future__ import annotations

import math
import os
import random
import subprocess

import cv2
import numpy as np

from . import analyze, build as buildmod, fontmatch
from .common import jload, jsave, imwrite

W, H, FPS, N = 720, 1280, 30, 180
SHOTS = [(0, 60), (60, 120), (120, 180)]
DIP = (113, 127)  # frames of the dip to black around the cut at 120


def _bg(rng, seed_shift, petal=False):
    r = np.random.default_rng(seed_shift)
    base = r.random((H // 16 + 2, W // 16 + 2, 3)).astype(np.float32)
    img = cv2.resize(base, (W + 200, H + 300), interpolation=cv2.INTER_CUBIC)
    gray = img.mean(axis=2, keepdims=True)
    img = (0.45 * img + 0.55 * gray) * 170 + 30
    tex = cv2.GaussianBlur(r.random((H + 300, W + 200)).astype(np.float32), (0, 0), 2.0) * 60
    img += tex[..., None] - 30
    for _ in range(14):  # bright blobs (flowers, cups, light)
        c = (int(r.integers(0, W + 200)), int(r.integers(0, H + 300)))
        ax = (int(r.integers(20, 90)), int(r.integers(15, 70)))
        cv2.ellipse(img, c, ax, float(r.integers(0, 180)), 0, 360, (245, 245, 245), -1, cv2.LINE_AA)
    return np.clip(img, 0, 255)


def _sprite(font, text, size, fill, outline, stroke, shadow):
    """RGBA float sprite at 2x source resolution + ground-truth alpha. Same raster path as the matcher."""
    k = 2
    fm, om, _ = fontmatch.render_mask(font, text, size * k, stroke_px=stroke * k)
    if om is None:
        om = fm
    pad = 24 * k
    fm = np.pad(fm, pad)
    om = np.pad(om, pad)
    h, w = fm.shape
    out = np.zeros((h, w, 4), np.float32)
    if shadow:
        sh = cv2.GaussianBlur(om, (0, 0), 3.0 * k)
        sh = cv2.warpAffine(sh, np.float32([[1, 0, 2 * k], [0, 1, 3 * k]]), (w, h)) * 0.55
        buildmod._over(out, np.zeros((h, w, 3), np.float32), sh)
    if stroke > 0:
        col = np.zeros((h, w, 3), np.float32)
        col[:] = outline
        buildmod._over(out, col, om)
    col = np.zeros((h, w, 3), np.float32)
    col[:] = fill
    buildmod._over(out, col, fm)
    out_solid = np.maximum(om, fm)
    return np.dstack([out, out_solid[..., None]])


def _ornament():
    """Heart-beat wave + heart (white, dark outline): a custom ornament with no font (vector route)."""
    k = 2
    w, h = 340 * k, 120 * k
    pts = []
    for x in range(0, 340):
        t = x / 340.0
        y = 60 + (np.sin(t * 40) * 40 * np.exp(-((t - 0.25) ** 2) / 0.004) +
                  np.sin(t * 46) * 40 * np.exp(-((t - 0.75) ** 2) / 0.004))
        pts.append((x * k, int(y * k)))
    core = np.zeros((h, w), np.uint8)
    cv2.polylines(core, [np.array(pts, np.int32)], False, 255, 3 * k, cv2.LINE_AA)
    cv2.circle(core, (170 * k, 60 * k), 18 * k, 255, 3 * k, cv2.LINE_AA)
    cv2.circle(core, (120 * k, 60 * k), 6 * k, 255, -1, cv2.LINE_AA)
    cv2.circle(core, (220 * k, 60 * k), 6 * k, 255, -1, cv2.LINE_AA)
    fm = np.pad(core.astype(np.float32) / 255, 24 * k)
    om = cv2.dilate(fm, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4 * k + 1, 4 * k + 1)))
    out = np.zeros(fm.shape + (4,), np.float32)
    col = np.zeros(fm.shape + (3,), np.float32)
    col[:] = (15, 15, 15)
    buildmod._over(out, col, om)
    col[:] = (255, 255, 255)
    buildmod._over(out, col, fm)
    return np.dstack([out, np.maximum(om, fm)[..., None]])


def _place(frame, spr, cx, cy, s, op):
    """Composite sprite (2x res) centred at (cx,cy) with scale s, opacity op."""
    h, w = spr.shape[:2]
    sc = s / 2.0
    M = np.float32([[sc, 0, cx - sc * w / 2], [0, sc, cy - sc * h / 2]])
    a = spr[..., 3]
    prem = np.dstack([spr[..., :3] * a[..., None], a, spr[..., 4]])
    if sc < 0.75:
        prem = cv2.GaussianBlur(prem, (0, 0), 0.45 * (1 / sc - 1))
    o = cv2.warpAffine(prem, M, (W, H), flags=cv2.INTER_LINEAR)
    al = np.clip(o[..., 3], 0, 1) * op
    return o[..., :3] * op + frame * (1 - al[..., None]), np.dstack([al, np.clip(o[..., 4], 0, 1) * op])


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def generate(out_dir, fonts_root, seed=7):
    rng = random.Random(seed)
    lib = fontmatch.load_library(fonts_root)
    texts = {"hud": "السبت", "line1": "اللَّهُمَّ في يوم السبت", "gold": "يارب", "line3": "غير أقدارنا إلى أجملها",
             "handle": "@douaa.quraan"}
    chosen = {}
    pool = lib[:]
    rng.shuffle(pool)
    for key, t in texts.items():
        for f in pool:
            if f["path"] in [c["path"] for c in chosen.values()]:
                continue
            if fontmatch.has_glyphs(f["path"], t) and fontmatch.render_mask(f["path"], t, 40, ss=1) is not None:
                chosen[key] = f
                pool.remove(f)
                break
    spec = {
        "hud": dict(size=58, fill=(255, 255, 255), outline=(20, 20, 20), stroke=2.2, shadow=True, pos=(520, 250)),
        "line1": dict(size=50, fill=(255, 255, 255), outline=(15, 15, 15), stroke=2.0, shadow=True, pos=(360, 560)),
        "gold": dict(size=110, fill=(40, 215, 225), outline=None, stroke=0, shadow=True, pos=(360, 600)),
        "line3": dict(size=46, fill=(255, 255, 255), outline=(15, 15, 15), stroke=2.0, shadow=True, pos=(360, 580)),
        "handle": dict(size=24, fill=(250, 250, 250), outline=(20, 20, 20), stroke=1.2, shadow=False, pos=(360, 700)),
    }
    sprites = {k: _sprite(chosen[k]["path"], texts[k], v["size"], v["fill"], v["outline"] or (0, 0, 0), v["stroke"],
                          v["shadow"]) for k, v in spec.items()}
    sprites["orn"] = _ornament()
    spec["orn"] = dict(pos=(360, 900))
    bgs = [_bg(rng, seed * 10 + i) for i in range(3)]
    gt = {"fonts": {k: chosen[k]["name"] for k in chosen}, "texts": texts, "frames": {}}
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, "synthetic.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={N / FPS}",
           "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest", raw_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    gt_alpha = {}
    for f in range(N):
        si = 0 if f < 60 else (1 if f < 120 else 2)
        a, b = SHOTS[si]
        u = (f - a) / (b - a)
        z = 1.0 + 0.06 * u  # camera push-in
        bg = bgs[si]
        M = np.float32([[z, 0, -(z - 1) * (W + 200) / 2 - 100], [0, z, -(z - 1) * (H + 300) / 2 - 150]])
        fr = cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR)
        if si == 0:  # white petal fixed on screen behind line1's top letters (worst case for temporal matting)
            cv2.ellipse(fr, (380, 528), (60, 26), 15, 0, 360, (246, 246, 246), -1, cv2.LINE_AA)
        if si == 1:  # moving gold specks around the gold word
            for j in range(9):
                ang = j * 0.7 + f * 0.05
                cx, cy = int(360 + 150 * math.cos(ang)), int(600 + 90 * math.sin(ang * 1.3))
                cv2.circle(fr, (cx, cy), 5 + j % 3, (40, 210, 225), -1, cv2.LINE_AA)
        rec = {}
        # HUD
        fr, al = _place(fr, sprites["hud"], *spec["hud"]["pos"], 1.0, 1.0)
        rec["hud"] = [1.0, 0.0, 0.0, 1.0]
        if f == 90:
            gt_alpha["hud"] = al
        for key in ("handle", "orn"):
            fr, al = _place(fr, sprites[key], *spec[key]["pos"], 1.0, 1.0)
            rec[key] = [1.0, 0.0, 0.0, 1.0]
            if f == 90:
                gt_alpha[key] = al
        if si == 0:
            t = f - a
            s = 0.55 + 0.45 * ease(t / 8.0)
            op = 1.0
            if t >= 52:
                s = 1.0 + 0.25 * ease((t - 52) / 7.0)
                op = 1.0 - ease((t - 52) / 7.0)
            fr, al = _place(fr, sprites["line1"], *spec["line1"]["pos"], s, op)
            rec["line1"] = [s, 0.0, 0.0, op]
            if f == 30:
                gt_alpha["line1"] = al
        if si == 1:
            t = f - a
            op = ease(t / 10.0)
            fr, al = _place(fr, sprites["gold"], *spec["gold"]["pos"], 1.0, op)
            rec["gold"] = [1.0, 0.0, 0.0, op]
            if f == 90:
                gt_alpha["gold"] = al
        if si == 2:
            t = f - a
            dx = 300 * (1 - ease(t / 12.0))
            fr, al = _place(fr, sprites["line3"], spec["line3"]["pos"][0] + dx, spec["line3"]["pos"][1], 1.0, 1.0)
            rec["line3"] = [1.0, dx, 0.0, 1.0]
            if f == 150:
                gt_alpha["line3"] = al
        if DIP[0] <= f <= DIP[1]:
            g = abs(f - 120) / (120 - DIP[0]) if f != 120 else 0.0
            fr = fr * min(1.0, g)
        gt["frames"][f] = rec
        proc.stdin.write(np.clip(fr + 0.5, 0, 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    np.savez_compressed(os.path.join(out_dir, "gt_alpha.npz"), **{k: v[..., 0] for k, v in gt_alpha.items()},
                        **{k + "_solid": v[..., 1] for k, v in gt_alpha.items()})
    gt["spec"] = {k: {kk: vv for kk, vv in v.items()} for k, v in spec.items()}
    jsave(os.path.join(out_dir, "gt.json"), gt)
    return raw_path, gt


def _match_gt(meta, gt):
    """Associate analysed elements with ground-truth keys by position/time."""
    out = {}
    pos = {k: v["pos"] for k, v in gt["spec"].items()}
    when = {"hud": 90, "line1": 30, "gold": 90, "line3": 150, "handle": 90, "orn": 90}
    for k in pos:
        best = None
        for e in meta:
            v = e["track"].get(str(when[k]))
            if not v or not v["visible"]:
                continue
            x0, y0, x1, y1 = e["box"]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            d = math.hypot(cx - pos[k][0], cy - pos[k][1])
            if (e["kind"] == "hud") != (k in ("hud", "handle", "orn")):
                d += 1000
            if best is None or d < best[0]:
                best = (d, e)
        if best and best[0] < 200:
            out[k] = best[1]
    return out


def run(work, fonts_root, seed=7):
    os.makedirs(work, exist_ok=True)
    src, gt = generate(os.path.join(work, "input"), fonts_root, seed)
    A = analyze.analyse(src, os.path.join(work, "job"))
    job = os.path.join(work, "job")
    meta = A["elements"]
    assoc = _match_gt(meta, gt)
    # the reader step (Claude reads the crops) is simulated with the ground-truth strings
    S = jload(os.path.join(job, "elements.json"))
    inv = {e["id"]: k for k, e in assoc.items()}
    for s in S["elements"]:
        k = inv.get(s["id"])
        s["role"] = ("handle" if k == "handle" else "ornament" if k == "orn" else "text") if k else "drop"
        s["text"] = gt["texts"].get(k, "") if k else ""
    jsave(os.path.join(job, "elements.json"), S)
    reps = buildmod.build(job, fonts_root)
    galpha = np.load(os.path.join(work, "input", "gt_alpha.npz"))
    when = {"hud": 90, "line1": 30, "gold": 90, "line3": 150, "handle": 90, "orn": 90}
    rows = []
    for k, e in assoc.items():
        rep = next(r for r in reps if r["id"] == e["id"])
        d = np.load(os.path.join(job, "elements", e["id"] + ".npz"))
        x0, y0, x1, y1 = e["box"]
        # final representation rendered at grid res, back to source px, placed through the track at the GT frame
        spr = buildmod.make_sprite(rep, 1.0, os.path.join(job, "elements"))
        a_rep = cv2.resize(spr[..., 3], (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        canvas = np.zeros((H, W), np.float32)
        canvas[y0:y1, x0:x1] = a_rep
        # shape comparison without the parametric shadow
        rep_ns = dict(rep, shadow=None)
        spr_ns = buildmod.make_sprite(rep_ns, 1.0, os.path.join(job, "elements"))
        canvas_ns = np.zeros((H, W), np.float32)
        canvas_ns[y0:y1, x0:x1] = cv2.resize(spr_ns[..., 3], (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        v = e["track"][str(when[k])]
        Mt = np.array(v["M"], np.float64)
        placed_full = cv2.warpAffine(canvas, Mt, (W, H), flags=cv2.INTER_LINEAR) * v["opacity"]
        placed = cv2.warpAffine(canvas_ns, Mt, (W, H), flags=cv2.INTER_LINEAR) * v["opacity"]
        g = galpha[k]                      # full alpha incl. shadow (for leaks)
        gs_ = galpha[k + "_solid"]          # outline + fill only (for shape)
        gb, pb = gs_ > 0.5, placed > 0.5
        iou = float((gb & pb).sum() / max(1, (gb | pb).sum()))
        leak = int(((placed_full > 0.25) & (cv2.dilate((g > 0.02).astype(np.uint8), np.ones((5, 5), np.uint8)) == 0)).sum())
        # extracted matte itself (before any font/vector step)
        ext = cv2.resize(d["outer"].astype(np.float32), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        canvas2 = np.zeros((H, W), np.float32)
        canvas2[y0:y1, x0:x1] = ext
        ext_p = cv2.warpAffine(canvas2, Mt, (W, H)) > 0.5
        iou_ext = float((gb & ext_p).sum() / max(1, (gb | ext_p).sum()))
        leak_ext = int((ext_p & (cv2.dilate((g > 0.02).astype(np.uint8), np.ones((5, 5), np.uint8)) == 0)).sum())
        # track error over the visible frames
        errs, oerr = [], []
        for f, rec in gt["frames"].items():
            if k not in rec:
                continue
            vv = e["track"].get(str(f))
            if not vv or not vv["visible"]:
                continue
            gs, gdx, gdy, gop = rec[k]
            ref_rec = gt["frames"][str(e["ref"])][k] if str(e["ref"]) in gt["frames"] else gt["frames"][e["ref"]][k]
            errs.append(abs(vv["s"] - gs / ref_rec[0]) * 100)
            oerr.append(abs(vv["opacity"] - gop))
        if rep["role"] == "handle":  # rebuilt as @elkosif on purpose: no ground truth for the new text
            iou, leak = float("nan"), None
        found = gt["fonts"].get(k)
        rank = next((i + 1 for i, c in enumerate(rep.get("font_candidates", [])) if c["name"] == found), None)
        rows.append({"element": k, "id": e["id"], "route": rep["route"], "gt_font": found,
                     "matched_font": rep.get("font", {}).get("name"), "gt_font_rank": rank,
                     "font_iou": rep.get("font", {}).get("score"), "final_iou_vs_gt": round(iou, 4),
                     "final_leak_px": leak, "matte_iou_vs_gt": round(iou_ext, 4), "matte_leak_px": leak_ext,
                     "leak_px_removed_by_structure": next(m for m in meta if m["id"] == e["id"])["leak_px_removed"],
                     "stray_on_white_black": rep["qa"]["leak"]["stray"],
                     "scale_err_pct_max": round(max(errs), 3) if errs else None,
                     "opacity_err_mean": round(float(np.mean(oerr)), 4) if oerr else None})
    trans = [(t["kind"], t["at"]) for t in A["transitions"]]
    summary = {"seed": seed, "elements_found": f"{len(assoc)}/6", "transitions": trans,
               "transitions_expected": [("cut", 60), ("dip_black", "~120")], "rows": rows}
    jsave(os.path.join(work, "bench_report.json"), summary)
    for r in rows:
        print(r)
    print("transitions:", trans)
    return summary
