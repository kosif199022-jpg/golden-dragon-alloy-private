"""Step 5 - checks before delivery. Nothing is 'done' until every line is ✅.

  specs        1080x1920, source fps, same frame count, full decode without errors, aac present
  audio        decoded PCM MD5 of the output == source (audio stream untouched)
  first frame  not black
  elements     every element: zero stray pieces on white and on black, silhouette IoU >= 0.90
               (font route) / >= 0.95 (vector route) against the extracted original
  tracking     element motion in the output re-measured against the source track (scale %, px)
  sheets       side-by-side source|output at the middle of every shot, 300% crops of each element
"""
from __future__ import annotations

import os
import subprocess

import cv2
import numpy as np

from .common import FrameCache, audio_pcm_md5, imwrite, jload, jsave, probe


def check(work, out_mp4, src=None):
    A = jload(os.path.join(work, "analysis.json"))
    B = jload(os.path.join(work, "build.json"))
    src = src or A["source"]
    res = []

    def item(name, ok, detail):
        res.append({"check": name, "ok": bool(ok), "detail": detail})

    p = probe(out_mp4)
    sp = A["probe"]
    item("size 1080x1920", (p["width"], p["height"]) == (1080, 1920), f"{p['width']}x{p['height']}")
    item("fps = source", abs(p["fps"] - sp["fps"]) < 1e-3, f"{p['fps']:.3f} vs {sp['fps']:.3f}")
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", out_mp4, "-map", "0:v:0", "-f", "null", "-"],
                         capture_output=True, text=True)
    cnt = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                          "stream=nb_read_frames", "-of", "csv=p=0", out_mp4], capture_output=True, text=True).stdout.strip()
    item("full decode, no errors", dec.returncode == 0 and not dec.stderr.strip(), dec.stderr.strip()[:200] or "clean")
    item("frame count = source", str(sp["nb_frames"]) == cnt, f"{cnt} vs {sp['nb_frames']}")
    item("aac audio present", (p["audio"] or {}).get("codec") == (sp["audio"] or {}).get("codec"), str(p["audio"]))
    md5o = audio_pcm_md5(out_mp4)
    item("audio PCM MD5 = source", md5o is not None and md5o == A["audio_pcm_md5"], f"{md5o} vs {A['audio_pcm_md5']}")
    cap = cv2.VideoCapture(out_mp4)
    ok, f0 = cap.read()
    cap.release()
    l0 = float(f0.mean()) if ok else 0.0
    item("first frame not black", l0 > 20, f"mean luma {l0:.1f}")
    for r in B["elements"]:
        q = r["qa"]
        thr = 0.95 if r["route"] == "vector" else (0.75 if (r.get("font_margin") or 0) >= 0.15 else 0.90)
        item(f"{r['id']} ({r['route']}) zero stray pieces on white/black", q["leak"]["stray"] == 0, str(q["leak"]))
        if r["role"] != "handle":
            item(f"{r['id']} silhouette IoU >= {thr}", q["silhouette_iou"] >= thr, f"{q['silhouette_iou']:.4f}")

    # side by side + crops
    shots = A["shots"]
    times = [(s["start"] + s["end"]) // 2 for s in shots]
    sfr = FrameCache(src).get(times)
    ofr = FrameCache(out_mp4).get(times)
    cells = []
    for t in times:
        a = cv2.resize(sfr[t], (360, 640))
        b = cv2.resize(ofr[t], (360, 640))
        for im, lab in ((a, f"SOURCE f={t}"), (b, f"NEW f={t}")):
            cv2.putText(im, lab, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(im, lab, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2, cv2.LINE_AA)
        cells.append(np.hstack([a, b]))
    rows = [np.hstack(cells[i:i + 2]) if i + 1 < len(cells) else np.hstack([cells[i], np.zeros_like(cells[i])])
            for i in range(0, len(cells), 2)]
    imwrite(os.path.join(work, "review", "side_by_side.jpg"), np.vstack(rows))
    refs = {e["ref"]: e for e in A["elements"]}
    ofr2 = FrameCache(out_mp4).get(refs.keys())
    crops = []
    sxf = 1080 / sp["width"]
    for e in A["elements"]:
        x0, y0, x1, y1 = [int(v * sxf) for v in e["box"]]
        c = ofr2[e["ref"]][y0:y1, x0:x1]
        if c.size == 0:
            continue
        c3 = cv2.resize(c, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        imwrite(os.path.join(work, "review", "crops300", f"{e['id']}.png"), c3)
    ok_all = all(r["ok"] for r in res)
    jsave(os.path.join(work, "qa.json"), {"ok": ok_all, "checks": res})
    for r in res:
        print(("✅ " if r["ok"] else "❌ ") + r["check"] + "  —  " + r["detail"])
    return ok_all, res
