"""Step 3 - fresh, clean, never-repeated background clips from the owner's dua library.

Library = any folders of clips: the owner's Google Drive `libraries` (synced/downloaded locally) or the
GitHub release mirrors (dua-library-v1, dua-owner-library-v1/v2, dua-telegram-complete-2026-11-25).
  scan    probe every clip + scan its WHOLE length (every 0.5 s) for burned-in text / logos / watermarks
  pick    one unused clean clip per shot (long enough, vertical-friendly), shuffled, random trim window;
          optional --prefer words matched against path/tags (meaning of the line)
  commit  append the clips of a delivered render to the used log (dua_used_clips.json)
"""
from __future__ import annotations

import json
import os
import random
import subprocess

import cv2
import numpy as np

from .common import jload, jsave, probe

EXTS = (".mp4", ".mov", ".m4v", ".webm", ".mkv")


def list_clips(dirs):
    out = []
    for d in dirs:
        for root, _, files in os.walk(d):
            for f in files:
                if f.lower().endswith(EXTS) and not f.startswith("."):
                    out.append(os.path.join(root, f))
    return sorted(out)


def text_score(bgr):
    """Share of the frame covered by text-like blobs (burned-in captions, logos, watermarks)."""
    h, w = bgr.shape[:2]
    sc = 360 / w
    g = cv2.cvtColor(cv2.resize(bgr, (360, int(h * sc))), cv2.COLOR_BGR2GRAY)
    grad = cv2.morphologyEx(g, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    _, bw = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 1)))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    area = 0
    for i in range(1, n):
        x, y, ww, hh, a = st[i]
        if 5 <= hh <= 34 and ww >= 2.2 * hh and ww <= 300 and 0.35 <= a / float(ww * hh) <= 0.95:
            # many small strokes inside (letters) rather than one smooth edge
            sub = (grad[y:y + hh, x:x + ww] > 40).astype(np.uint8)
            trans = np.abs(np.diff(sub, axis=1)).sum() / max(1, hh)
            if trans >= 0.6 * ww / hh:
                area += a
    return area / float(bw.size)


_LIB = {}


def _library_share(path):
    """text_share for this clip from <clip>_analysis.json or the library's _analysis.json list."""
    side = os.path.splitext(path)[0] + "_analysis.json"
    try:
        if os.path.exists(side):
            return float(json.load(open(side)).get("text_share"))
    except Exception:
        pass
    d = os.path.dirname(os.path.abspath(path))
    for cand in (os.path.join(d, "_analysis.json"), os.path.join(os.path.dirname(d), "_analysis.json")):
        if cand not in _LIB:
            try:
                rows = json.load(open(cand)) if os.path.exists(cand) else []
                _LIB[cand] = {r["file"]: r for r in rows if isinstance(r, dict) and "file" in r}
            except Exception:
                _LIB[cand] = {}
        r = _LIB[cand].get(os.path.basename(path))
        if r is not None and r.get("text_share") is not None:
            return float(r["text_share"])
    return None


def scan_clip(path, step_s=0.5):
    info = probe(path)
    dur = info["duration"]
    cap = cv2.VideoCapture(path)
    fps = info["fps"] or 30
    step = max(1, int(round(step_s * fps)))
    scores = []
    i = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if i % step == 0:
            ok, fr = cap.retrieve()
            if ok:
                scores.append(round(text_score(fr), 5))
        i += 1
    cap.release()
    share = _library_share(path)
    worst = max(scores) if scores else 1.0
    # The library's own measurement (_analysis.json next to the clip or in its parent folder) is the
    # authority: it was made to tell burned-in captions from scene content such as an open Quran page.
    # Our frame detector then only vetoes big captions; without a library measurement it is strict.
    clean = (share <= 0.004 and worst <= 0.03) if share is not None else worst <= 0.006
    return {"path": path, "duration": dur, "w": info["width"], "h": info["height"], "fps": info["fps"],
            "text_max": worst, "text_share_sidecar": share, "clean": bool(clean),
            "worst_t": round(scores.index(worst) * step_s, 2) if scores else None}


def scan(dirs, catalog_path):
    cat = jload(catalog_path) if os.path.exists(catalog_path) else {"clips": []}
    known = {c["path"]: c for c in cat["clips"]}
    for p in list_clips(dirs):
        if p in known:
            continue
        try:
            known[p] = scan_clip(p)
            print(f"  {'ok ' if known[p]['clean'] else 'TXT'} {os.path.basename(p)} text_max={known[p]['text_max']}")
        except Exception as e:
            print(f"  skip {p}: {e}")
    cat["clips"] = sorted(known.values(), key=lambda c: c["path"])
    jsave(catalog_path, cat)
    return cat


def _used(used_path):
    if not os.path.exists(used_path):
        return []
    d = jload(used_path)
    return d.get("used_clips", [])


def pick(catalog_path, analysis_path, used_path, out_plan, seed=None, prefer=None):
    cat = jload(catalog_path)
    A = jload(analysis_path)
    fps = A["probe"]["fps"]
    used = set(os.path.basename(u) for u in _used(used_path))
    rng = random.Random(seed)
    pool = [c for c in cat["clips"] if c["clean"] and os.path.basename(c["path"]) not in used]
    if len(pool) < len(A["shots"]):
        print(f"! only {len(pool)} unused clean clips for {len(A['shots'])} shots: cycling back to used clips")
        pool = [c for c in cat["clips"] if c["clean"]]
    rng.shuffle(pool)
    words = [w.strip().lower() for w in (prefer or "").split(",") if w.strip()]
    plan = {"clips": [], "seed": seed}
    taken = set()
    for s in A["shots"]:
        need = (s["end"] - s["start"]) / fps + 0.4
        cands = [c for c in pool if c["path"] not in taken and c["duration"] >= need]
        if words:
            cands.sort(key=lambda c: -sum(w in c["path"].lower() for w in words))
        if not cands:
            raise SystemExit(f"no clean unused clip long enough ({need:.2f}s) for shot {s['id']}")
        c = cands[0]
        taken.add(c["path"])
        start = round(rng.uniform(0.0, max(0.0, c["duration"] - need - 0.1)), 3)
        plan["clips"].append({"shot": s["id"], "path": c["path"], "start": start, "seconds": round(need, 3)})
    jsave(out_plan, plan)
    return plan


def commit(plan_path, used_path):
    plan = jload(plan_path)
    used = _used(used_path)
    for c in plan["clips"]:
        b = os.path.basename(c["path"])
        if b not in used:
            used.append(b)
    jsave(used_path, {"used_clips": used})
    return used


def contact_sheet(plan_path, out_path, cols=3):
    """start / middle / end frame of every chosen window, for the mandatory visual check."""
    plan = jload(plan_path)
    rows = []
    for c in plan["clips"]:
        cells = []
        for t in (c["start"], c["start"] + c["seconds"] / 2, c["start"] + c["seconds"] - 0.05):
            raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", c["path"], "-frames:v", "1",
                                  "-vf", "scale=240:426:force_original_aspect_ratio=increase,crop=240:426",
                                  "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
            img = np.frombuffer(raw, np.uint8)
            img = img.reshape(426, 240, 3) if img.size == 426 * 240 * 3 else np.zeros((426, 240, 3), np.uint8)
            cells.append(img)
        row = np.hstack(cells)
        cv2.putText(row, f"shot {c['shot']}: {os.path.basename(c['path'])[:40]}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (0, 255, 255), 1, cv2.LINE_AA)
        rows.append(row)
    from .common import imwrite
    imwrite(out_path, np.vstack(rows))
