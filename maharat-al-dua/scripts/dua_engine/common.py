"""Shared helpers for the Maharat Al-Dua engine: video I/O, geometry, compositing.

Everything is plain numpy + OpenCV + Pillow (RAQM) + ffmpeg. No network, no GPU.
Paths may contain Arabic: images are read/written with np.fromfile / imencode.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass

import cv2
import numpy as np

OUT_W, OUT_H = 1080, 1920


# ----------------------------------------------------------------- files / json
def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jsave(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=_np_default)


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def imread(p, flags=cv2.IMREAD_UNCHANGED):
    data = np.fromfile(p, dtype=np.uint8)
    return cv2.imdecode(data, flags)


def imwrite(p, img):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    ext = os.path.splitext(p)[1] or ".png"
    ok, buf = cv2.imencode(ext, img)
    if not ok:
        raise IOError(p)
    buf.tofile(p)


def md5_file(p, chunk=1 << 20):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


# ----------------------------------------------------------------- ffprobe / audio
def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
        capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    num, den = (int(x) for x in v["r_frame_rate"].split("/"))
    fps = num / den
    nb = int(v.get("nb_frames") or 0)
    dur = float(v.get("duration") or d["format"].get("duration") or 0)
    if not nb:
        nb = int(round(dur * fps))
    return {
        "width": int(v["width"]), "height": int(v["height"]), "fps": fps,
        "r_frame_rate": v["r_frame_rate"], "nb_frames": nb, "duration": dur,
        "vcodec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"),
        "audio": None if a is None else {
            "codec": a.get("codec_name"), "sample_rate": int(a.get("sample_rate", 0)),
            "channels": a.get("channels"), "bit_rate": a.get("bit_rate")},
    }


def extract_audio_copy(src, dst):
    """Stream-copy the audio (no re-encode); returns MD5 of the decoded PCM for later comparison."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-c:a", "copy", dst], check=True)
    return audio_pcm_md5(dst)


def audio_pcm_md5(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-map", "0:a:0", "-f", "md5", "-"],
                       capture_output=True, text=True)
    return r.stdout.strip().replace("MD5=", "") if r.returncode == 0 else None


# ----------------------------------------------------------------- frame reading
def read_all(path, scale=1.0, gray=False, max_frames=None):
    """Decode every frame (optionally downscaled). Returns uint8 array (N,H,W[,3])."""
    cap = cv2.VideoCapture(path)
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if scale != 1.0:
            fr = cv2.resize(fr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if gray:
            fr = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        frames.append(fr)
        if max_frames and len(frames) >= max_frames:
            break
    cap.release()
    return np.stack(frames)


class FrameCache:
    """Sequential decoder that keeps full-resolution frames for an index set (no random seeks:
    seeking in H.264 with OpenCV is not frame-exact)."""

    def __init__(self, path):
        self.path = path

    def get(self, indices):
        want = sorted(set(int(i) for i in indices))
        out, k = {}, 0
        cap = cv2.VideoCapture(self.path)
        i = 0
        while k < len(want):
            ok, fr = cap.read()
            if not ok:
                break
            if i == want[k]:
                out[i] = fr
                k += 1
            i += 1
        cap.release()
        return out


# ----------------------------------------------------------------- geometry
def sim_matrix(s, tx, ty, rot=0.0, cx=0.0, cy=0.0):
    """2x3 similarity: scale s and rotation rot (radians) about (cx,cy), then translate."""
    c, n = np.cos(rot) * s, np.sin(rot) * s
    return np.array([[c, -n, cx - c * cx + n * cy + tx],
                     [n, c, cy - n * cx - c * cy + ty]], np.float64)


def to33(m):
    return np.vstack([m, [0, 0, 1]])


def affine_to_sim(m):
    """Project a 2x3 affine to (scale, rotation, tx, ty) of the origin."""
    a, b = m[0, 0], m[1, 0]
    s = float(np.sqrt(abs(np.linalg.det(m[:, :2]))))
    rot = float(np.arctan2(b, a))
    return s, rot, float(m[0, 2]), float(m[1, 2])


# ----------------------------------------------------------------- compositing
def over_premul(dst_rgb, src_premul, src_a):
    """dst = src + (1-a) dst   (all float32, rgb in 0..255, a in 0..1)."""
    return src_premul + dst_rgb * (1.0 - src_a[..., None])


def warp_rgba(rgba_f, M, size):
    """Warp a float RGBA sprite (premultiplied inside) with 2x3 M (sprite -> dest coords).
    Returns premultiplied rgb and alpha at dest size (w,h)."""
    a = rgba_f[..., 3]
    prem = rgba_f[..., :3] * a[..., None]
    stack = np.dstack([prem, a]).astype(np.float32)
    # area-like quality when shrinking: pre-blur proportional to the shrink factor
    s = np.sqrt(abs(np.linalg.det(M[:, :2])))
    if s < 0.7:
        sig = 0.5 * (1.0 / s - 1.0)
        stack = cv2.GaussianBlur(stack, (0, 0), sig)
    out = cv2.warpAffine(stack, M, size, flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    out[..., 3] = np.clip(out[..., 3], 0, 1)
    out[..., :3] = np.clip(out[..., :3], 0, 255)
    return out[..., :3], out[..., 3]


def on_background(rgba_f, bg):
    """Composite a straight-alpha float RGBA sprite on a flat colour (tuple BGR) -> uint8."""
    a = rgba_f[..., 3:4]
    base = np.empty_like(rgba_f[..., :3])
    base[:] = bg
    return np.clip(rgba_f[..., :3] * a + base * (1 - a), 0, 255).astype(np.uint8)


def save_rgba(p, rgba_f):
    out = np.dstack([np.clip(rgba_f[..., :3], 0, 255), np.clip(rgba_f[..., 3:4] * 255, 0, 255)])
    imwrite(p, out.astype(np.uint8))


def load_rgba(p):
    im = imread(p).astype(np.float32)
    im[..., 3] /= 255.0
    return im


def label_png(img, text, color=(0, 140, 255)):
    img = img.copy()
    cv2.putText(img, text, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
    return img


@dataclass
class Box:
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def w(self):
        return self.x1 - self.x0

    @property
    def h(self):
        return self.y1 - self.y0

    def pad(self, p, W, H):
        return Box(max(0, self.x0 - p), max(0, self.y0 - p), min(W, self.x1 + p), min(H, self.y1 + p))

    def tolist(self):
        return [int(self.x0), int(self.y0), int(self.x1), int(self.y1)]
