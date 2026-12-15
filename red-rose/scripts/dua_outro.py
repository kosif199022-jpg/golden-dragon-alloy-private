#!/usr/bin/env python3
"""dua_outro.py: the owner's "follow me on TikTok" motion-graphics outro for every dua reel.

Subcommands
  avatar  cut the circular avatar out of the owner's TikTok profile screenshot (local, private file)
  render  render the outro alone as an MP4 (H.264 + AAC)
  append  render the outro to match a reel and join it to the reel without re-encoding the reel
  verify  check a joined file: reel audio/video packets byte-identical, 0 decode errors, size/fps,
          durations, A/V offset at the join

The reel's packets are never re-encoded: `append` uses the concat demuxer with `-c copy`.
The outro video is x264 with the reel's own settings (so the H.264 parameter sets match),
the outro audio is a short synthesized AAC segment (soft whoosh, soft pop, soft chime) at the
reel's AAC core configuration. Only numpy, scipy, Pillow (with libraqm), OpenCV and ffmpeg.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None

# ----------------------------------------------------------------------------------------------
# defaults
# ----------------------------------------------------------------------------------------------
BRAND_DIR = Path(os.environ.get("ELKOSIF_BRAND_DIR", "/home/user/rr-lib/brand"))
FONTS_DIR = Path(os.environ.get("RR_FONTS_DIR", "/home/user/rr-lib/fonts/fonts-library-v1/_extracted"))
DEFAULT_AVATAR = BRAND_DIR / "elkosif_avatar.png"
DEFAULT_SCREENSHOT = BRAND_DIR / "elkosif_profile_screenshot.jpg"

NAME = "Mahmoud Elkosif"
HANDLE = "@elkosif"
CTA = "تابعني على تيك توك"
SUB = "لو الدعاء لمس قلبك"
BTN_AR = "متابعة"
BTN_EN = "Follow"
DONE_AR = "تمت المتابعة"
FOLLOWERS_WORD = "متابع"
COUNTER = ["726K", "726.1K", "726.2K", "726.3K"]

CYAN = (0x25, 0xF4, 0xEE)
PINK = (0xFE, 0x2C, 0x55)
GREY_BTN = (62, 62, 70)

FONT_FILES = {
    "latin": "SomarSans-ExtraBold.ttf",
    "latin_bold": "SomarSans-Bold.ttf",
    "cta": "LamaSans-ExtraBold.ttf",
    "ar": "SomarSans-Bold.ttf",
    "btn": "SomarSans-ExtraBold.ttf",
}

SS = 2  # supersampling of the foreground layer


# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------
def run(cmd, **kw):
    kw.setdefault("check", True)
    return subprocess.run(cmd, **kw)


def ffprobe_json(path, *args):
    out = run(["ffprobe", "-v", "error", "-of", "json", *args, str(path)], capture_output=True, text=True).stdout
    return json.loads(out)


def clamp01(x):
    return max(0.0, min(1.0, x))


def seg(t, a, b):
    """0..1 progress of t inside [a, b]."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp01((t - a) / (b - a))


def ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def ease_in_out_cubic(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_in_cubic(p):
    return p ** 3


def smoothstep(p):
    p = clamp01(p)
    return p * p * (3 - 2 * p)


def spring(t, freq=2.0, zeta=0.45):
    """Damped spring step response, 0 at t<=0, overshoots, settles to 1."""
    if t <= 0:
        return 0.0
    w = 2 * math.pi * freq
    if zeta >= 1:
        return 1 - math.exp(-w * t) * (1 + w * t)
    wd = w * math.sqrt(1 - zeta * zeta)
    return 1 - math.exp(-zeta * w * t) * (math.cos(wd * t) + zeta * w / wd * math.sin(wd * t))


def find_font(name: str, fonts_dir: Path) -> Path:
    hits = sorted(fonts_dir.rglob(name))
    if not hits:
        raise SystemExit(f"font not found: {name} under {fonts_dir}")
    std = [h for h in hits if "Standard" in str(h)]
    return (std or hits)[0]


def rgba_paste(dst: Image.Image, src: Image.Image, x: float, y: float, alpha: float = 1.0):
    """alpha_composite src onto dst with its top-left at (x, y), clipped, with an extra opacity."""
    if alpha <= 0.002:
        return
    if alpha < 0.999:
        a = src.getchannel("A").point(lambda v: int(v * alpha + 0.5))
        src = src.copy()
        src.putalpha(a)
    xi, yi = int(round(x)), int(round(y))
    W, H = dst.size
    w, h = src.size
    if xi >= W or yi >= H or xi + w <= 0 or yi + h <= 0:
        return
    cx0, cy0 = max(0, -xi), max(0, -yi)
    cx1, cy1 = min(w, W - xi), min(h, H - yi)
    if (cx0, cy0, cx1, cy1) != (0, 0, w, h):
        src = src.crop((cx0, cy0, cx1, cy1))
    dst.alpha_composite(src, (xi + cx0, yi + cy0))


def np_rgba(rgb, alpha):
    """float rgb (h,w,3 0..255) + alpha (h,w 0..1) -> PIL RGBA."""
    a = np.clip(alpha, 0, 1)
    arr = np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def vector_sprite(draw_fn, w, h, k=8):
    """Draw with PIL at k x resolution in a callback (draw, k) and box-downsample: clean AA vectors."""
    big = Image.new("RGBA", (int(w * k), int(h * k)), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(big), k, big)
    return big.convert("RGBa").resize((int(w), int(h)), Image.BOX).convert("RGBA")


def heart_points(cx, cy, size, n=160):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    x = 16 * np.sin(t) ** 3
    y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
    s = size / 34.0
    return [(cx + a * s, cy + (b + 1.5) * s) for a, b in zip(x, y)]


def shadow_of(sprite: Image.Image, blur: float, opacity: float, pad: int):
    a = sprite.getchannel("A")
    W, H = sprite.size
    big = Image.new("L", (W + 2 * pad, H + 2 * pad), 0)
    big.paste(a, (pad, pad))
    big = big.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * opacity))
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.putalpha(big)
    return out


# ----------------------------------------------------------------------------------------------
# avatar extraction (owner's private photo: stays local)
# ----------------------------------------------------------------------------------------------
def cmd_avatar(a):
    if cv2 is None:
        raise SystemExit("OpenCV (cv2) is needed for the avatar cut")
    src = np.asarray(Image.open(a.screenshot).convert("RGB"))
    H, W, _ = src.shape
    pcx, pcy, pR = a.photo_cx, a.photo_cy, a.photo_r          # the photo disc in the screenshot
    cx, cy, R = a.cx, a.cy, a.r                                # the disc we keep (tighter, lower)
    bx, by, br = a.badge_x, a.badge_y, a.badge_r              # blue "+" badge with its white rim
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    L = src.astype(np.float32).mean(2)
    # "What's up?" bubble: everything above its lowest bright row, per column
    bub = np.zeros((H, W), bool)
    top = int(pcy - pR) - 25
    x0d, y0d, x1d, y1d = a.dots_box
    for x in range(int(cx - R) - 3, int(cx + R) + 4):
        lim = y0d + 4 if x0d <= x < x1d else int(pcy - pR * 0.25)   # the thought dots are masked on their own
        col = np.nonzero(L[top:lim, x] > 200)[0]
        if len(col):
            bub[: top + col.max() + 1, x] = True
    bub = cv2.dilate(bub.astype(np.uint8), np.ones((13, 13), np.uint8)).astype(bool)
    dots = np.zeros((H, W), bool)
    dots[y0d:y1d, x0d:x1d] = L[y0d:y1d, x0d:x1d] > 150
    dots = cv2.dilate(dots.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    bub |= dots
    badge = np.hypot(xx - bx, yy - by) < br
    outside = np.hypot(xx - pcx, yy - pcy) > pR - 2.5
    m8 = (bub | badge | outside).astype(np.uint8) * 255
    img = cv2.cvtColor(cv2.inpaint(cv2.cvtColor(src, cv2.COLOR_RGB2BGR), m8, 15, cv2.INPAINT_TELEA), cv2.COLOR_BGR2RGB)
    f = img.astype(np.float32)
    f = np.where(m8[..., None] > 0, cv2.GaussianBlur(f, (0, 0), 5), f)
    rng = np.random.default_rng(7)
    g = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.2) * 6
    f = np.where(m8[..., None] > 0, f + g[..., None], f)
    # the thought-bubble dots sit just above the hair: refill them with sky from the right
    dz = np.zeros((H, W), bool)
    dz[a.dots_box[1]:a.dots_box[3], a.dots_box[0]:a.dots_box[2]] = True
    dz &= m8 > 0
    dzf = np.clip(cv2.GaussianBlur(dz.astype(np.float32), (0, 0), 2.0) * 2, 0, 1)[..., None]
    f = f * (1 - dzf) + np.roll(f, -52, axis=1) * dzf
    # badge: match the surrounding dark-sea level and borrow wave detail from the strip above it
    photo = np.hypot(xx - pcx, yy - pcy) < pR - 4
    ann = (np.hypot(xx - bx, yy - by) > br + 2) & (np.hypot(xx - bx, yy - by) < br + 28) & photo & (yy > by - 40)
    bmask = badge & photo
    if ann.any() and bmask.any():
        ref = np.median(src[ann].astype(np.float32), axis=0)
        cur = np.median(f[bmask], axis=0)
        fs = f.copy()
        fs[bmask] = f[bmask] * (ref / np.maximum(cur, 1))
        sf = src.astype(np.float32)
        det = sf - cv2.GaussianBlur(sf, (0, 0), 3)
        tile = np.zeros_like(det)
        y0 = int(by - br)
        for y in range(y0, min(H, int(by + br) + 2)):
            tile[y] = det[int(by - br - 38) + ((y - y0) % 40)]
        fs[bmask] += tile[bmask] * 0.8
        fs[bmask] = cv2.GaussianBlur(fs, (0, 0), 0.6)[bmask]
        fe = cv2.GaussianBlur(bmask.astype(np.float32), (0, 0), 2.5)[..., None]
        f = f * (1 - fe) + fs * fe
    # feather the fill boundary so no seam line survives the upscale + sharpen
    mk = (bub & ~outside).astype(np.float32)          # only the bubble edge (the badge fill has its own feather)
    band = cv2.GaussianBlur(mk, (0, 0), 2.5)
    band = np.clip(1 - np.abs(band - 0.5) * 2, 0, 1)[..., None]
    f = f * (1 - band) + cv2.GaussianBlur(f, (0, 0), 2.0) * band
    img = np.clip(f, 0, 255).astype(np.uint8)
    s = int(2 * R + 10)
    x0, y0 = int(round(cx - s / 2)), int(round(cy - s / 2))
    crop = Image.fromarray(img).crop((x0, y0, x0 + s, y0 + s))
    N = a.size
    up = crop.resize((N, N), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2.0, percent=55, threshold=2))
    k = N / s
    Y, X = np.mgrid[0:N, 0:N]
    dd = np.hypot(X + 0.5 - (cx - x0) * k, Y + 0.5 - (cy - y0) * k)
    al = np.clip((R - 1.0) * k - dd + 0.5, 0, 1)
    out = np.dstack([np.asarray(up), (al * 255).astype(np.uint8)])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(out, "RGBA").save(a.out)
    print(json.dumps({"avatar": str(a.out), "size": N, "photo_disc": [pcx, pcy, pR], "kept_disc": [cx, cy, R]}))


# ----------------------------------------------------------------------------------------------
# the outro scene
# ----------------------------------------------------------------------------------------------
@dataclass
class Opts:
    W: int = 1080
    H: int = 1920
    fps: float = 30.0
    seconds: float = 3.0
    avatar: Path = DEFAULT_AVATAR
    name: str = NAME
    handle: str = HANDLE
    fonts_dir: Path = FONTS_DIR
    tap: float = 1.9  # the follow tap (s)


class Outro:
    """All timings are in seconds; all layout numbers are in design units of a 1080x1920 frame."""

    def __init__(self, o: Opts, bg_rgb: np.ndarray | None, motion: dict | None = None):
        if not features.check("raqm"):
            raise SystemExit("Pillow needs libraqm for Arabic shaping (features.check('raqm') is False)")
        self.o = o
        self.W, self.H = o.W, o.H
        self.S = min(o.W / 1080.0, o.H / 1920.0)
        self.ox = (o.W - 1080 * self.S) / 2
        self.oy = (o.H - 1920 * self.S) / 2
        self.R = self.S * SS  # design unit -> foreground pixels
        self.tap = o.tap
        self.end = o.seconds
        fd = o.fonts_dir
        self.fp = {k: find_font(v, fd) for k, v in FONT_FILES.items()}
        self.motion = motion or {"angle": 0.0, "scale": 1.0, "cx": o.W / 2, "cy": o.H / 2}
        self._bg_init(bg_rgb)
        self._build_sprites()

    # -- coordinates
    def X(self, du):
        return (self.ox / self.S + du) * self.R

    def Y(self, du):
        return (self.oy / self.S + du) * self.R

    def font(self, key, size_du):
        return _font(str(self.fp[key]), max(4, int(round(size_du * self.R))))

    # -- background ---------------------------------------------------------------------------
    def _bg_init(self, bg):
        W, H = self.W, self.H
        if bg is None:  # a calm dark gradient when there is no reel frame
            yy = np.linspace(0, 1, H)[:, None, None]
            bg = (np.array([28, 30, 38]) * (1 - yy) + np.array([12, 12, 16]) * yy) * np.ones((1, W, 1))
        bg = bg.astype(np.float32)
        if bg.shape[:2] != (H, W):
            bg = cv2.resize(bg, (W, H), interpolation=cv2.INTER_LANCZOS4)
        self.base = bg
        self.whip = 0.40
        kend = self.whip * self.o.fps + 1
        sig = 34 * self.S
        blur = cv2.GaussianBlur(self._pose(bg, kend, 1.10), (0, 0), sig)
        # keep the reel's colour mood: blur, darken, a touch less saturated, gentle vignette
        lum = blur.mean(2, keepdims=True)
        blur = lum + (blur - lum) * 0.85
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W * 0.75), (yy - H * 0.45) / (H * 0.62))
        vig = np.clip(1.0 - 0.55 * r ** 2, 0.35, 1.0)[..., None]
        self.bg_blur = blur * 0.40 * vig
        # soft bokeh motes (calm, low alpha) that drift upward
        rng = np.random.default_rng(11)
        self.motes = [(rng.uniform(80, 1000), rng.uniform(250, 1750), rng.uniform(10, 26), rng.uniform(0.05, 0.12),
                       rng.uniform(8, 22)) for _ in range(9)]

    def _zoom(self, img, scale, cx=None, cy=None):
        H, W = img.shape[:2]
        cx = W / 2 if cx is None else cx
        cy = H * 0.45 if cy is None else cy
        M = np.float32([[scale, 0, cx * (1 - scale)], [0, scale, cy * (1 - scale)]])
        return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # the reel's own last camera move (e.g. a spin transition) carries on into the outro and eases out
    DECAY = 0.84  # per frame

    def _cum(self, k):
        d = self.DECAY
        return (1 - d ** k) / (1 - d) if k > 0 else 0.0   # first step = the reel's full per-frame move

    def _pose(self, img, k, zoom, extra_zoom=1.0):
        m = self.motion
        c = self._cum(k)
        ang = m["angle"] * c
        sc = (m["scale"] ** c) * zoom * extra_zoom
        M = cv2.getRotationMatrix2D((m["cx"], m["cy"]), ang, sc)
        return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def background(self, t):
        fps = self.o.fps
        wp = self.whip
        k = t * fps + 1                     # outro frame 0 is one reel-frame step past the reel's last frame
        p = clamp01(k / (wp * fps))
        if p < 1.0:
            mix = smoothstep(seg(p, 0.15, 0.95))
            w = math.sin(math.pi * p) ** 1.5          # whip strength, peaks mid-way
            zoom = 1.0 + 0.10 * ease_in_out_cubic(p)
            n = 12
            acc = np.zeros_like(self.base)
            for i in range(n):  # motion blur over the frame interval + radial zoom blur
                ki = k - 1 + (i + 0.5) / n
                acc += self._pose(self.base, ki, zoom, 1 + 0.16 * w * i / (n - 1))
            img = acc / n
            img = img * (1 - mix) + self.bg_blur * mix
            k = int(2 * round(40 * w * self.S) + 1)   # plus a little horizontal whip smear at the peak
            if k > 3:
                img = cv2.blur(img, (k, 1))
            img = img * (1 - 0.10 * w) + 255 * 0.10 * w * 0.35
        else:
            drift = 1.10 + 0.035 * ease_in_out_cubic(seg(t, wp, self.end))
            img = self._zoom(self.bg_blur, drift)
        # motes
        if t > 0.25:
            a_in = smoothstep(seg(t, 0.25, 0.9))
            for (x, y, r, al, sp) in self.motes:
                yy = y - sp * t * 3
                cxp, cyp = self.ox + x * self.S, self.oy + yy * self.S
                rr = r * self.S
                x0, x1 = int(max(0, cxp - 3 * rr)), int(min(self.W, cxp + 3 * rr))
                y0, y1 = int(max(0, cyp - 3 * rr)), int(min(self.H, cyp + 3 * rr))
                if x1 <= x0 or y1 <= y0:
                    continue
                gy, gx = np.mgrid[y0:y1, x0:x1]
                d = np.exp(-((gx - cxp) ** 2 + (gy - cyp) ** 2) / (2 * rr * rr))[..., None]
                img[y0:y1, x0:x1] += (255 - img[y0:y1, x0:x1]) * d * al * a_in
        return img

    # -- sprites ------------------------------------------------------------------------------
    def _text_sprite(self, text, key, size_du, fill=(255, 255, 255), rtl=False, pad=None):
        f = self.font(key, size_du)
        pad = int(size_du * self.R * 0.35) if pad is None else pad
        kw = dict(direction="rtl", language="ar") if rtl else dict(direction="ltr", language="en")
        x0, y0, x1, y1 = f.getbbox(text, anchor="ls", **kw)
        asc, desc = f.getmetrics()
        w = int(x1 - x0 + 2 * pad)
        h = int(asc + desc + 2 * pad)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((pad - x0, pad + asc), text, font=f, fill=fill + (255,), anchor="ls", **kw)
        # baseline at y = pad + asc ; ink starts at x = pad
        return im, pad, pad + asc, (x1 - x0)

    def _build_sprites(self):
        R = self.R
        # avatar
        av = Image.open(self.o.avatar).convert("RGBA")
        self.av_r = 168.0                      # photo radius (du)
        d = int(round(2 * self.av_r * R))
        self.avatar = av.resize((d, d), Image.LANCZOS)
        self.av_c = (540.0, 560.0)
        # name per letter
        name = self.o.name
        f = self.font("latin", 78)
        self.name_letters = []
        total = f.getlength(name)
        for i, ch in enumerate(name):
            if ch == " ":
                continue
            xoff = f.getlength(name[:i])
            sp, padx, base, _ = self._text_sprite(ch, "latin", 78)
            self.name_letters.append((sp, xoff, padx, base))
        self.name_w = total
        self.name_full = self._text_sprite(name, "latin", 78)
        self.name_shadow = shadow_of(self.name_full[0], 10 * R, 0.55, int(24 * R))
        # handle per letter
        hf = self.font("latin_bold", 50)
        self.handle_letters = []
        for i, ch in enumerate(self.o.handle):
            sp, padx, base, _ = self._text_sprite(ch, "latin_bold", 50, fill=(236, 236, 240))
            self.handle_letters.append((sp, hf.getlength(self.o.handle[:i]), padx, base))
        self.handle_w = hf.getlength(self.o.handle)
        self.logo_layers = self._tiktok_logo(58)
        # followers counter
        self.counter = [self._text_sprite(s, "latin_bold", 38, fill=(205, 205, 212)) for s in COUNTER]
        self.counter_word = self._text_sprite(FOLLOWERS_WORD, "ar", 38, fill=(205, 205, 212), rtl=True)
        # CTA per word (visual order: first word rightmost)
        self.cta_words = []
        for wtxt in CTA.split(" "):
            self.cta_words.append(self._text_sprite(wtxt, "cta", 92, fill=(255, 255, 255), rtl=True))
        cf = self.font("cta", 92)
        self.cta_space = cf.getlength(" ", direction="rtl", language="ar") * 1.05
        self.cta_w = sum(w[3] for w in self.cta_words) + self.cta_space * (len(self.cta_words) - 1)
        self.cta_full = self._text_sprite(CTA, "cta", 92, rtl=True)
        full = self.cta_full[0]
        self.cta_shadow = shadow_of(full, 14 * R, 0.6, int(30 * R))
        # sub line + drawn heart
        self.sub = self._text_sprite(SUB, "ar", 50, fill=(238, 234, 230), rtl=True)
        self.sub_shadow = shadow_of(self.sub[0], 9 * R, 0.5, int(20 * R))
        self.heart_white = self._heart(44, (255, 255, 255))
        # button labels
        self.btn_ar = self._text_sprite(BTN_AR, "btn", 46, rtl=True)
        self.btn_en = self._text_sprite(BTN_EN, "btn", 42)
        self.done_ar = self._text_sprite(DONE_AR, "btn", 44, rtl=True)
        self.check = self._check(40)
        self.plus_badge, self.check_badge = self._avatar_badges(34)
        # hand
        self.hand, self.hand_tip = self._hand(150)
        self.hand_shadow = shadow_of(self.hand, 10 * R, 0.45, int(30 * R))
        # hearts for the burst
        self.burst_hearts = [self._heart(40, c) for c in (PINK, (255, 255, 255), CYAN, (255, 120, 150))]
        rng = np.random.default_rng(3)
        self.particles = []
        for i in range(16):
            ang = math.radians(rng.uniform(-165, -15))
            spd = rng.uniform(300, 560)
            self.particles.append(dict(vx=math.cos(ang) * spd, vy=math.sin(ang) * spd, size=rng.uniform(0.45, 0.95),
                                       rot=rng.uniform(-30, 30), spin=rng.uniform(-90, 90), col=i % 4,
                                       life=rng.uniform(0.38, 0.56), delay=rng.uniform(0, 0.05)))

    def _heart(self, size_du, col):
        s = size_du * self.R
        pad = s * 0.25
        w = h = s + 2 * pad

        def draw(dr, k, _):
            dr.polygon(heart_points(w * k / 2, h * k / 2, s * k), fill=col + (255,))
        return vector_sprite(draw, w, h)

    def _check(self, size_du, col=(255, 255, 255)):
        s = size_du * self.R
        w = h = s * 1.2

        def draw(dr, k, _):
            pts = [(0.18 * w * k, 0.52 * h * k), (0.42 * w * k, 0.74 * h * k), (0.84 * w * k, 0.28 * h * k)]
            lw = int(0.13 * s * k)
            dr.line(pts, fill=col + (255,), width=lw, joint="curve")
            for p in (pts[0], pts[-1]):
                dr.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=col + (255,))
        return vector_sprite(draw, w, h)

    def _avatar_badges(self, r_du):
        r = r_du * self.R
        w = h = 2 * r + 4

        def plus(dr, k, _):
            c = w * k / 2
            dr.ellipse([c - r * k, c - r * k, c + r * k, c + r * k], fill=(255, 255, 255, 255))
            rr = (r - 0.16 * r) * k
            dr.ellipse([c - rr, c - rr, c + rr, c + rr], fill=PINK + (255,))
            a, b = 0.46 * r * k, 0.085 * r * k
            dr.rounded_rectangle([c - a, c - b, c + a, c + b], radius=b, fill=(255, 255, 255, 255))
            dr.rounded_rectangle([c - b, c - a, c + b, c + a], radius=b, fill=(255, 255, 255, 255))

        def chk(dr, k, _):
            c = w * k / 2
            dr.ellipse([c - r * k, c - r * k, c + r * k, c + r * k], fill=(255, 255, 255, 255))
            rr = (r - 0.16 * r) * k
            dr.ellipse([c - rr, c - rr, c + rr, c + rr], fill=(70, 70, 78, 255))
            pts = [(c - 0.40 * r * k, c + 0.02 * r * k), (c - 0.10 * r * k, c + 0.30 * r * k), (c + 0.42 * r * k, c - 0.30 * r * k)]
            lw = int(0.17 * r * k)
            dr.line(pts, fill=(255, 255, 255, 255), width=lw, joint="curve")
            for p in (pts[0], pts[-1]):
                dr.ellipse([p[0] - lw / 2, p[1] - lw / 2, p[0] + lw / 2, p[1] + lw / 2], fill=(255, 255, 255, 255))
        return vector_sprite(plus, w, h), vector_sprite(chk, w, h)

    def _tiktok_logo(self, size_du):
        """A TikTok-style note drawn as vectors: (white, cyan, pink) layers of the same shape."""
        s = size_du * self.R
        pad = s * 0.22
        w = h = s + 2 * pad

        def shape(col):
            def draw(dr, k, img):
                u = s * k
                ox = oy = pad * k
                P = lambda x, y: (ox + x * u, oy + y * u)
                # stem
                dr.rectangle([*P(0.50, 0.04), *P(0.66, 0.72)], fill=col)
                # bowl: a "d"-like ring hugging the stem bottom
                cx, cy, ro, ri = 0.40, 0.72, 0.26, 0.105
                dr.ellipse([*P(cx - ro, cy - ro), *P(cx + ro, cy + ro)], fill=col)
                dr.ellipse([*P(cx - ri, cy - ri), *P(cx + ri, cy + ri)], fill=(0, 0, 0, 0))
                # flag: quarter ring at the top right of the stem
                fcx, fcy, fro, fri = 0.66, 0.36, 0.30, 0.17
                m = Image.new("L", img.size, 0)
                md = ImageDraw.Draw(m)
                md.ellipse([*P(fcx - fro, fcy - fro * 1.06), *P(fcx + fro, fcy + fro * 1.06)], fill=255)
                md.ellipse([*P(fcx - fri + 0.0, fcy - fri * 1.25 + 0.04), *P(fcx + fri, fcy + fri * 1.25 + 0.04)], fill=0)
                md.rectangle([0, 0, P(0.66, 0)[0], img.size[1]], fill=0)          # keep right of the stem
                md.rectangle([0, P(0, 0.36)[1], img.size[0], img.size[1]], fill=0)  # keep above the centre
                layer = Image.new("RGBA", img.size, col)
                img.paste(layer, (0, 0), m)
            return vector_sprite(draw, w, h)

        # the inner hole of the bowl must be transparent: draw with a fresh canvas per colour
        return shape((255, 255, 255, 255)), shape(CYAN + (255,)), shape(PINK + (255,))

    def _hand(self, height_du):
        """A white pointing hand with a dark outline; returns (sprite, fingertip offset in px)."""
        s = height_du * self.R / 130.0      # the drawing is in a 110x135 box
        w, h = 112 * s, 136 * s
        ol = (38, 38, 46, 255)
        wh = (255, 255, 255, 255)

        def parts(dr, k, grow, col):
            g = grow
            q = lambda v: v * s * k
            def rr(x0, y0, x1, y1, r):
                dr.rounded_rectangle([q(x0 - g), q(y0 - g), q(x1 + g), q(y1 + g)], radius=q(r + g), fill=col)
            rr(24, 4, 44, 74, 10)       # index finger
            rr(44, 46, 62, 84, 9)       # middle (folded)
            rr(62, 52, 78, 88, 8)       # ring
            rr(78, 60, 92, 92, 7)       # pinky
            rr(24, 68, 92, 124, 20)     # palm
            # thumb (rotated capsule)
            th = [(30, 98), (8, 74)]
            lw = q(18 + 2 * g)
            dr.line([(q(th[0][0]), q(th[0][1])), (q(th[1][0]), q(th[1][1]))], fill=col, width=int(lw))
            for (x, y) in th:
                dr.ellipse([q(x) - lw / 2, q(y) - lw / 2, q(x) + lw / 2, q(y) + lw / 2], fill=col)

        def draw(dr, k, img):
            parts(dr, k, 3.2, ol)
            parts(dr, k, 0, wh)
            q = lambda v: v * s * k
            for x in (44, 62, 78):  # finger separations
                dr.line([(q(x), q(56)), (q(x), q(80))], fill=(150, 150, 160, 255), width=int(q(1.6)))
            dr.arc([q(26), q(8), q(42), q(22)], 200, 340, fill=(205, 205, 212, 255), width=int(q(1.4)))  # nail hint

        sp = vector_sprite(draw, w + 8 * s, h + 8 * s)
        return sp, (34 * s, 2 * s)

    # -- per-frame foreground --------------------------------------------------------------------
    def _ring_geom(self, scale):
        """Per-scale ring geometry (pixel grid, radius, angle, core and glow masks). After the avatar's spring
        settles the scale repeats, so this is computed once instead of every frame (same numbers)."""
        cache = self.__dict__.setdefault("_ring_cache", {})
        g = cache.get(scale)
        if g is None:
            R = self.R
            r_mid = (self.av_r + 16) * scale
            width = 9.0 * scale
            glow_s = 16.0 * scale
            half = r_mid + width + 3 * glow_s
            n = int(math.ceil(2 * half * R)) + 2
            c = n / 2
            yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
            dx, dy = (xx + 0.5 - c) / R, (yy + 0.5 - c) / R
            d = np.hypot(dx, dy)
            ang = np.arctan2(dy, dx)
            core = np.clip((width / 2 - np.abs(d - r_mid)) * R + 0.5, 0, 1)
            glow = np.exp(-((d - r_mid) / glow_s) ** 2) * 0.55
            a0 = (ang + math.pi / 2) % (2 * math.pi)
            g = (c, r_mid, ang, core, glow, a0, np.maximum(core, glow))
            if len(cache) > 64:
                cache.clear()
            cache[scale] = g
        return g

    def ring_layer(self, t, scale):
        R = self.R
        c, r_mid, ang, core, glow, a0, cg = self._ring_geom(scale)
        rot = 2 * math.pi * 0.22 * t + 1.2 * ease_out_cubic(seg(t, 0.3, 1.2))
        mixc = 0.5 + 0.5 * np.cos(ang - rot)
        col = np.array(CYAN, np.float32) * mixc[..., None] + np.array(PINK, np.float32) * (1 - mixc[..., None])
        # draw-on sweep, starting at the top, clockwise
        sweep = ease_in_out_cubic(seg(t, 0.32, 0.95)) * 2 * math.pi
        if sweep >= 2 * math.pi - 1e-6:
            alpha = cg
        else:
            on = np.clip((sweep - a0) * r_mid * R / 3.0, 0, 1)
            alpha = cg * on
        # brighten the core slightly toward white
        col = col * (1 - 0.18 * core[..., None]) + 255 * 0.18 * core[..., None]
        return np_rgba(col, alpha), c

    def frame(self, t):
        o = self.o
        R = self.R
        FW, FH = int(round(o.W * SS)), int(round(o.H * SS))
        fg = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
        tap = self.tap

        # avatar + ring + badge
        ax, ay = self.X(self.av_c[0]), self.Y(self.av_c[1])
        sc = spring(t - 0.26, freq=1.7, zeta=0.42)
        if sc > 0.01:
            # soft shadow
            sh_r = self.av_r * sc
            shd = _disc_shadow(int(round(sh_r * R)), int(26 * R))
            rgba_paste(fg, shd, ax - shd.size[0] / 2, ay - shd.size[1] / 2 + 14 * R * sc, min(1, sc) * 0.9)
            ring, rc = self.ring_layer(t, max(0.05, sc))
            rgba_paste(fg, ring, ax - rc, ay - rc, min(1.0, sc * 1.2))
            d = max(2, int(round(self.avatar.size[0] * sc)))
            av = self.avatar.resize((d, d), Image.LANCZOS) if d != self.avatar.size[0] else self.avatar
            rgba_paste(fg, av, ax - d / 2, ay - d / 2, min(1.0, sc * 1.5))
            # follow badge on the avatar (bottom right), flips to a check on the tap
            bs = spring(t - 0.75, freq=2.2, zeta=0.45)
            if bs > 0.01:
                ang = math.radians(45)
                bx = ax + math.cos(ang) * self.av_r * R * 0.98
                by = ay + math.sin(ang) * self.av_r * R * 0.98
                flip = seg(t, tap + 0.02, tap + 0.18)
                sx = abs(math.cos(math.pi * flip))
                img = self.plus_badge if flip < 0.5 else self.check_badge
                pop = 1 + 0.18 * math.sin(math.pi * seg(t, tap + 0.16, tap + 0.36))
                bw = max(2, int(img.size[0] * bs * pop * max(0.04, sx)))
                bh = max(2, int(img.size[1] * bs * pop))
                b = img.resize((bw, bh), Image.LANCZOS)
                rgba_paste(fg, b, bx - bw / 2, by - bh / 2)

        # heart burst
        if t >= tap:
            bx, by = self.X(540), self.Y(1380) - 40 * R
            for pt in self.particles:
                tt = t - tap - pt["delay"]
                if tt <= 0 or tt > pt["life"]:
                    continue
                drag = (1 - math.exp(-3.2 * tt)) / 3.2
                x = bx + pt["vx"] * drag * R
                y = by + pt["vy"] * drag * R - 60 * tt * tt * R
                life = tt / pt["life"]
                a = (1 - life) ** 1.3 * min(1, tt / 0.06)
                sz = pt["size"] * (0.6 + 0.4 * ease_out_cubic(min(1, tt / 0.15)))
                img = self.burst_hearts[pt["col"]]
                d = max(2, int(img.size[0] * sz))
                im2 = img.resize((d, d), Image.LANCZOS).rotate(pt["rot"] + pt["spin"] * tt, resample=Image.BICUBIC, expand=True)
                rgba_paste(fg, im2, x - im2.size[0] / 2, y - im2.size[1] / 2, a)

        # name, per letter
        nx0 = self.X(540) - self.name_w / 2
        nbase = self.Y(860)
        pn = seg(t, 0.55, 1.25)
        if pn > 0:
            _, fpx, fbase, _ = self.name_full
            shp = int(24 * R)
            rgba_paste(fg, self.name_shadow, nx0 - fpx - shp, nbase - fbase - shp + 6 * R, smoothstep(seg(t, 0.7, 1.3)))
            for i, (sp, xoff, padx, base) in enumerate(self.name_letters):
                p = ease_out_cubic(seg(t, 0.55 + i * 0.028, 0.55 + i * 0.028 + 0.45))
                if p <= 0:
                    continue
                rgba_paste(fg, sp, nx0 + xoff - padx, nbase - base + (1 - p) * 34 * R, p)

        # handle row: logo + @handle
        lw = self.logo_layers[0].size[0]
        gap = 10 * R
        row_w = lw * 0.78 + gap + self.handle_w
        rx0 = self.X(540) - row_w / 2
        hbase = self.Y(950)
        pl = seg(t, 0.78, 1.25)
        if pl > 0:
            ls = spring(t - 0.78, freq=2.0, zeta=0.5)
            off = (3.2 + 10 * (1 - ease_out_cubic(seg(t, 0.78, 1.35)))) * R
            wob = math.sin(2 * math.pi * 1.1 * max(0, t - 1.35)) * 0.6 * R * (1 - seg(t, 1.35, 2.2))
            cxl = rx0 + lw * 0.39
            cyl = hbase - 20 * R
            for layer, dx, dy in ((self.logo_layers[1], -off + wob, -off * 0.8),
                                  (self.logo_layers[2], off - wob, off * 0.8),
                                  (self.logo_layers[0], 0, 0)):
                sz = max(2, int(layer.size[0] * ls))
                L = layer.resize((sz, sz), Image.LANCZOS)
                rgba_paste(fg, L, cxl - sz / 2 + dx, cyl - sz / 2 + dy, min(1, ls))
            hx0 = rx0 + lw * 0.78 + gap
            for i, (sp, xoff, padx, base) in enumerate(self.handle_letters):
                p = ease_out_cubic(seg(t, 0.85 + i * 0.03, 0.85 + i * 0.03 + 0.4))
                if p > 0:
                    rgba_paste(fg, sp, hx0 + xoff - padx, hbase - base + (1 - p) * 22 * R, p)

        # followers counter: [word] [number], number on the right (Arabic reading starts right)
        pc = ease_out_cubic(seg(t, 0.95, 1.4))
        if pc > 0:
            k = int(min(3, max(0, math.floor(seg(t, tap + 0.04, tap + 0.28) * 3.999)))) if t >= tap + 0.04 else 0
            num, npx, nb, nw = self.counter[k]
            wsp, wpx, wb, ww = self.counter_word
            final_w = self.counter[3][3]
            g2 = 12 * R
            tot = ww + g2 + final_w
            cx0 = self.X(540) - tot / 2
            cb = self.Y(1018) + (1 - pc) * 16 * R
            rgba_paste(fg, wsp, cx0 - wpx, cb - wb, pc)
            # the number rolls up on each tick
            tk = seg(t, tap + 0.04, tap + 0.28) * 3.999
            frac = tk - math.floor(tk) if t >= tap + 0.04 and tk < 3.0 else 1.0
            roll = 1 - ease_out_cubic(clamp01(frac * 3))
            rgba_paste(fg, num, cx0 + ww + g2 - npx, cb - nb + roll * 10 * R, pc * (1 - 0.6 * roll))

        # CTA, per word from the right
        pcta = seg(t, 1.0, 1.7)
        if pcta > 0:
            cb = self.Y(1160)
            right = self.X(540) + self.cta_w / 2
            sh = self.cta_shadow
            _, fpx, fbase, fw = self.cta_full
            rgba_paste(fg, sh, right - fw - fpx - int(30 * R), cb - fbase - int(30 * R) + 8 * R, smoothstep(seg(t, 1.1, 1.7)))
            # shimmer: a slanted bright band sweeping right -> left
            s1 = seg(t, 1.55, 2.15)
            s2 = seg(t, 2.35, 2.95)
            x = right
            for i, (sp, padx, base, wd) in enumerate(self.cta_words):
                p = ease_out_cubic(seg(t, 1.0 + i * 0.09, 1.0 + i * 0.09 + 0.5))
                left = x - wd
                if p > 0:
                    spc = self._shimmer(sp, left - padx, (s1, 1.0), (s2, 0.4), right)
                    rgba_paste(fg, spc, left - padx, cb - base + (1 - p) * 40 * R, p)
                x = left - self.cta_space

        # sub line + heart (heart on the left: it ends the RTL sentence)
        psub = ease_out_cubic(seg(t, 1.2, 1.7))
        if psub > 0:
            sp, padx, base, wd = self.sub
            hs = self.heart_white.size[0]
            gap = 14 * R
            tot = wd + gap + hs * 0.62
            x0 = self.X(540) - tot / 2
            sb = self.Y(1252) + (1 - psub) * 22 * R
            rgba_paste(fg, self.sub_shadow, x0 + hs * 0.62 + gap - padx - int(20 * R), sb - base - int(20 * R) + 4 * R, psub)
            rgba_paste(fg, sp, x0 + hs * 0.62 + gap - padx, sb - base, psub)
            beat = 1 + 0.16 * math.sin(math.pi * seg(t, 1.62, 1.86)) + 0.2 * math.sin(math.pi * seg(t, tap + 0.02, tap + 0.3))
            hz = max(2, int(hs * beat * ease_out_cubic(seg(t, 1.35, 1.7))))
            if hz > 2:
                hh = self.heart_white.resize((hz, hz), Image.LANCZOS)
                hcx = x0 + hs * 0.31
                hcy = sb - 18 * R
                rgba_paste(fg, hh, hcx - hz / 2, hcy - hz / 2, psub)

        # follow button
        pb = spring(t - 1.25, freq=1.9, zeta=0.5)
        if pb > 0.01:
            self._button(fg, t, pb)

        # hand
        self._hand_draw(fg, t)
        return fg

    def _shimmer(self, sp, x_left_px, *bands_and_right):
        right = bands_and_right[-1]
        bands = bands_and_right[:-1]
        active = [(p, k) for p, k in bands if 0 < p < 1]
        arr = np.asarray(sp).astype(np.float32)
        h, w = arr.shape[:2]
        base = np.array([246, 240, 230], np.float32)
        rgb = np.broadcast_to(base, (h, w, 3)).copy()
        if active:
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            gx = x_left_px + xx + 0.35 * yy                       # slanted
            span = self.cta_w + 400 * self.R
            for p, k in active:
                xc = right + 200 * self.R - ease_in_out_cubic(p) * span
                band = np.exp(-((gx - xc) / (70 * self.R)) ** 2) * k
                rgb = rgb * (1 - band[..., None]) + np.array([255, 255, 255], np.float32) * band[..., None]
                # a warm-pink glint at the band core
                core = np.exp(-((gx - xc) / (22 * self.R)) ** 2) * k * 0.25
                rgb = rgb * (1 - core[..., None]) + np.array([255, 214, 226], np.float32) * core[..., None]
        return np_rgba(rgb, arr[..., 3] / 255.0)

    def _button(self, fg, t, pb):
        R = self.R
        tap = self.tap
        cx, cy = self.X(540), self.Y(1380)
        w_follow = 440.0
        w_done = 420.0
        morph = ease_in_out_cubic(seg(t, tap + 0.02, tap + 0.24))
        press = math.sin(math.pi * seg(t, tap - 0.06, tap + 0.10))
        tb_ = max(0.0, t - (tap + 0.10))   # a small springy rebound after the press, starting from rest
        squash = 1 - 0.07 * press + 0.035 * math.exp(-tb_ * 9) * math.sin(2 * math.pi * 3.2 * tb_)
        bw = (w_follow * (1 - morph) + w_done * morph) * R * pb * squash
        bh = 104.0 * R * pb * squash
        col = np.array(PINK, np.float32) * (1 - morph) + np.array(GREY_BTN, np.float32) * morph
        alpha = 1.0 * (1 - morph) + 0.92 * morph
        # pill via SDF (analytic AA)
        pad = int(30 * R)
        n_w, n_h = int(bw + 2 * pad), int(bh + 2 * pad)
        if n_w < 4 or n_h < 4:
            return
        yy, xx = np.mgrid[0:n_h, 0:n_w].astype(np.float32)
        px, py = xx + 0.5 - n_w / 2, yy + 0.5 - n_h / 2
        r = bh / 2
        qx = np.maximum(np.abs(px) - (bw / 2 - r), 0)
        dist = np.hypot(qx, py) - r
        a = np.clip(0.5 - dist, 0, 1) * alpha
        # soft coloured glow under the red state + a subtle top highlight
        glow = np.exp(-np.maximum(dist, 0) ** 2 / (2 * (18 * R) ** 2)) * (1 - morph) * 0.45 * (dist > 0)
        hl = np.clip(1 - (py + bh / 2) / (bh * 0.55), 0, 1) * 0.10
        rgb = col[None, None, :] * (1 - hl[..., None]) + 255 * hl[..., None]
        rgb = np.where((dist > 0)[..., None], col[None, None, :], rgb)
        A = np.maximum(a, glow)
        rgba_paste(fg, np_rgba(rgb, A), cx - n_w / 2, cy - n_h / 2)
        # ripple
        if t > tap:
            rp = seg(t, tap, tap + 0.32)
            rr = (30 + 110 * ease_out_cubic(rp)) * R
            ra = (1 - rp) * 0.30
            if ra > 0.01:
                n = int(2 * rr + 8 * R)
                yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
                d = np.hypot(xx + 0.5 - n / 2, yy + 0.5 - n / 2)
                ring = np.clip(3.0 * R - np.abs(d - rr), 0, 1) * ra
                rgba_paste(fg, np_rgba(np.full((n, n, 3), 255, np.float32), ring), cx - n / 2 + 40 * R, cy - n / 2)
        # labels
        s = pb * squash
        oldp = 1 - seg(t, tap + 0.02, tap + 0.14)
        newp = seg(t, tap + 0.10, tap + 0.28)
        if oldp > 0:
            en, enpx, enb, enw = self.btn_en
            ar, arpx, arb, arw = self.btn_ar
            gap = 34 * R
            tot = enw + gap + arw
            x0 = cx - tot / 2 * s
            base = cy + 15 * R * s - (1 - oldp) * 16 * R
            div_x = x0 + (enw + gap / 2) * s
            for sp, px_, b, xx0 in ((en, enpx, enb, x0), (ar, arpx, arb, x0 + (enw + gap) * s)):
                im = sp if abs(s - 1) < 0.01 else sp.resize((max(2, int(sp.size[0] * s)), max(2, int(sp.size[1] * s))), Image.LANCZOS)
                rgba_paste(fg, im, xx0 - px_ * s, base - b * s, oldp)
            dv = Image.new("RGBA", (max(1, int(2.4 * R)), max(2, int(44 * R * s))), (255, 255, 255, 150))
            rgba_paste(fg, dv, div_x - dv.size[0] / 2, cy - dv.size[1] / 2, oldp)
        if newp > 0:
            sp, px_, b, wd = self.done_ar
            ck = self.check
            gap = 12 * R
            tot = wd + gap + ck.size[0] * 0.8
            x0 = cx - tot / 2
            base = cy + 15 * R + (1 - ease_out_cubic(newp)) * 16 * R
            rgba_paste(fg, sp, x0 - px_, base - b, newp)
            cks = ease_out_cubic(seg(t, tap + 0.14, tap + 0.34))
            cz = max(2, int(ck.size[0] * (0.6 + 0.4 * spring(t - tap - 0.14, 2.6, 0.5))))
            c2 = ck.resize((cz, cz), Image.LANCZOS)
            rgba_paste(fg, c2, x0 + wd + gap + ck.size[0] * 0.4 - cz / 2, cy - cz / 2 + 1 * R, cks)

    def _hand_draw(self, fg, t):
        R = self.R
        tap = self.tap
        tx, ty = self.X(540) + 40 * R, self.Y(1380) + 6 * R    # fingertip target (on the button)
        t_in0, t_in1 = tap - 0.62, tap - 0.08
        if t < t_in0 or t > tap + 0.30:
            return
        p_in = ease_out_cubic(seg(t, t_in0, t_in1))
        sx, sy = tx + 330 * R, ty + 420 * R
        x = sx + (tx - sx) * p_in
        y = sy + (ty - sy) * p_in
        # a gentle arc on the way in
        y -= math.sin(math.pi * p_in) * 50 * R
        press = math.sin(math.pi * seg(t, tap - 0.06, tap + 0.10))
        out = ease_in_cubic(seg(t, tap + 0.10, tap + 0.30))
        x += out * 260 * R
        y += out * 380 * R
        a = min(1.0, seg(t, t_in0, t_in0 + 0.15)) * (1 - out)
        sc = 1 - 0.09 * press
        hand = self.hand
        tipx, tipy = self.hand_tip
        if abs(sc - 1) > 0.002:
            hand = hand.resize((int(hand.size[0] * sc), int(hand.size[1] * sc)), Image.LANCZOS)
            tipx, tipy = tipx * sc, tipy * sc
        rgba_paste(fg, self.hand_shadow, x - tipx - int(30 * R) + 10 * R * (1 - press), y - tipy - int(30 * R) + 16 * R * (1 - press), a * 0.9)
        rgba_paste(fg, hand, x - tipx, y - tipy, a)

    def render_rgb(self, t):
        bg = self.background(t)
        fg = self.frame(t)
        out = bg
        bb = fg.getbbox()   # premultiply, downsample and blend only where the foreground has alpha (same pixels)
        if bb:
            x0, y0 = bb[0] // SS * SS, bb[1] // SS * SS
            x1, y1 = -(-bb[2] // SS) * SS, -(-bb[3] // SS) * SS
            fc = fg.crop((x0, y0, x1, y1))
            fc = fc.convert("RGBa").reduce(SS) if SS > 1 else fc.convert("RGBa")
            fa = np.asarray(fc).astype(np.float32)
            a = fa[..., 3:4] / 255.0
            X0, Y0 = x0 // SS, y0 // SS
            reg = out[Y0:Y0 + fa.shape[0], X0:X0 + fa.shape[1]]
            reg[...] = reg * (1 - a) + fa[..., :3]
        return np.clip(out + 0.5, 0, 255).astype(np.uint8)


@lru_cache(maxsize=64)
def _font(path, size):
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


@lru_cache(maxsize=8)
def _disc_shadow(r, blur):
    n = 2 * (r + 3 * blur)
    im = Image.new("L", (n, n), 0)
    ImageDraw.Draw(im).ellipse([n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r], fill=255)
    im = im.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * 0.75))
    out = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    out.putalpha(im)
    return out


# ----------------------------------------------------------------------------------------------
# audio: soft whoosh + pop + chime, synthesized (numpy)
# ----------------------------------------------------------------------------------------------
def synth_audio(seconds, sr, tap=1.9, start=0.0, level_db=-20.0, seed=5):
    """Return float32 mono samples for outro time [start, seconds) at sr. Peak at level_db dBFS."""
    from scipy.signal import butter, sosfilt
    n = int(math.ceil((seconds - start) * sr))
    t = start + np.arange(n) / sr
    rng = np.random.default_rng(seed)
    out = np.zeros(n, np.float64)
    # 1) whoosh: band-passed noise whose centre glides up then down, 0.0-0.55 s
    noise = rng.normal(0, 1, n)
    env = np.clip(t / 0.16, 0, 1) ** 2 * np.exp(-np.clip(t - 0.16, 0, None) / 0.12)
    env *= (t < 0.75)
    wh = np.zeros(n)
    blocks = 24
    edges = np.linspace(0, min(n, int(0.8 * sr)), blocks + 1).astype(int)
    for i in range(blocks):
        a, b = edges[i], edges[i + 1]
        if b <= a:
            continue
        tc = (start + (a + b) / 2 / sr)
        fc = 500 + 2600 * math.sin(math.pi * clamp01(tc / 0.5)) ** 1.2
        lo, hi = max(60, fc * 0.55), min(sr * 0.45, fc * 1.6)
        sos = butter(2, [lo, hi], btype="band", fs=sr, output="sos")
        seg_ = sosfilt(sos, noise[max(0, a - 2048):b])[-(b - a):]
        wh[a:b] = seg_
    wh /= (np.abs(wh).max() + 1e-9)
    out += wh * env * 0.55
    # 2) soft pop when the avatar lands (~0.38 s): pitched-down sine blip
    def blip(t0, f0, f1, dur, amp):
        m = (t >= t0) & (t < t0 + dur)
        tt = t[m] - t0
        f = f0 + (f1 - f0) * (tt / dur)
        ph = 2 * np.pi * np.cumsum(f) / sr
        e = np.sin(np.pi * np.clip(tt / 0.012, 0, 0.5)) * np.exp(-tt / (dur * 0.3))
        out[m] += np.sin(ph) * e * amp
    blip(0.36, 520, 300, 0.16, 0.30)
    # 3) the tap: a tiny click + two-note soft chime (E6 then B6), bell-like partials
    blip(tap - 0.005, 1800, 900, 0.03, 0.18)
    def bell(t0, f, amp, decay=0.65):
        m = t >= t0
        tt = t[m] - t0
        att = np.clip(tt / 0.004, 0, 1)
        s = (np.sin(2 * np.pi * f * tt) * np.exp(-tt / decay)
             + 0.35 * np.sin(2 * np.pi * f * 2.0 * tt) * np.exp(-tt / (decay * 0.45))
             + 0.12 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt / (decay * 0.3)))
        out[m] += s * att * amp
    bell(tap + 0.01, 1318.5, 0.42)
    bell(tap + 0.11, 1975.5 if sr > 8000 else 987.8, 0.30)
    # 4) a whisper of shimmer on the CTA (very low)
    m = (t > 1.5) & (t < 2.2)
    sh = rng.normal(0, 1, n)
    from scipy.signal import butter as _b
    sos = _b(2, [min(3500, sr * 0.4), min(9000, sr * 0.48)], btype="band", fs=sr, output="sos")
    shf = sosfilt(sos, sh)
    e = np.sin(np.pi * np.clip((t - 1.5) / 0.7, 0, 1)) ** 2
    out += shf / (np.abs(shf).max() + 1e-9) * e * m * 0.05
    # fade the tail to silence before the end
    out *= np.clip((seconds - t) / 0.25, 0, 1)
    pk = np.abs(out).max() + 1e-12
    out = out / pk * (10 ** (level_db / 20))
    return out.astype(np.float32)


def encode_adts(samples_mono, sr, ch, path, bitrate):
    data = samples_mono if ch == 1 else np.repeat(samples_mono[:, None], ch, axis=1).reshape(-1)
    run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "-",
         "-c:a", "aac", "-profile:a", "aac_low", "-b:a", bitrate, "-f", "adts", str(path)],
        input=data.astype(np.float32).tobytes())


# ----------------------------------------------------------------------------------------------
# reel probing
# ----------------------------------------------------------------------------------------------
AAC_RATES = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350]


def parse_asc(hexstr):
    b = bytes.fromhex(hexstr)
    bits = "".join(f"{x:08b}" for x in b)
    pos = 0

    def rd(n):
        nonlocal pos
        v = int(bits[pos:pos + n], 2)
        pos += n
        return v

    def aot():
        v = rd(5)
        return 32 + rd(6) if v == 31 else v

    def rate():
        i = rd(4)
        return rd(24) if i == 15 else AAC_RATES[i]
    o = aot()
    sr = rate()
    ch = rd(4)
    info = {"aot": o, "core_rate": sr, "core_channels": ch, "sbr": False, "ps": False}
    if o in (5, 29):
        info["sbr"] = True
        info["ps"] = o == 29
        info["ext_rate"] = rate()
        info["core_aot"] = aot()
    else:
        info["core_aot"] = o
    return info


def probe_reel(path):
    j = ffprobe_json(path, "-show_streams", "-show_format", "-show_data")
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    num, den = map(int, v["r_frame_rate"].split("/"))
    info = {
        "w": int(v["width"]), "h": int(v["height"]), "fps_num": num, "fps_den": den, "fps": num / den,
        "pix_fmt": v.get("pix_fmt", "yuv420p"), "codec": v["codec_name"],
        "color_range": v.get("color_range", "tv"), "color_space": v.get("color_space"),
        "color_transfer": v.get("color_transfer"), "color_primaries": v.get("color_primaries"),
        "v_timescale": int(v["time_base"].split("/")[1]), "profile": v.get("profile"), "level": v.get("level"),
        "v_extradata": _hex_from_data(v.get("extradata", "")),
    }
    if a is not None:
        info["audio"] = {"codec": a["codec_name"], "profile": a.get("profile"), "rate": int(a["sample_rate"]),
                         "channels": int(a["channels"]), "timescale": int(a["time_base"].split("/")[1]),
                         "extradata": _hex_from_data(a.get("extradata", "")),
                         "bit_rate": int(a.get("bit_rate", 64000) or 64000)}
        if a["codec_name"] == "aac" and info["audio"]["extradata"]:
            info["audio"]["asc"] = parse_asc(info["audio"]["extradata"])
    # stream ends from the packets (edit lists applied by ffprobe)
    for key, sel in (("v_end", "v:0"), ("a_end", "a:0")):
        if key == "a_end" and a is None:
            continue
        pk = ffprobe_json(path, "-select_streams", sel, "-show_entries", "packet=pts_time,duration_time")["packets"]
        info[key] = max(float(p["pts_time"]) + float(p.get("duration_time") or 0) for p in pk)
        info[key.replace("end", "packets")] = len(pk)
    # x264 settings from the SEI
    try:
        with open(path, "rb") as fh:
            blob = fh.read(4_000_000)
        i = blob.find(b"x264 - core")
        if i >= 0:
            s = blob[i:blob.find(b"\x00", i)].decode("ascii", "ignore")
            info["x264"] = s
    except OSError:
        pass
    return info


def _hex_from_data(s):
    hexes = []
    for line in s.strip().splitlines():
        if ":" not in line:
            continue
        part = line.split(":", 1)[1].strip()
        part = part[:39]  # 8 groups of 4 hex digits + spaces
        hexes.append(part.replace(" ", ""))
    return "".join(hexes)


def x264_params_from(info):
    opts = {}
    s = info.get("x264", "")
    if "options:" in s:
        for tok in s.split("options:", 1)[1].split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                opts[k] = v
    params = []
    if "keyint" in opts:
        params.append(f"keyint={opts['keyint']}")
    if "keyint_min" in opts:
        params.append(f"min-keyint={opts['keyint_min']}")
    return ":".join(params)


MATRIX = {"bt709": "bt709", "smpte170m": "bt601", "bt470bg": "bt601", "bt2020nc": "bt2020"}


def read_last_frame(video, info, count=1):
    """The reel's last frame (or last `count` frames, oldest first) as RGB uint8."""
    W, H = info["w"], info["h"]
    mat = MATRIX.get(info.get("color_space") or "", "bt709")
    rng = "tv" if info.get("color_range", "tv") in ("tv", "mpeg", None) else "pc"
    raw = run(["ffmpeg", "-v", "error", "-sseof", "-1.0", "-i", str(video), "-map", "0:v:0",
               "-vf", f"scale=in_color_matrix={mat}:in_range={rng}:flags=bicubic+accurate_rnd+full_chroma_int,format=rgb24",
               "-f", "rawvideo", "-"], capture_output=True).stdout
    n = W * H * 3
    if len(raw) < n * count:
        raise SystemExit("could not read the reel's last frame")
    frames = [np.frombuffer(raw[len(raw) - n * (count - i):len(raw) - n * (count - i - 1)], np.uint8).reshape(H, W, 3).copy()
              for i in range(count)]
    return frames[0] if count == 1 else frames


def estimate_motion(prev, last):
    """Similarity motion (rotation deg, scale, centre) from the reel's second-last to last frame, so the
    outro's whip can carry on the reel's own final camera move. Returns a still motion when unsure."""
    still = {"angle": 0.0, "scale": 1.0, "cx": last.shape[1] / 2, "cy": last.shape[0] / 2, "ok": False}
    try:
        k = 0.5
        a = cv2.cvtColor(cv2.resize(prev, None, fx=k, fy=k), cv2.COLOR_RGB2GRAY)
        b = cv2.cvtColor(cv2.resize(last, None, fx=k, fy=k), cv2.COLOR_RGB2GRAY)
        orb = cv2.ORB_create(3000)
        ka, da = orb.detectAndCompute(a, None)
        kb, db = orb.detectAndCompute(b, None)
        if da is None or db is None:
            return still
        m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
        if len(m) < 30:
            return still
        pa = np.float32([ka[x.queryIdx].pt for x in m]) / k
        pb = np.float32([kb[x.trainIdx].pt for x in m]) / k
        M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=4.0)
        if M is None or inl is None or inl.sum() < 25:
            return still
        A = M[:, :2]
        sc = float(math.sqrt(abs(np.linalg.det(A))))
        ang = -math.degrees(math.atan2(A[1, 0], A[0, 0]))   # cv2.getRotationMatrix2D convention (ccw +)
        H, W = last.shape[:2]
        try:
            c = np.linalg.solve(np.eye(2) - A, M[:, 2])
            cx, cy = float(c[0]), float(c[1])
        except np.linalg.LinAlgError:
            cx, cy = W / 2, H / 2
        if not (-0.5 * W < cx < 1.5 * W and -0.5 * H < cy < 1.5 * H):
            cx, cy = W / 2, H / 2
        if abs(ang) > 25 or not (0.85 < sc < 1.2):
            return still
        return {"angle": ang, "scale": sc, "cx": cx, "cy": cy, "ok": True, "inliers": int(inl.sum())}
    except cv2.error:
        return still


def load_bg(path, W, H):
    if path is None:
        return None
    p = Path(path)
    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
        return np.asarray(im)
    info = probe_reel(p)
    fr = read_last_frame(p, info)
    if fr.shape[:2] != (H, W):
        fr = np.asarray(Image.fromarray(fr).resize((W, H), Image.LANCZOS))
    return fr


# ----------------------------------------------------------------------------------------------
# rendering
# ----------------------------------------------------------------------------------------------
_SCENE = None


def _render_one(t):
    return _SCENE.render_rgb(t).tobytes()


def render_video(opts: Opts, bg, out_path, enc, motion=None):
    """enc: dict with fps_arg, pix_fmt, color tags, timescale, x264params, matrix, range."""
    global _SCENE
    _SCENE = Outro(opts, bg, motion)
    n = int(round(opts.seconds * opts.fps))
    times = [i / opts.fps for i in range(n)]
    vf = f"scale=out_color_matrix={enc['matrix']}:out_range={enc['range']}:flags=bicubic+accurate_rnd+full_chroma_int,format={enc['pix_fmt']}"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{opts.W}x{opts.H}",
           "-r", enc["fps_arg"], "-i", "-", "-vf", vf, "-c:v", "libx264", "-preset", "slow", "-crf", "16",
           "-pix_fmt", enc["pix_fmt"]]
    if enc.get("x264params"):
        cmd += ["-x264-params", enc["x264params"]]
    for k, flag in (("color_primaries", "-color_primaries"), ("color_transfer", "-color_trc"),
                    ("color_space", "-colorspace"), ("color_range", "-color_range")):
        if enc.get(k):
            cmd += [flag, enc[k]]
    cmd += ["-r", enc["fps_arg"], "-video_track_timescale", str(enc["timescale"]), "-an", str(out_path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    import multiprocessing as mp
    workers = max(1, min(4, (os.cpu_count() or 2)))
    try:
        if workers > 1:
            ctx = mp.get_context("fork")
            with ctx.Pool(workers) as pool:
                for buf in pool.imap(_render_one, times, chunksize=2):
                    p.stdin.write(buf)
        else:
            for t in times:
                p.stdin.write(_render_one(t))
    finally:
        p.stdin.close()
        if p.wait() != 0:
            raise SystemExit("ffmpeg (outro video) failed")
    return n


def adts_set_rate(path, rate):
    """Rewrite the sampling-frequency index of every ADTS header (the payload is untouched)."""
    idx = AAC_RATES.index(rate)
    b = bytearray(Path(path).read_bytes())
    i = n = 0
    while i + 7 <= len(b):
        if b[i] != 0xFF or (b[i + 1] & 0xF6) != 0xF0:
            raise SystemExit(f"ADTS sync lost at byte {i}")
        b[i + 2] = (b[i + 2] & 0xC3) | (idx << 2)
        flen = ((b[i + 3] & 0x03) << 11) | (b[i + 4] << 3) | (b[i + 5] >> 5)
        i += flen
        n += 1
    Path(path).write_bytes(bytes(b))
    return n


def mux(video, audio, out, audio_bsf=None, timescale=None, audio_offset=0.0, movie_timescale=None, video_offset=0.0):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if video_offset:
        cmd += ["-itsoffset", f"{video_offset:.9f}"]
    cmd += ["-i", str(video)]
    if audio:
        if audio_offset:
            cmd += ["-itsoffset", f"{audio_offset:.9f}"]
        cmd += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0"]
    cmd += ["-c", "copy"]
    if audio and audio_bsf:
        cmd += ["-bsf:a", audio_bsf]
    if timescale:
        cmd += ["-video_track_timescale", str(timescale)]
    if movie_timescale:  # edit lists are written in the movie timescale (default 1/1000 s would round the delay)
        cmd += ["-movie_timescale", str(movie_timescale)]
    cmd += [str(out)]
    run(cmd)


def cmd_render(a):
    W, H = map(int, a.size.lower().split("x"))
    opts = Opts(W=W, H=H, fps=a.fps, seconds=a.seconds, avatar=Path(a.avatar), name=a.name, handle=a.handle,
                fonts_dir=Path(a.fonts_dir), tap=a.tap)
    bg = load_bg(a.bg, W, H)
    fr = _fps_arg(a.fps)
    enc = dict(fps_arg=fr, pix_fmt="yuv420p", color_primaries="bt709", color_transfer="bt709", color_space="bt709",
               color_range="tv", timescale=15360 if abs(a.fps - 30) < 1e-6 else 90000, x264params="keyint=60:min-keyint=1",
               matrix="bt709", range="tv")
    with tempfile.TemporaryDirectory() as td:
        v = Path(td) / "v.mp4"
        render_video(opts, bg, v, enc)
        sr, ch = 44100, 2
        aud = synth_audio(a.seconds, sr, tap=a.tap, start=0.0)
        # the AAC encoder delays by 1024 samples: drop them from the front so events line up
        aud = np.concatenate([aud[1024:], np.zeros(1024, np.float32)])
        ad = Path(td) / "a.aac"
        encode_adts(aud, sr, ch, ad, "128k")
        mux(v, ad, a.out)
    print(json.dumps({"out": str(a.out), "seconds": a.seconds, "size": f"{W}x{H}", "fps": a.fps}))


def _fps_arg(fps):
    from fractions import Fraction
    f = Fraction(fps).limit_denominator(1001)
    return f"{f.numerator}/{f.denominator}"


def cmd_append(a):
    reel = Path(a.video).resolve()
    out = Path(a.out).resolve()
    info = probe_reel(reel)
    if info["codec"] != "h264":
        raise SystemExit(f"the reel's video is {info['codec']}; stream-copy joining needs H.264")
    W, H = info["w"], info["h"]
    fps = info["fps"]
    opts = Opts(W=W, H=H, fps=fps, seconds=a.seconds, avatar=Path(a.avatar), name=a.name, handle=a.handle,
                fonts_dir=Path(a.fonts_dir), tap=a.tap)
    prev, last = read_last_frame(reel, info, count=2)
    motion = estimate_motion(prev, last)
    enc = dict(fps_arg=f"{info['fps_num']}/{info['fps_den']}", pix_fmt=info["pix_fmt"],
               color_primaries=info.get("color_primaries"), color_transfer=info.get("color_transfer"),
               color_space=info.get("color_space"), color_range=info.get("color_range"),
               timescale=info["v_timescale"], x264params=x264_params_from(info) or "keyint=60:min-keyint=1",
               matrix=MATRIX.get(info.get("color_space") or "", "bt709"),
               range="tv" if info.get("color_range", "tv") in ("tv", "mpeg", None) else "pc")
    work = Path(a.workdir).resolve() if a.workdir else Path(tempfile.mkdtemp(prefix="dua_outro_"))
    work.mkdir(parents=True, exist_ok=True)
    v = work / "outro_v.mp4"
    nframes = render_video(opts, last, v, enc, motion)
    oinfo = probe_reel(v)
    if oinfo["v_extradata"] != info["v_extradata"]:
        raise SystemExit("the outro's H.264 parameter sets differ from the reel's; a stream-copy join would not "
                         "decode. Re-encode the reel with x264 (crf 16, preset slow) first.\n"
                         f"reel  {info['v_extradata']}\noutro {oinfo['v_extradata']}")
    v_end = info["v_end"]
    outro = work / "outro.mp4"
    report = {"reel": str(reel), "frames": nframes, "v_end": v_end,
              "carried_motion": {k: (round(v_, 4) if isinstance(v_, float) else v_) for k, v_ in motion.items()}}
    lead = 0
    if "audio" in info:
        au = info["audio"]
        if au["codec"] != "aac":
            raise SystemExit(f"the reel's audio is {au['codec']}; only AAC can be joined by stream copy here")
        asc = au.get("asc") or {"core_rate": au["rate"], "core_channels": au["channels"], "sbr": False, "ps": False}
        core_sr, core_ch = asc["core_rate"], asc["core_channels"]
        tb = au["timescale"]                       # the reel's audio track timescale (ticks per second)
        # The concat demuxer does not rescale timestamps between files, so the outro's audio track must
        # use the reel's audio timescale, and start exactly where the reel's audio packets end.
        a_end_ticks = round(info["a_end"] * tb)
        v_end_ticks = info["v_end"] * tb
        off = max(0, math.ceil(a_end_ticks - v_end_ticks - 1e-6))   # ticks after the outro's first frame
        # The reel's audio can also end BEFORE its video (e.g. HE-AACv2 at 44.1 kHz: 38 ms early). Then the
        # outro's audio starts on the reel's last audio tick, `lead` ticks before the outro's first frame:
        # inside the outro file the audio starts at 0 and the video at lead/tb, and the concat list joins the
        # outro at the reel's audio end, so the video still lands exactly on the reel's video end.
        lead = max(0, int(round(v_end_ticks - a_end_ticks))) if a_end_ticks < v_end_ticks else 0
        a_start = off / tb if not lead else -lead / tb
        gap = info["a_end"] - v_end          # the reel's audio runs this much past its video
        aud = synth_audio(a.seconds, core_sr, tap=a.tap, start=a_start, level_db=a.level_db)
        aud = np.concatenate([aud[1024:], np.zeros(1024, np.float32)])  # AAC encoder delay (1024 core samples)
        ad = work / "outro.aac"
        br = "48k" if core_ch == 1 else "96k"
        encode_adts(aud, core_sr, core_ch, ad, br)
        mult = tb / core_sr
        if abs(mult - round(mult)) > 1e-9:
            raise SystemExit(f"unsupported audio timescale {tb} for core rate {core_sr}")
        mult = int(round(mult))
        if tb != core_sr:
            # label the ADTS at the track timescale so the MP4 track gets the reel's timescale; the frames
            # still hold core-rate AAC-LC, which the joined file decodes under the reel's own AAC config
            adts_set_rate(ad, tb)
        bsf = f"setts=ts=(TS-STARTPTS)*{mult}+STARTPTS:duration=DURATION*{mult}" if mult != 1 else None
        shift = off + 0.25
        if lead:
            shift = 0.25
        for _ in range(4):  # ffmpeg's start-time handling can move the first packet a little: measure, correct
            mux(v, ad, outro, audio_bsf=bsf, timescale=info["v_timescale"], audio_offset=shift / tb, movie_timescale=tb,
                video_offset=lead / tb)
            p0 = int(ffprobe_json(outro, "-select_streams", "a:0", "-read_intervals", "%+#1",
                                  "-show_entries", "packet=pts")["packets"][0]["pts"])
            if p0 == off:
                break
            shift += off - p0
        else:
            raise SystemExit(f"could not place the outro audio at tick {off} (got {p0})")
        report.update(audio_core=f"AAC-LC {core_sr} Hz x{core_ch}", reel_audio=f"{au['profile']} {au['rate']} Hz x{au['channels']}",
                      audio_gap=round(gap, 6), outro_audio_offset_ticks=off, outro_audio_lead_ticks=lead)
    else:
        mux(v, None, outro, timescale=info["v_timescale"])
    lst = work / "concat.txt"
    esc = lambda p: str(p).replace("'", r"'\''")
    join_at = v_end
    if "audio" in info and lead:
        join_at = a_end_ticks / info["audio"]["timescale"]    # the outro file starts with its audio (video lead/tb later)
    lst.write_text(f"ffconcat version 1.0\nfile '{esc(reel)}'\nduration {join_at:.6f}\nfile '{esc(outro)}'\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    # -copyts keeps the reel's own edit list (AAC priming) instead of shifting the whole file by it
    cmd = ["ffmpeg", "-v", "fatal", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0", "-c", "copy", "-copyts",
           "-video_track_timescale", str(info["v_timescale"])]
    if "audio" in info:
        cmd += ["-movie_timescale", str(info["audio"]["timescale"])]
    run(cmd + ["-movflags", "+faststart", str(out)])
    report["out"] = str(out)
    report["outro_segment"] = str(outro)
    if not a.workdir and not a.keep:
        shutil.rmtree(work, ignore_errors=True)
        report.pop("outro_segment")
    print(json.dumps(report, ensure_ascii=False))


# ----------------------------------------------------------------------------------------------
# verify
# ----------------------------------------------------------------------------------------------
def packet_bytes(path, sel, n=None):
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-map", f"0:{sel}", "-c", "copy"]
    if n is not None:
        cmd += [f"-frames:{sel[0]}", str(n)]
    cmd += ["-f", "data", "-"]
    return run(cmd, capture_output=True).stdout


def frame_hashes(path, n):
    """md5 of each decoded video frame of the first n (framemd5 muxer), as a list of strings."""
    p = run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-frames:v", str(n), "-f", "framemd5", "-"],
            capture_output=True, text=True, check=False)
    return [l.rsplit(",", 1)[-1].strip() for l in p.stdout.splitlines() if l and not l.startswith("#")]


def packets(path, sel):
    return ffprobe_json(path, "-select_streams", sel, "-show_entries", "packet=pts_time,dts_time,duration_time,size")["packets"]


def cmd_verify(a):
    reel, out = Path(a.video), Path(a.out)
    ri, oi = probe_reel(reel), probe_reel(out)
    res = {"checks": {}}
    ok = True

    def chk(name, cond, **kw):
        nonlocal ok
        res["checks"][name] = {"ok": bool(cond), **kw}
        ok &= bool(cond)

    # 1) the reel's packets are byte-identical at the head of the output
    if "audio" in ri:
        ra = packet_bytes(reel, "a:0")
        oa = packet_bytes(out, "a:0", ri["a_packets"])
        chk("audio_packets_md5", hashlib.md5(ra).hexdigest() == hashlib.md5(oa).hexdigest(),
            reel=hashlib.md5(ra).hexdigest(), out_first_n=hashlib.md5(oa).hexdigest(), n=ri["a_packets"])
        chk("audio_extradata_kept", ri["audio"]["extradata"] == oi["audio"]["extradata"],
            profile=oi["audio"]["profile"], rate=oi["audio"]["rate"], channels=oi["audio"]["channels"])
    rv = packet_bytes(reel, "v:0")
    ov = packet_bytes(out, "v:0", ri["v_packets"])
    same = hashlib.md5(rv).hexdigest() == hashlib.md5(ov).hexdigest()
    extra = {}
    if not same:
        # V27: packet bytes can differ in the container wrapping (parameter sets, SEI, length prefixes) while
        # the pictures are identical. Compare the decoded frames of the reel's head; the check passes only if
        # every one matches, and the report says which test passed.
        rf, of = frame_hashes(reel, ri["v_packets"]), frame_hashes(out, ri["v_packets"])
        same = bool(rf) and rf == of
        extra = {"by": "decoded_framemd5" if same else "failed", "frames": len(rf),
                 "first_diff": next((i for i, (x, y) in enumerate(zip(rf, of)) if x != y), None)}
    chk("video_packets_md5", same,
        reel=hashlib.md5(rv).hexdigest(), out_first_n=hashlib.md5(ov).hexdigest(), n=ri["v_packets"], **extra)
    # 2) full decode, 0 errors
    p = run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0", "-f", "null", "-"], capture_output=True, text=True, check=False)
    errs = [l for l in p.stderr.splitlines() if l.strip()]
    # The outro's AAC-LC frames carry no SBR/PS payload (ffmpeg has no HE-AAC encoder). Under the reel's
    # HE-AACv2 config, FFmpeg logs this once on the first such frame and turns SBR off (aacsbr.c), then
    # decodes cleanly. It is reported separately; any other message fails the check.
    sbr = [l for l in errs if "No quantized data read for sbr_dequant" in l]
    other = [l for l in errs if l not in sbr]
    chk("decode_errors", p.returncode == 0 and not other and len(sbr) <= 1, other_errors=len(other),
        sbr_turnoff_messages=len(sbr), first=errs[:3])
    # 3) size / fps / pix_fmt / colour tags
    same = all(ri[k] == oi[k] for k in ("w", "h", "fps_num", "fps_den", "pix_fmt", "color_space", "color_transfer", "color_primaries"))
    chk("format_match", same, size=f"{oi['w']}x{oi['h']}", fps=f"{oi['fps_num']}/{oi['fps_den']}", pix_fmt=oi["pix_fmt"])
    # 4) durations
    fr = 1 / ri["fps"]
    n_out_frames = oi["v_packets"]
    outro_frames = n_out_frames - ri["v_packets"]
    exp_v = ri["v_end"] + outro_frames * fr
    chk("video_duration", abs(oi["v_end"] - exp_v) < 0.5 * fr, reel=round(ri["v_end"], 4), out=round(oi["v_end"], 4),
        outro=round(outro_frames * fr, 4), outro_frames=outro_frames, expected=round(exp_v, 4))
    if a.seconds:
        chk("outro_length", abs(outro_frames * fr - a.seconds) < 0.5 * fr, seconds=round(outro_frames * fr, 4))
    if "audio" in ri:
        chk("audio_duration", abs(oi["a_end"] - oi["v_end"]) < 0.1, audio_end=round(oi["a_end"], 4), video_end=round(oi["v_end"], 4))
        # 5) join timing: reel tracks end where they ended; outro tracks start right there
        vp = packets(out, "v:0")
        ap = packets(out, "a:0")
        outro_v_start = min(float(x["pts_time"]) for x in vp[ri["v_packets"]:])
        outro_a_start = float(ap[ri["a_packets"]]["pts_time"])
        v_gap = outro_v_start - ri["v_end"]
        a_gap = outro_a_start - ri["a_end"]
        # the outro's own sound is laid out for audio starting at max(0, reel a_end - v_end) after its first frame
        # (since 2026-12-01 also before it, when the reel's audio ends before its video)
        intended = ri["a_end"] - ri["v_end"]
        drift = (outro_a_start - outro_v_start) - intended
        chk("join_av_drift", abs(drift) <= fr and abs(v_gap) <= fr and abs(a_gap) <= fr,
            video_gap_ms=round(v_gap * 1000, 2), audio_gap_ms=round(a_gap * 1000, 2), drift_ms=round(drift * 1000, 2),
            frame_ms=round(fr * 1000, 2))
    res["passed"] = ok
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if ok else 1


# ----------------------------------------------------------------------------------------------
# contact sheet
# ----------------------------------------------------------------------------------------------
def cmd_sheet(a):
    info = probe_reel(a.video)
    fps = info["fps"]
    seconds = a.seconds
    n_total = info["v_packets"]
    join = n_total - int(round(seconds * fps))        # first outro frame index
    picks = [join - 1, join] + [join + int(round(x * fps)) for x in np.linspace(0.2, seconds - 1 / fps, a.count - 2)]
    picks = sorted(set(min(n_total - 1, p) for p in picks))
    W, H = info["w"], info["h"]
    tw = a.tile_w
    th = int(tw * H / W)
    cols = a.cols
    rows = math.ceil(len(picks) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 40)), (18, 18, 22))
    sel = "+".join(f"eq(n\\,{p})" for p in picks)
    raw = run(["ffmpeg", "-v", "error", "-i", str(a.video), "-vf", f"select='{sel}',scale={tw}:{th}:flags=lanczos",
               "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    fb = tw * th * 3
    dr = ImageDraw.Draw(sheet)
    lab = ImageFont.truetype(str(find_font("SomarSans-Bold.ttf", FONTS_DIR)), 22)
    for i, p in enumerate(picks):
        fr = np.frombuffer(raw[i * fb:(i + 1) * fb], np.uint8).reshape(th, tw, 3)
        x, y = (i % cols) * tw, (i // cols) * (th + 40)
        sheet.paste(Image.fromarray(fr), (x, y + 40))
        t = (p - join) / fps
        tag = "reel last" if p == join - 1 else ("JOIN (outro f0)" if p == join else f"outro {t:.2f}s")
        dr.text((x + 10, y + 8), f"f{p}  {tag}", font=lab, fill=(240, 240, 240))
    sheet.save(a.out)
    print(json.dumps({"sheet": str(a.out), "frames": picks}))


# ----------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--seconds", type=float, default=3.0)
        p.add_argument("--avatar", default=str(DEFAULT_AVATAR))
        p.add_argument("--name", default=NAME)
        p.add_argument("--handle", default=HANDLE)
        p.add_argument("--fonts-dir", default=str(FONTS_DIR))
        p.add_argument("--tap", type=float, default=1.9, help="time of the follow tap (s)")

    p = sub.add_parser("avatar", help="cut the circular avatar from the profile screenshot")
    p.add_argument("--screenshot", default=str(DEFAULT_SCREENSHOT))
    p.add_argument("--out", default=str(DEFAULT_AVATAR))
    p.add_argument("--size", type=int, default=600)
    p.add_argument("--photo-cx", type=float, default=1127.5)
    p.add_argument("--photo-cy", type=float, default=522.0)
    p.add_argument("--photo-r", type=float, default=143.0)
    p.add_argument("--cx", type=float, default=1127.5)
    p.add_argument("--cy", type=float, default=530.0)
    p.add_argument("--r", type=float, default=135.0)
    p.add_argument("--badge-x", type=float, default=1236.0)
    p.add_argument("--badge-y", type=float, default=630.0)
    p.add_argument("--badge-r", type=float, default=52.0)
    p.add_argument("--dots-box", type=int, nargs=4, default=[1034, 424, 1092, 462])
    p.set_defaults(fn=cmd_avatar)

    p = sub.add_parser("render", help="render the outro alone")
    common(p)
    p.add_argument("--out", required=True)
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--size", default="1080x1920")
    p.add_argument("--bg", default=None, help="a frame image, or a video whose last frame is used")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("append", help="render a matching outro and join it to the reel (stream copy)")
    common(p)
    p.add_argument("--video", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--level-db", type=float, default=-17.0, help="peak level of the outro sound (dBFS)")
    p.add_argument("--workdir", default=None, help="keep intermediate files here")
    p.add_argument("--keep", action="store_true")
    p.set_defaults(fn=cmd_append)

    p = sub.add_parser("verify", help="check a joined file against its reel")
    p.add_argument("--video", required=True, help="the original reel")
    p.add_argument("--out", required=True, help="the reel with the outro")
    p.add_argument("--seconds", type=float, default=3.0)
    p.set_defaults(fn=cmd_verify)

    p = sub.add_parser("sheet", help="contact sheet of the join and the outro")
    p.add_argument("--video", required=True, help="the reel with the outro")
    p.add_argument("--out", required=True)
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--tile-w", type=int, default=540)
    p.set_defaults(fn=cmd_sheet)

    a = ap.parse_args(argv)
    return a.fn(a) or 0


if __name__ == "__main__":
    sys.exit(main())
