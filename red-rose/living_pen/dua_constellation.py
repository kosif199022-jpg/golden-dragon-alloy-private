"""Constellation dua reel: a praying figure lights one star per supplication, then the stars
gather into one light. Everything is drawn by code (Living Pen soft nib for the icons and the
figure's rim light); the owner's audio is stream-copied untouched.

Job JSON keys
  audio        file whose audio stream is copied byte for byte
  frames       total frame count (30 fps)
  fonts        {"line": TTF, "latin": TTF}
  lines        [{"a": first_frame, "b": last_frame, "en": "...",
                 "parts": [["w"|"g", "text"], ...]  (one row, right to left)
                 or "rows": [{"parts": [...], "cx": x, "cy": y}, ...]}]
  stars        [{"line": index, "icon": droplet|crescent|compass|leaf|heart|wheat}]
  gather       {"start": f, "end": f}   stars travel to the centre and fuse
  title        {"start": f, "rows": [[parts...], [parts...]]}
  handle       "@elkosif"
Frames inside a line window show its text with a hard cut, as measured on the reference.
"""
from __future__ import annotations

import json
import math
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .story_painter import apply_mark

W, H, FPS = 1080, 1920, 30
HORIZON = 1150
HAND = (598, 966)
CENTER = (540, 740)
GOLD_TOP, GOLD_BOT, GOLD_EDGE = (255, 238, 176), (246, 196, 92), (150, 100, 34)
WHITE_TOP, WHITE_BOT, WHITE_EDGE = (255, 255, 255), (222, 222, 236), (120, 118, 140)
ICON_COLORS = {"droplet": (196, 220, 255), "crescent": (255, 214, 130), "compass": (255, 238, 196),
               "leaf": (130, 232, 212), "heart": (255, 166, 156), "wheat": (255, 204, 112)}


def ease_out(t):
    t = min(1.0, max(0.0, t)); return 1 - (1 - t) ** 3


def ease_io(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)


def overshoot(t, s=1.9):
    """Disney squash-and-settle pop: 0 -> ~1.15 -> 1."""
    t = min(1.0, max(0.0, t)); t -= 1
    return t * t * ((s + 1) * t + s) + 1


def star_positions(n, radius=400, base=(540, 1000)):
    angles = np.linspace(155, 25, n)
    return [(base[0] + radius * math.cos(math.radians(a)), base[1] - radius * math.sin(math.radians(a)))
            for a in angles]


# ------------------------------------------------------------------------------------ static art
def sky(seed=7):
    y = np.arange(H, dtype=np.float32)[:, None]
    top, hor = np.array([10, 19, 40], np.float32), np.array([30, 54, 92], np.float32)
    g1, g2 = np.array([12, 17, 30], np.float32), np.array([5, 8, 15], np.float32)
    t = np.clip(y / HORIZON, 0, 1)[..., None]
    up = top + (hor - top) * t ** 1.4
    t2 = np.clip((y - HORIZON) / (H - HORIZON), 0, 1)[..., None]
    down = g1 + (g2 - g1) * t2
    img = np.where((y < HORIZON)[..., None], up, down) * np.ones((1, W, 1), np.float32)
    rng = np.random.default_rng(seed)
    img += rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)   # paper grain
    return img


def twinkle_field(seed=11, n=170):
    rng = np.random.default_rng(seed)
    pts = np.c_[rng.uniform(0, W, n), rng.uniform(0, H, n), rng.uniform(.6, 2.2, n),
                rng.uniform(0, 6.28, n), rng.uniform(.5, 1.6, n)]
    return pts


@lru_cache(maxsize=None)
def figure_sprite():
    """A figure kneeling on its heels, both palms raised in dua, drawn at 4x then reduced.
    The lit edge is a Living Pen nib pass along the rim facing the sky."""
    s = 4; im = Image.new("RGBA", (300 * s, 260 * s), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ink = (6, 10, 20, 255); ox = 150
    P = lambda pts: [((ox + x) * s, y * s) for x, y in pts]
    d.ellipse(P([(-20, 22), (22, 66)])[0] + P([(22, 66)])[0], fill=ink)                     # head
    d.polygon(P([(-12, 70), (14, 72), (28, 92), (34, 140), (44, 196), (86, 230), (90, 252), (-52, 252),
                 (-60, 222), (-44, 160), (-32, 98)]), fill=ink)                              # kneeling robe
    for dx in (0, 9):                                                                       # forearms up, palms open
        d.line(P([(18 + dx * .4, 100), (46 + dx, 128), (52 + dx, 82)]), fill=ink, width=13 * s, joint="curve")
        d.ellipse(P([(44 + dx, 64), (60 + dx, 88)])[0] + P([(60 + dx, 88)])[0], fill=ink)
    im = im.resize((300, 260), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32); alpha = a[..., 3] / 255
    edge = np.clip(alpha - np.roll(np.roll(alpha, -2, 1), 2, 0), 0, 1)     # side facing up-right
    rim = np.zeros((260, 300, 3), np.float32)
    ys, xs = np.nonzero(edge > .35)
    for x, y in zip(xs, ys):
        apply_mark(rim, (float(x), float(y), 0.0, 0.0, 1.0, .5, 255, 214, 140))
    rim = np.asarray(Image.fromarray(np.uint8(rim)).filter(ImageFilter.GaussianBlur(.8))).astype(np.float32)
    lit = np.clip(rim.max(axis=2) / 255 * .9, 0, 1) * alpha
    a[..., :3] = a[..., :3] * (1 - lit[..., None]) + np.array([255, 214, 140], np.float32) * lit[..., None]
    return a


@lru_cache(maxsize=None)
def glow_sprite(r, color):
    n = int(r * 2 + 1); yy, xx = np.mgrid[:n, :n] - r
    d = np.hypot(xx, yy) / r
    a = np.clip(1 - d, 0, 1) ** 2.2
    out = np.zeros((n, n, 4), np.float32); out[..., :3] = color; out[..., 3] = a
    return out


@lru_cache(maxsize=None)
def icon_sprite(kind, size=64):
    """Line icons drawn at 4x and reduced (anti-aliased), deep-navy ink on the star's disc."""
    s = 4; n = size * s; im = Image.new("RGBA", (n, n), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    col = (24, 34, 66, 255); c = n / 2; u = n / 64; w = int(4.2 * u)
    L = lambda pts, close=False: d.line([(c + x * u, c + y * u) for x, y in pts] + ([(c + pts[0][0] * u, c + pts[0][1] * u)] if close else []),
                                       fill=col, width=w, joint="curve")
    T = np.linspace(0, 2 * math.pi, 120)
    if kind == "droplet":
        L([(15 * math.sin(v) * math.sin(v / 2), 3 - 19 * math.cos(v)) for v in T], True)
    elif kind == "crescent":
        L([(17 * math.cos(v), 17 * math.sin(v)) for v in np.linspace(.75, 5.53, 60)]
          + [(7 + 12.5 * math.cos(v), 12.5 * math.sin(v)) for v in np.linspace(5.0, 1.28, 50)], True)
    elif kind == "compass":
        pts = []
        for k in range(8):
            r = 19 if k % 2 == 0 else 6; a_ = -math.pi / 2 + k * math.pi / 4
            pts.append((r * math.cos(a_), r * math.sin(a_)))
        L(pts, True)
    elif kind == "leaf":
        L([(13 * math.sin(v), -18 * math.cos(v)) for v in np.linspace(0, math.pi, 40)]
          + [(-13 * math.sin(v), 18 * math.cos(v)) for v in np.linspace(0, math.pi, 40)], True)
        L([(0, -12), (0, 22)])
    elif kind == "heart":
        L([(1.05 * 16 * math.sin(v) ** 3, -1.05 * (13 * math.cos(v) - 5 * math.cos(2 * v) - 2 * math.cos(3 * v) - math.cos(4 * v)) + 2)
           for v in T], True)
        L([(-3, -4), (2, 1), (-2, 5), (3, 10)])            # mended crack
    elif kind == "wheat":
        L([(0, 22), (0, -20)])
        for k in range(4):
            yb = 10 - k * 9
            L([(-9, yb - 7), (0, yb)]); L([(9, yb - 7), (0, yb)])
    return np.asarray(im.resize((size, size), Image.LANCZOS)).astype(np.float32)


@lru_cache(maxsize=None)
def solid_disc(r, color):
    n = 2 * r + 3; yy, xx = np.mgrid[:n, :n] - (r + 1)
    a = np.clip(r + .5 - np.hypot(xx, yy), 0, 1)
    tint = np.array(color, np.float32) * .35 + np.array([255, 250, 238], np.float32) * .65
    out = np.zeros((n, n, 4), np.float32); out[..., :3] = tint; out[..., 3] = a
    return out


def paste(dst, spr, cx, cy, alpha=1.0, add=False):
    h, w = spr.shape[:2]; x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if xa >= xb or ya >= yb:
        return
    s = spr[ya - y0:yb - y0, xa - x0:xb - x0]; a = (s[..., 3:4] / (255 if s[..., 3].max() > 1.01 else 1)) * alpha
    region = dst[ya:yb, xa:xb]
    if add:
        region += s[..., :3] * a
    else:
        region += (s[..., :3] - region) * a


def scaled(spr, k):
    if abs(k - 1) < 1e-3:
        return spr
    h, w = spr.shape[:2]; nh, nw = max(2, int(h * k)), max(2, int(w * k))
    im = Image.fromarray(np.uint8(np.clip(spr, 0, 255)), "RGBA").resize((nw, nh), Image.BILINEAR)
    return np.asarray(im).astype(np.float32)


# ------------------------------------------------------------------------------------ typography
@lru_cache(maxsize=None)
def font(path, size):
    return ImageFont.truetype(path, size)


def text_row(parts, fpath, size, maxw=980):
    """Bevelled two-tone Arabic row (right to left), returns float RGBA."""
    while True:
        f = font(fpath, size); gap = int(size * .32)
        widths = [f.getbbox(t, direction="rtl")[2] - f.getbbox(t, direction="rtl")[0] for _, t in parts]
        total = sum(widths) + gap * (len(parts) - 1)
        if total <= maxw or size < 40:
            break
        size -= 4
    pad = 30; h = int(size * 1.9); im = Image.new("RGBA", (total + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    x = im.width - pad
    layers = []
    for (tone, t), wd in zip(parts, widths):
        x -= wd
        layers.append((tone, t, x)); x -= gap
    shadow = Image.new("L", im.size, 0); ds = ImageDraw.Draw(shadow)
    for tone, t, x in layers:
        bb = f.getbbox(t, direction="rtl")
        ds.text((x - bb[0], pad + 10 + size * .22), t, font=f, fill=200, direction="rtl")
    shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    im.paste((0, 0, 0, 255), (0, 0), shadow.point(lambda v: int(v * .75)))
    for tone, t, x in layers:
        bb = f.getbbox(t, direction="rtl")
        top, bot, edge = (GOLD_TOP, GOLD_BOT, GOLD_EDGE) if tone == "g" else (WHITE_TOP, WHITE_BOT, WHITE_EDGE)
        m = Image.new("L", im.size, 0); ImageDraw.Draw(m).text((x - bb[0], pad + size * .22), t, font=f, fill=255,
                                                              direction="rtl")
        for k in range(5, 0, -1):                                    # extruded edge (bevel depth)
            im.paste(edge + (255,), (0, k), m)
        grad = np.linspace(0, 1, im.height)[:, None, None]
        fill = (np.array(top) * (1 - grad) + np.array(bot) * grad) * np.ones((1, im.width, 1))
        fimg = Image.fromarray(np.uint8(fill)); im.paste(fimg, (0, 0), m)
    return np.asarray(im).astype(np.float32)


def latin(text, fpath, size, color):
    f = font(fpath, size); bb = f.getbbox(text)
    im = Image.new("RGBA", (bb[2] - bb[0] + 20, bb[3] - bb[1] + 24), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - bb[0], 10 - bb[1]), text, font=f, fill=color + (255,))
    return np.asarray(im).astype(np.float32)


# ------------------------------------------------------------------------------------ the scene
class ConstellationReel:
    def __init__(self, job):
        self.job = job; self.base = sky(); self.field = twinkle_field()
        self.stars = job["stars"]; self.pos = star_positions(len(self.stars))
        fl, fa = job["fonts"]["line"], job["fonts"]["latin"]
        self.rows = []
        for ln in job["lines"]:
            rows = ln.get("rows") or [{"parts": ln["parts"], "cx": 540, "cy": 1128}]
            self.rows.append([(text_row(r["parts"], fl, r.get("size", 104)), r.get("cx", 540), r.get("cy", 1128))
                              for r in rows])
        self.en = [latin(ln["en"], fa, 36, (214, 218, 230)) for ln in job["lines"]]
        t = job.get("title")
        self.title = [text_row(r, fl, 66, 760) for r in t["rows"]] if t else []
        self.handle = latin(job.get("handle", "@elkosif"), fa, 30, (150, 156, 172))
        self.fig = figure_sprite()
        self.start = [job["lines"][s["line"]]["a"] for s in self.stars]

    def gather_t(self, f):
        g = self.job.get("gather")
        return 0.0 if not g else ease_io((f - g["start"]) / max(1, g["end"] - g["start"]))

    def frame(self, f):
        img = self.base.copy(); gt = self.gather_t(f)
        # radial dawn behind the gathered light
        if gt > 0:
            yy, xx = np.ogrid[:H, :W]
            d = np.hypot(xx - CENTER[0], (yy - CENTER[1]) * .85) / 700
            glow = np.clip(1 - d, 0, 1) ** 1.6 * gt
            img += glow[..., None] * np.array([46, 92, 112], np.float32)
        for x, y, r, ph, sp in self.field:                           # twinkling stars
            a = .35 + .3 * math.sin(ph + f * .12 * sp)
            paste(img, glow_sprite(max(1, int(r * 2)), (220, 228, 255)), x, y, a, add=True)
        # horizon line
        img[HORIZON - 1:HORIZON + 1] += np.array([60, 56, 40], np.float32) * .6
        # guide arc draws on (frames 0..12)
        arc = ease_out(f / 12) * (1 - gt)
        if arc > 0:
            for k in range(int(70 * arc)):
                a = math.radians(160 - k * 2)
                paste(img, glow_sprite(2, (150, 170, 210)), 540 + 430 * math.cos(a), 1000 - 430 * math.sin(a), .5, add=True)
        breath = 1 + .006 * math.sin(f * .21)
        # threads and stars
        cur = []
        for i, s in enumerate(self.stars):
            a0 = self.start[i]
            if f < a0:
                continue
            tt = (f - a0)
            px, py = self.pos[i]
            px = px + (CENTER[0] + 26 * math.cos(i * 1.05) - px) * gt
            py = py + (CENTER[1] + 22 * math.sin(i * 1.05) - py) * gt
            py += 4 * math.sin(f * .1 + i) * (1 - gt)                 # secondary drift
            reach = ease_out(tt / 7)
            hx, hy = HAND; ex, ey = hx + (px - hx) * reach, hy + (py - hy) * reach
            col = ICON_COLORS[s["icon"]]
            n = max(2, int(math.hypot(ex - hx, ey - hy) / 3))
            for k in range(n):
                u = k / n; sway = 6 * math.sin(u * math.pi) * math.sin(f * .07 + i)
                paste(img, glow_sprite(2, col), hx + (ex - hx) * u + sway, hy + (ey - hy) * u, .22 * (1 - .5 * gt), add=True)
            if tt >= 6:
                pop = overshoot((tt - 6) / 9) * (1 - .45 * gt)
                pulse = 1 + .05 * math.sin(f * .18 + i * 1.3)
                paste(img, glow_sprite(int(70 * pop * pulse) + 1, col), px, py, .55, add=True)
                core = glow_sprite(int(40 * pop) + 1, (255, 250, 236)); paste(img, core, px, py, .9)
                paste(img, solid_disc(int(27 * pop) + 1, col), px, py, .97)
                paste(img, scaled(icon_sprite(s["icon"]), .72 * pop), px, py, .95)
            cur.append((px, py))
        # fused light: two drawn-on rings and turning squares
        if gt > .55:
            k = ease_out((gt - .55) / .45)
            ring = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ring)
            for (dx, col) in ((-48, (255, 214, 120)), (48, (140, 230, 220))):
                d.arc([CENTER[0] + dx - 104, CENTER[1] - 104, CENTER[0] + dx + 104, CENTER[1] + 104],
                      -90, -90 + 360 * k, fill=col + (230,), width=4)
            for rot in (f * .6, 45 + f * .6):
                pts = [(CENTER[0] + 150 * math.cos(math.radians(rot + q * 90)),
                        CENTER[1] + 150 * math.sin(math.radians(rot + q * 90))) for q in range(4)]
                d.polygon(pts, outline=(230, 214, 160, int(110 * k)))
            ra = np.asarray(ring).astype(np.float32)
            a = ra[..., 3:4] / 255; img += (ra[..., :3] - img) * a
            paste(img, glow_sprite(int(160 * k) + 1, (255, 236, 190)), *CENTER, .6 * k, add=True)
        # figure (breathing, hands lift on each new star)
        lift = max([ease_out(1 - (f - a0) / 10) for a0 in self.start if 0 <= f - a0 < 10] + [0])
        fig = scaled(self.fig, breath)
        paste(img, fig, 540, HORIZON - fig.shape[0] / 2 - 2 * lift + 2)
        # text, hard cut inside measured windows
        for li, ln in enumerate(self.job["lines"]):
            if ln["a"] <= f <= ln["b"]:
                for spr, cx, cy in self.rows[li]:
                    paste(img, spr, cx, cy)
                paste(img, self.en[li], 540, 1252)
        t = self.job.get("title")
        if t and f >= t["start"]:
            k = ease_out((f - t["start"]) / 5)
            for r, spr in enumerate(self.title):
                paste(img, spr, 540, 262 + 95 * r + 14 * (1 - k), k)
        paste(img, self.handle, 540, 1793)
        return np.clip(img, 0, 255).astype(np.uint8)


def render(job, output, approved=False, start=0, end=None, crf=16):
    if not approved:
        raise PermissionError("render writes a file: pass --approve-write with the owner's yes")
    out = Path(output)
    if out.exists():
        raise FileExistsError(f"{out} exists; new files only")
    reel = ConstellationReel(job); end = job["frames"] if end is None else end
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-ss", f"{start / FPS:.4f}", "-t", f"{(end - start) / FPS:.4f}", "-i", job["audio"],
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", str(crf),
           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "copy", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(start, end):
        p.stdin.write(reel.frame(f).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
    return {"output": str(out), "frames": end - start}


def _add_args(ap):
    ap.add_argument("job"); ap.add_argument("output")
    ap.add_argument("--start", type=int, default=0); ap.add_argument("--end", type=int)
    ap.add_argument("--still", type=int, nargs="*", help="write PNG stills of these frames instead")
    ap.add_argument("--approve-write", action="store_true")


def _handle(a):
    job = json.loads(Path(a.job).read_text(encoding="utf-8"))
    if a.still:
        if not a.approve_write:
            raise SystemExit("pass --approve-write")
        reel = ConstellationReel(job); o = Path(a.output); o.mkdir(parents=True, exist_ok=True)
        for f in a.still:
            Image.fromarray(reel.frame(f)).save(o / f"still_{f:04d}.png")
        return
    print(json.dumps(render(job, a.output, a.approve_write, a.start, a.end)))
    return 0


def register(actions):
    p = actions.add_parser("dua-constellation", help="constellation dua reel drawn by code over the owner's audio")
    _add_args(p)
    p.set_defaults(ext_func=_handle)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="pen dua-constellation"); _add_args(ap)
    return _handle(ap.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
