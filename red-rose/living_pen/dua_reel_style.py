"""Dua-reel style layer for Living Pen films (measured from a reference reel).

Measured on a 1080x1920 30 fps dua reel (2026-12-02):
- header lockup, persistent on top of every shot and over black: green Hijri month
  (x 180-490, y 330-400), red Hijri day under it (centre x 330, y 450-520), white weekday
  title (x 540-890, y 440-560), white date (x 505-895, y 610-680) with a white underline at y 700;
  it rises ~40 px and fades in over the first 8 frames;
- one text line per shot, centred (x ~540, y 910-1000), white with a soft dark shadow; it
  fades in while growing from ~86% to 100% over ~12 frames and leaves with the shot;
- the handle, small and pale, centred at y ~1094;
- transitions: open from black (~9 frames), fast zoom-blur whips (~4 frames) between shots,
  one dip to black before the last shot.

All text is typeset anew from fonts (HarfBuzz/raqm shaping), never copied from frames.
Fonts are passed in by path and are not committed with this module.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
GREEN = (52, 196, 92)
RED = (214, 32, 44)
WHITE = (255, 255, 255)
HEADER_IN = 8
LINE_IN = 12
WHIP = 4
OPEN_BLACK = 9


def ease(q):
    q = min(1.0, max(0.0, q))
    return q * q * q * (q * (q * 6 - 15) + 10)


def _font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def _text_layer(text, font, fill, box_w, box_h, anchor_xy, shadow=(0, 0, 0), shadow_alpha=200,
                blur=6, offset=(3, 4), stroke=0, stroke_fill=(0, 0, 0), direction="rtl"):
    """RGBA layer of WxH with shaped RTL text centred on anchor_xy, plus soft shadow."""
    layer = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    sh = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer); ds = ImageDraw.Draw(sh)
    kw = dict(font=font, anchor="mm", direction=direction, language="ar" if direction == "rtl" else "en")
    ds.text((anchor_xy[0] + offset[0], anchor_xy[1] + offset[1]), text, fill=(*shadow, shadow_alpha),
            stroke_width=stroke + 2, stroke_fill=(*shadow, shadow_alpha), **kw)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    d.text(anchor_xy, text, fill=(*fill, 255), stroke_width=stroke, stroke_fill=(*stroke_fill, 255), **kw)
    return Image.alpha_composite(sh, layer)


def fit_size(text, font_path, max_w, start, minimum=40):
    size = start
    while size > minimum:
        f = _font(font_path, size)
        x0, _, x1, _ = f.getbbox(text, direction="rtl", language="ar")
        if x1 - x0 <= max_w:
            return size
        size -= 4
    return minimum


class DuaStyle:
    def __init__(self, fonts, month, day_ar, weekday, date_text, handle="@elkosif"):
        self.fonts = {k: Path(v) for k, v in fonts.items()}
        for k in ("title", "line", "latin"):
            if k not in self.fonts or not self.fonts[k].is_file():
                raise ValueError("font missing: " + k)
        hdr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for layer in (
            _text_layer(month, _font(self.fonts["title"], 74), GREEN, W, H, (335, 362), blur=4, stroke=2, stroke_fill=(10, 40, 20)),
            _text_layer(day_ar, _font(self.fonts["title"], 72), RED, W, H, (330, 482), blur=4, stroke=2, stroke_fill=(50, 0, 0)),
            _text_layer(weekday, _font(self.fonts["title"], 118), WHITE, W, H, (715, 492), blur=7),
            _text_layer(date_text, _font(self.fonts["latin"], 74), WHITE, W, H, (700, 646), blur=6, direction="ltr"),
        ):
            hdr = Image.alpha_composite(hdr, layer)
        ImageDraw.Draw(hdr).line([(502, 700), (900, 700)], fill=(255, 255, 255, 235), width=5)
        self.header = np.asarray(hdr, np.float32) / 255
        self.handle = np.asarray(_text_layer(handle, _font(self.fonts["latin"], 30), (235, 235, 235), W, H, (540, 1094),
                                             blur=3, shadow_alpha=160, offset=(1, 2), direction="ltr"), np.float32) / 255
        self._lines = {}

    def line_layer(self, text):
        if text not in self._lines:
            size = fit_size(text, self.fonts["line"], 860, 104)
            self._lines[text] = np.asarray(_text_layer(text, _font(self.fonts["line"], size), WHITE, W, H, (540, 955),
                                                       blur=7, shadow_alpha=230, stroke=1, stroke_fill=(30, 20, 20)),
                                           np.float32) / 255
        return self._lines[text]

    @staticmethod
    def _over(rgb, rgba, alpha=1.0):
        a = rgba[..., 3:4] * alpha
        return rgb * (1 - a) + rgba[..., :3] * 255 * a

    @staticmethod
    def _scaled(rgba, s, cx=540, cy=955):
        if abs(s - 1) < 1e-3:
            return rgba
        import cv2
        m = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        return cv2.warpAffine(rgba, m, (W, H), flags=cv2.INTER_LINEAR)

    def shot_text(self, rgb, text, i, shot_len, text_start=0):
        """Draw the shot's line (fade + grow in) and the handle onto a footage frame."""
        rgb = self._over(rgb, self.handle, .85)
        if text:
            q = (i - text_start) / LINE_IN
            if q > 0:
                e = ease(q)
                rgb = self._over(rgb, self._scaled(self.line_layer(text), .86 + .14 * e), e)
        return rgb

    def header_on(self, rgb, film_frame):
        q = ease((film_frame + 1) / HEADER_IN)
        if q >= 1:
            return self._over(rgb, self.header)
        shifted = np.roll(self.header, int(round(40 * (1 - q))), axis=0)
        return self._over(rgb, shifted, q)


def whip(a, b, k, n=WHIP):
    """Zoom-blur whip from frame a to frame b; k = 0..n-1."""
    import cv2
    t = (k + 1) / (n + 1)
    src = a if t < .5 else b
    s = 1 + .35 * math.sin(math.pi * t)
    acc = np.zeros_like(src, np.float32)
    for j in range(6):
        sj = 1 + (s - 1) * (j + 1) / 6
        m = np.float32([[sj, 0, W / 2 * (1 - sj)], [0, sj, H / 2 * (1 - sj)]])
        acc += cv2.warpAffine(src.astype(np.float32), m, (W, H), borderMode=cv2.BORDER_REFLECT)
    return acc / 6
