"""dua_fast: fast building blocks for dua-reel compositing (measured on dua-job7b, see dua_fast.md).

The slow parts of the old per-reel compose scripts were full-frame work on text layers that cover a few
percent of the frame, unbalanced per-shot workers and recomputing things that are already cached.
Everything here produces the same pixels as the old full-frame code (checked: max |diff| <= 1 level).

    import dua_fast as DF
    lay = DF.Layer.from_png('L_line3.png')                # cropped, premultiplied, float32 (once)
    img = DF.put(img, lay, centre, s, dx, dy, op, blur)   # warp + blur + blend only inside the layer's box
    for fr in DF.clip_frames(path, start_s, n, 1080, 1920): ...   # one ffmpeg decode, Lanczos scale, pipe
    enc = DF.Encoder(out_mp4, 1080, 1920, 30); enc.write(img_u8); enc.close()   # raw frames -> x264 stdin
    grade = DF.LabGrade.from_json('grade3.json')         # cached per-shot CIELAB transfer (no re-measure)
    DF.run_parallel(fn, jobs, weights)                    # longest-first over all cores (nproc)
    with DF.timed('compose', log): ...                    # wall-clock per stage
    DF.cached(path, fn)                                   # json cache for font-match / vector / track results
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

LANCZOS_SCALE = "lanczos+accurate_rnd+full_chroma_int"


# ------------------------------------------------------------------------------------------------
# timing / caching
# ------------------------------------------------------------------------------------------------
@contextlib.contextmanager
def timed(name, log=None):
    """with timed('compose', log): ...  -> appends (name, seconds) to log and prints it"""
    t0 = time.perf_counter()
    yield
    dt = time.perf_counter() - t0
    if log is not None:
        log.append((name, round(dt, 2)))
    print(f"[time] {name}: {dt:.2f} s", flush=True)


def cached(path, fn, *a, **kw):
    """Return json at `path` if it exists, else compute fn(*a, **kw), store it and return it.
    Use it for font-match tables, traced vectors, ECC camera tracks and text tracks so a re-render
    of the same source never recomputes them."""
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text())
    r = fn(*a, **kw)
    p.write_text(json.dumps(r, ensure_ascii=False))
    return r


# ------------------------------------------------------------------------------------------------
# text layers: cropped + premultiplied once, transformed / blended only inside their box
# ------------------------------------------------------------------------------------------------
class Layer:
    """RGBA text layer kept as its bounding box: P (premultiplied BGR float32), A (alpha float32 HxWx1),
    x0,y0 its top-left in the full frame, W,H the full frame size."""

    def __init__(self, P, A, x0, y0, W, H):
        self.P, self.A, self.x0, self.y0, self.W, self.H = P, A, x0, y0, W, H

    @classmethod
    def from_rgba(cls, s, xcut=None, side=None, pad=2):
        """s: HxWx4 uint8/float (straight alpha, BGR). xcut/side: keep only x>=xcut ('r') or x<xcut ('l')."""
        s = s.astype(np.float32)
        H, W = s.shape[:2]
        a = s[..., 3] / 255
        if xcut is not None:
            m = np.zeros_like(a)
            if side == "r":
                m[:, xcut:] = 1
            else:
                m[:, :xcut] = 1
            a = a * m
        ys, xs = np.nonzero(a > 0)
        if len(xs) == 0:
            return cls(np.zeros((1, 1, 3), np.float32), np.zeros((1, 1, 1), np.float32), 0, 0, W, H)
        x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
        x1, y1 = min(W, xs.max() + 1 + pad), min(H, ys.max() + 1 + pad)
        A = a[y0:y1, x0:x1, None].copy()
        P = s[y0:y1, x0:x1, :3] * A
        return cls(np.ascontiguousarray(P), np.ascontiguousarray(A), int(x0), int(y0), W, H)

    @classmethod
    def from_png(cls, path, xcut=None, side=None):
        return cls.from_rgba(cv2.imread(str(path), cv2.IMREAD_UNCHANGED), xcut, side)


def _blur_radius(sigma):
    # cv2.GaussianBlur's automatic kernel for float images: ksize = round(sigma*4*2+1)|1
    return int(round(sigma * 4)) + 1 if sigma > 0 else 0


def put(img, lay: Layer, centre, s, dx, dy, op, blur, lanczos_margin=5):
    """Same result as warping the full-frame layer with
       M = [[s,0,cx-s*cx+dx],[0,s,cy-s*cy+dy]] (INTER_LANCZOS4), GaussianBlur(blur) if blur>0.3,
       then img = img*(1-A*op) + P*op  -- but only inside the transformed box. img is float32 HxWx3, modified in place."""
    if op <= 0.003:
        return img
    H, W = lay.H, lay.W
    h, w = lay.A.shape[:2]
    moved = abs(s - 1) > 1e-3 or abs(dx) > 0.3 or abs(dy) > 0.3
    r = _blur_radius(blur) if blur > 0.3 else 0
    if not moved and r == 0:
        X0, Y0 = lay.x0, lay.y0
        P, A = lay.P, lay.A
    else:
        cx, cy = centre
        tx, ty = cx - s * cx + dx, cy - s * cy + dy
        # destination box of the layer box, grown by the Lanczos support and the blur radius
        bx = np.array([lay.x0, lay.x0 + w]) * s + tx
        by = np.array([lay.y0, lay.y0 + h]) * s + ty
        m = lanczos_margin + r
        X0, X1 = int(max(0, np.floor(bx.min()) - m)), int(min(W, np.ceil(bx.max()) + m))
        Y0, Y1 = int(max(0, np.floor(by.min()) - m)), int(min(H, np.ceil(by.max()) + m))
        if X1 <= X0 or Y1 <= Y0:
            return img
        if moved:
            # full-frame map: out(x) = layer((x - t)/s); local: shift source by layer box and dest by region
            M = np.float32([[s, 0, s * lay.x0 + tx - X0], [0, s, s * lay.y0 + ty - Y0]])
            P = np.clip(cv2.warpAffine(lay.P, M, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LANCZOS4), 0, 255)
            A = np.clip(cv2.warpAffine(lay.A[..., 0], M, (X1 - X0, Y1 - Y0), flags=cv2.INTER_LANCZOS4), 0, 1)[..., None]
        else:
            P = np.zeros((Y1 - Y0, X1 - X0, 3), np.float32)
            A = np.zeros((Y1 - Y0, X1 - X0, 1), np.float32)
            P[lay.y0 - Y0:lay.y0 - Y0 + h, lay.x0 - X0:lay.x0 - X0 + w] = lay.P
            A[lay.y0 - Y0:lay.y0 - Y0 + h, lay.x0 - X0:lay.x0 - X0 + w] = lay.A
        if r:
            P = cv2.GaussianBlur(P, (0, 0), blur)
            A = cv2.GaussianBlur(A, (0, 0), blur)
            if A.ndim == 2:
                A = A[..., None]
    hh, ww = A.shape[:2]
    reg = img[Y0:Y0 + hh, X0:X0 + ww]
    reg *= (1 - A * op)
    reg += P * op
    return img


# ------------------------------------------------------------------------------------------------
# video in / out through pipes (no PNG frames on disk)
# ------------------------------------------------------------------------------------------------
def clip_frames(path, start, n, W, H, fps=30, scale_flags=LANCZOS_SCALE, chunk=1):
    """Yield n BGR uint8 frames of `path` from `start` s: fps conversion, cover-scale with Lanczos, centre
    crop, decoded once by one ffmpeg process and streamed (memory: one frame)."""
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-i", str(path), "-frames:v", str(n), "-vf",
           f"fps={fps},scale={W}:{H}:force_original_aspect_ratio=increase:flags={scale_flags},crop={W}:{H}",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=W * H * 3 * 4)
    nb = W * H * 3
    k = 0
    try:
        while k < n:
            b = p.stdout.read(nb)
            if len(b) < nb:
                break
            yield np.frombuffer(b, np.uint8).reshape(H, W, 3)
            k += 1
    finally:
        p.stdout.close()
        p.wait()
    if k != n:
        raise RuntimeError(f"{path}: got {k} frames, wanted {n}")


def source_frames(path, idx, W=None, H=None, flags="lanczos"):
    """Selected frames (by index) of a source video, one decode; optional scale."""
    sel = "+".join(f"eq(n\\,{i})" for i in idx)
    vf = f"select={sel}" + (f",scale={W}:{H}:flags={flags}" if W else "")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-fps_mode", "passthrough",
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    if W is None:
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                               "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout.strip().split(",")
        W, H = int(info[0]), int(info[1])
    return np.frombuffer(r, np.uint8).reshape(-1, H, W, 3)


class Encoder:
    """Raw BGR frames -> ffmpeg stdin -> x264 (CRF 16, preset slow, BT.709 tags by default)."""

    def __init__(self, out, W, H, fps=30, crf=16, preset="slow", x264params="keyint=60:min-keyint=1",
                 threads=None, extra=()):
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps),
               "-i", "-", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        if x264params:
            cmd += ["-x264-params", x264params]
        if threads:
            cmd += ["-threads", str(threads)]
        cmd += list(extra) + ["-r", str(fps), str(out)]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, bufsize=W * H * 3 * 2)

    def write(self, img_u8):
        self.p.stdin.write(memoryview(np.ascontiguousarray(img_u8)))

    def close(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("x264 encode failed")


# ------------------------------------------------------------------------------------------------
# grade / camera
# ------------------------------------------------------------------------------------------------
class LabGrade:
    """Per-shot CIELAB mean/sd transfer: lab' = (lab - clip_mean) * gain + clip_mean + shift (uint8 Lab, as cv2)."""

    def __init__(self, clip_mean, gain, shift):
        self.mc = np.asarray(clip_mean, np.float32)
        self.r = np.asarray(gain, np.float32)
        self.sh = np.asarray(shift, np.float32)
        # the transfer is per channel and Lab is quantised to uint8: a 256-entry LUT per channel is exact
        v = np.arange(256, dtype=np.float32)[:, None]
        self.lut = np.clip((v - self.mc) * self.r + self.mc + self.sh, 0, 255).astype(np.uint8)   # 256x3

    @classmethod
    def from_json(cls, path):
        g = json.loads(Path(path).read_text())
        return cls(g["clip_mean"], g["gain"], g["shift"])

    def __call__(self, img_f32):
        lab = cv2.cvtColor(np.clip(img_f32, 0, 255).astype(np.uint8), cv2.COLOR_BGR2LAB)
        lab = cv2.LUT(lab, self.lut.reshape(256, 1, 3))
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR).astype(np.float32)


def sim_matrix(tr, W, H):
    """[scale, angle_deg, dx, dy] about the frame centre -> 2x3 float32"""
    sc, ang, dx, dy = tr
    a = np.radians(ang)
    R = np.array([[sc * np.cos(a), -sc * np.sin(a)], [sc * np.sin(a), sc * np.cos(a)]])
    c = np.array([W / 2, H / 2])
    t = c + np.array([dx, dy]) - R @ c
    return np.hstack([R, t[:, None]]).astype(np.float32)


def cam_warp(fr, cur, prev, W, H, px_per_sample=6, max_samples=12):
    """Camera move with sub-frame motion blur (Lanczos4, reflect border), as in the dua compose scripts."""
    cur, prev = np.asarray(cur, float), np.asarray(prev, float)
    d = cur - prev
    mot = abs(d[0]) * 640 + abs(np.radians(d[1])) * 640 + np.hypot(d[2], d[3])
    J = int(np.clip(np.ceil(mot / px_per_sample), 1, max_samples))
    if J == 1:
        return cv2.warpAffine(fr, sim_matrix(cur, W, H), (W, H), flags=cv2.INTER_LANCZOS4,
                              borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    acc = np.zeros((H, W, 3), np.float32)
    for j in range(J):
        acc += cv2.warpAffine(fr, sim_matrix(cur - d * (j / J), W, H), (W, H), flags=cv2.INTER_LANCZOS4,
                              borderMode=cv2.BORDER_REFLECT_101)
    return acc / J


# ------------------------------------------------------------------------------------------------
# parallel
# ------------------------------------------------------------------------------------------------
def nproc():
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        return os.cpu_count() or 1


def run_parallel(fn, jobs, weights=None, procs=None):
    """Run fn(job) over all cores, longest job first (LPT) so one long shot does not finish last alone.
    Returns results in completion order."""
    import multiprocessing as mp
    order = sorted(range(len(jobs)), key=lambda i: -(weights[i] if weights else 1))
    procs = procs or nproc()
    with mp.get_context("fork").Pool(procs) as pool:
        return list(pool.imap_unordered(fn, [jobs[i] for i in order]))
