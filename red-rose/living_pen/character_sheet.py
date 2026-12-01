"""Character sheets measured from a reference, and a likeness check against them (2026-11-30).

The owner asked for videos with "the same characters, to the millimetre". A pen cannot promise identity by eye, so it
measures: each character gets a sheet of named colour regions (median colour in CIE Lab) and proportions in head
units, read from reference frames. Any later drawing is scored against that sheet: colour error per region as
Delta E 2000-lite (CIE76 on Lab), proportions as ratios. Books: Hart p.22 and Hammond p.116 (measure, don't guess),
Illusion of Life p.548 (model sheets keep a character the same across artists).

Sheets made from the owner's private references live outside Git (e.g. ~/.red-rose or the project folder).
"""
import json
import math

import numpy as np


def _lin(c):
    c = np.asarray(c, np.float64) / 255.
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def lab(rgb):
    """sRGB 0..255 -> CIE Lab (D65)."""
    r, g, b = _lin(rgb)
    x = (.4124 * r + .3576 * g + .1805 * b) / .95047
    y = .2126 * r + .7152 * g + .0722 * b
    z = (.0193 * r + .1192 * g + .9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116  # noqa: E731
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(a, b):
    return math.dist(lab(a), lab(b))


def region_colour(image, box):
    """Median RGB of a box (x0, y0, x1, y1) in an RGB image or array; the median ignores speculars and seams."""
    a = np.asarray(image.convert("RGB") if hasattr(image, "convert") else image)
    x0, y0, x1, y1 = (int(v) for v in box)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("empty box")
    px = a[y0:y1, x0:x1].reshape(-1, 3)
    return tuple(int(v) for v in np.median(px, axis=0))


def make_sheet(name, frames, regions, landmarks=None, notes=""):
    """frames: list of images; regions: {part: [(frame_index, box), ...]}; landmarks: {name: (x, y)} on one frame.

    Colours are the median over all samples of a part, so one odd frame does not decide a colour.
    """
    parts = {}
    for part, samples in regions.items():
        cols = [region_colour(frames[i], box) for i, box in samples]
        med = tuple(int(v) for v in np.median(np.array(cols), axis=0))
        spread = max(delta_e(c, med) for c in cols)
        parts[part] = {"rgb": med, "hex": "#%02X%02X%02X" % med, "samples": len(cols), "spread_de": round(spread, 1)}
    sheet = {"name": name, "parts": parts, "notes": notes}
    if landmarks:
        sheet["proportions"] = proportions(landmarks)
    return sheet


def proportions(lm):
    """Head-unit proportions from landmarks: head_top, chin, feet; optional eye_l, eye_r, shoulder_l, shoulder_r."""
    head = lm["chin"][1] - lm["head_top"][1]
    if head <= 0:
        raise ValueError("chin must be below head_top")
    p = {"heads_tall": round((lm["feet"][1] - lm["head_top"][1]) / head, 2)}
    if "eye_l" in lm and "eye_r" in lm:
        p["eye_gap_per_head"] = round(math.dist(lm["eye_l"], lm["eye_r"]) / head, 3)
        p["eye_line"] = round(((lm["eye_l"][1] + lm["eye_r"][1]) / 2 - lm["head_top"][1]) / head, 3)
    if "shoulder_l" in lm and "shoulder_r" in lm:
        p["shoulders_per_head"] = round(math.dist(lm["shoulder_l"], lm["shoulder_r"]) / head, 2)
    return p


def likeness(sheet, image, boxes, landmarks=None, max_de=8.0, max_ratio=.06):
    """Score a drawing against a sheet. boxes: {part: box in the drawing}. Returns per-part errors and an ok flag.

    max_de 8 is a visible but small colour difference; proportions may differ by 6% at most.
    """
    out = {"parts": {}, "proportions": {}}
    for part, box in boxes.items():
        if part not in sheet["parts"]:
            raise ValueError("unknown part: %s" % part)
        got = region_colour(image, box)
        de = delta_e(got, sheet["parts"][part]["rgb"])
        out["parts"][part] = {"got": "#%02X%02X%02X" % got, "want": sheet["parts"][part]["hex"], "de": round(de, 1),
                              "ok": de <= max_de}
    if landmarks and "proportions" in sheet:
        got = proportions(landmarks)
        for k, want in sheet["proportions"].items():
            if k in got:
                err = abs(got[k] - want) / max(abs(want), 1e-6)
                out["proportions"][k] = {"got": got[k], "want": want, "err": round(err, 3), "ok": err <= max_ratio}
    checks = [v["ok"] for v in out["parts"].values()] + [v["ok"] for v in out["proportions"].values()]
    out["ok"] = bool(checks) and all(checks)
    out["worst"] = max(out["parts"].items(), key=lambda kv: kv[1]["de"])[0] if out["parts"] else None
    return out


def save(sheet, path):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(sheet, f, ensure_ascii=False, indent=1)
