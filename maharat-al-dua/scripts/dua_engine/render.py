"""Step 4 - render the rebuilt reel at 1080x1920.

Per frame: new footage for the shot (Lanczos, cover-crop) moved with the SOURCE's measured camera
curve, the source's transitions replayed on the measured frames (cut, dip to black/white with the
measured luma curve, dissolve with the measured mix curve, fx with the measured blur curve), then every
element drawn from its clean representation through its own frame-by-frame track (scale, rotation,
shift, opacity). x264 CRF 16 -preset slow yuv420p, original audio stream-copied, same frame count.
"""
from __future__ import annotations

import math
import os
import subprocess

import cv2
import numpy as np

from . import build as buildmod
from .common import OUT_H, OUT_W, jload, probe


def log(*a):
    print(*a, flush=True)


class ClipReader:
    """Decode a clip once, Lanczos-scaled to cover (W*m, H*m), from `start` seconds."""

    def __init__(self, path, start, nframes, fps, margin):
        self.w, self.h = int(math.ceil(OUT_W * margin / 2) * 2), int(math.ceil(OUT_H * margin / 2) * 2)
        info = probe(path)
        dur = info["duration"]
        need = nframes / fps
        if start + need > dur:
            start = max(0.0, dur - need - 0.05)
        vf = (f"fps={fps},scale={self.w}:{self.h}:flags=lanczos:force_original_aspect_ratio=increase,"
              f"crop={self.w}:{self.h},setsar=1")
        cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", path, "-an", "-vf", vf,
               "-frames:v", str(nframes), "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        fr = np.frombuffer(raw, np.uint8)
        n = len(fr) // (self.w * self.h * 3)
        self.frames = fr[: n * self.w * self.h * 3].reshape(n, self.h, self.w, 3)
        self.start = start

    def get(self, i):
        i = int(np.clip(i, 0, len(self.frames) - 1))
        return self.frames[i]


def _cam_matrix(cam, sx, big_w, big_h):
    s, rot, tx, ty = cam
    # map big (centred) frame -> output: centre-align, then the measured similarity about the centre
    cxb, cyb = big_w / 2, big_h / 2
    cxo, cyo = OUT_W / 2, OUT_H / 2
    c, n = math.cos(rot) * s, math.sin(rot) * s
    M = np.array([[c, -n, 0], [n, c, 0]], np.float64)
    M[:, 2] = np.array([cxo + tx * sx, cyo + ty * sx]) - M[:, :2] @ np.array([cxb, cyb])
    return M


def render(work, plan_path, out_path, crf=16, preset="slow", limit=None):
    A = jload(os.path.join(work, "analysis.json"))
    B = jload(os.path.join(work, "build.json"))
    P = jload(plan_path)
    el_dir = os.path.join(work, "elements")
    info = A["probe"]
    W0, H0, fps, N = info["width"], info["height"], info["fps"], info["nb_frames"]
    N = len(A["camera"])
    sx = OUT_W / W0
    shots = A["shots"]
    trans = A["transitions"]
    cam = A["camera"]

    # dissolve windows need both clips: extend decode ranges
    ext_pre = {s["id"]: 0 for s in shots}
    ext_post = {s["id"]: 0 for s in shots}
    for t in trans:
        if t["kind"] == "dissolve":
            for i, s in enumerate(shots):
                if s["start"] == t["at"] and i > 0:
                    ext_pre[s["id"]] = t["at"] - t["a"]
                    ext_post[shots[i - 1]["id"]] = t["b"] - t["at"] + 1
    margin = 1.0
    for s in shots:
        for f in range(s["start"], s["end"]):
            sc, _, tx, ty = cam[f]
            need = max(1.0 / max(sc, 1e-3), 1.0) + 2 * max(abs(tx), abs(ty)) * sx / OUT_W
            margin = max(margin, need)
    margin = min(1.6, margin * 1.02)
    readers = {}
    by_id = {c["shot"]: c for c in P["clips"]}
    for s in shots:
        c = by_id[s["id"]]
        n = s["end"] - s["start"] + ext_pre[s["id"]] + ext_post[s["id"]]
        start = max(0.0, float(c.get("start", 0.0)) - ext_pre[s["id"]] / fps)
        readers[s["id"]] = ClipReader(c["path"], start, n, fps, margin)
        log(f"  shot {s['id']}: {os.path.basename(c['path'])} from {start:.2f}s ({n} frames)")

    def shot_of(f):
        for s in shots:
            if s["start"] <= f < s["end"]:
                return s
        return shots[-1]

    def bg_frame(s, f):
        r = readers[s["id"]]
        i = f - s["start"] + ext_pre[s["id"]]
        base = r.get(i).astype(np.float32)
        # camera: measured curve relative to the shot's first frame; outside the shot hold the edge value
        cf = cam[int(np.clip(f, s["start"], s["end"] - 1))]
        M = _cam_matrix(cf, sx, r.w, r.h)
        return cv2.warpAffine(base, M, (OUT_W, OUT_H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)

    # transitions per frame
    gain = {}
    mix = {}
    blur = {}
    for t in trans:
        if t["kind"] in ("dip_black", "dip_white"):
            for k, g in zip(range(t["out0"], t["in1"] + 1), t["gain"]):
                gain[k] = (t["kind"], g)
        elif t["kind"] == "dissolve":
            for k, al in zip(range(t["a"], t["b"] + 1), t["alpha"]):
                mix[k] = (t, float(np.clip(al, 0, 1)))
        elif t["kind"] == "fx":
            for k, b in zip(range(t["a"], t["b"] + 1), t["blur"]):
                blur[k] = b

    # sprites: one resolution per element, enough for its largest on-screen scale
    sprites = {}
    for rep in B["elements"]:
        m = next(e for e in A["elements"] if e["id"] == rep["id"])
        smax = max([v["s"] for v in m["track"].values() if v["visible"]] or [1.0])
        k_out = 1.0 if rep["route"] == "sprite" else float(np.clip(math.ceil(sx * smax / rep["grid_k"] * 1.25 * 4) / 4, 1, 6))
        spr = buildmod.make_sprite(rep, k_out, el_dir)
        sprites[rep["id"]] = (spr, k_out, m)

    def overlay(frame, f, phase, g=1.0):
        """phase 'pre': elements that follow a global dip (drawn before the gain, opacity/g);
        phase 'post': elements independent of the dip (drawn after it) and all frames without a dip."""
        for rid, (spr, k_out, m) in sprites.items():
            v = m["track"].get(str(f))
            if not v or not v["visible"] or v["opacity"] <= 0.003:
                continue
            op = v["opacity"]
            follows = g < 0.97 and abs(op - g) < 0.15
            if phase == "pre" and not follows:
                continue
            if phase == "post" and follows:
                continue
            if follows:
                op = float(np.clip(op / max(g, 1e-3), 0, 1))
            rep = next(r for r in B["elements"] if r["id"] == rid)
            K = rep["grid_k"]
            cx0, cy0 = rep["canvas"][:2]
            bx0, by0 = m["box"][:2]
            # sprite px -> grid -> ref source -> frame source -> output
            P_ = np.array([[1 / k_out, 0, (0.5 / k_out) - 0.5 + cx0], [0, 1 / k_out, (0.5 / k_out) - 0.5 + cy0], [0, 0, 1]])
            G = np.array([[1 / K, 0, bx0 + 0.5 / K - 0.5], [0, 1 / K, by0 + 0.5 / K - 0.5], [0, 0, 1]])
            Mt = np.vstack([np.array(v["M"], np.float64), [0, 0, 1]])
            S = np.array([[sx, 0, 0.5 * sx - 0.5], [0, sx, 0.5 * sx - 0.5], [0, 0, 1]])
            Aff = (S @ Mt @ G @ P_)[:2]
            prem, a = _warp(spr, Aff)
            a = a * op
            prem = prem * op
            frame = prem + frame * (1 - a[..., None])
        return frame

    total = N if limit is None else min(N, limit)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUT_W}x{OUT_H}",
           "-r", info["r_frame_rate"], "-i", "-", "-i", A["source"], "-map", "0:v:0", "-map", "1:a:0?",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int,format=yuv420p",
           "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
           # explicit BT.709 tags: players show the true colours and the outro (dua_outro.py) mirrors them,
           # so its H.264 parameter sets match and the reel is joined without re-encoding
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
           "-c:a", "copy", "-frames:v", str(total), "-movflags", "+faststart", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(total):
        s = shot_of(f)
        if f in mix:
            t, al = mix[f]
            idx = next(i for i, x in enumerate(shots) if x["start"] == t["at"])
            prev_s, next_s = shots[idx - 1], shots[idx]
            fr = (1 - al) * bg_frame(prev_s, f) + al * bg_frame(next_s, f)
        else:
            fr = bg_frame(s, f)
        if f in blur and blur[f] > 0.02:
            fr = cv2.GaussianBlur(fr, (0, 0), 1 + 14 * blur[f])
        g = 1.0
        if f in gain:
            kind, g = gain[f]
            if kind == "dip_black":
                g = float(np.clip(g, 0, 1))
                fr = overlay(fr, f, "pre", g)
                fr = fr * g
            else:
                w = float(np.clip(g - 1.0, 0, 1)) if g > 1 else 0.0
                fr = fr * (1 - w) + 255 * w
                g = 1.0
        fr = overlay(fr, f, "post", g)
        proc.stdin.write(np.clip(fr + 0.5, 0, 255).astype(np.uint8).tobytes())
        if f % 60 == 0:
            log(f"  frame {f}/{total}")
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    log(f"rendered {out_path}")
    return out_path


def _warp(spr, Aff):
    a = spr[..., 3]
    prem = np.dstack([spr[..., :3] * a[..., None], a]).astype(np.float32)
    s = math.sqrt(abs(np.linalg.det(Aff[:, :2])))
    if s < 0.75:
        prem = cv2.GaussianBlur(prem, (0, 0), 0.45 * (1 / s - 1) + 1e-3)
    out = cv2.warpAffine(prem, Aff, (OUT_W, OUT_H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return out[..., :3], np.clip(out[..., 3], 0, 1)
