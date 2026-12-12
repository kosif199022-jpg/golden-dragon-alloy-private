#!/usr/bin/env python3
"""Phone-readability size floor for dua reels (playbook 0.9, owner rule 2026-12-12).

Import SIZE_RULE in a compose script, or measure a finished still:
  python3 dua_size_rule.py check STILL.png --box line X0 Y0 X1 Y1 [--box day ...]
Each box is measured on bright, low-saturation (white text) or any-opaque ink when --alpha is given an RGBA overlay.
Exit 1 when an element is below its floor.
"""
import sys, json, argparse
import numpy as np

SIZE_RULE = {'line_width_longest': 0.90, 'line_min_h': 0.060, 'line_max_h': 0.095, 'line_max_w': 0.95,
             'day_min_h': 0.085, 'sub_min_h': 0.090, 'date_min_h': 0.025, 'small_min_h': 0.012}
KEY = {'line': 'line_min_h', 'day': 'day_min_h', 'sub': 'sub_min_h', 'date': 'date_min_h', 'small': 'small_min_h'}


def ink_height(mask, box, H):
    x0, y0, x1, y1 = [int(v) for v in box]
    ys = np.nonzero(mask[y0:y1, x0:x1].any(axis=1))[0]
    return (ys.max() - ys.min() + 1) / H if len(ys) else 0.0


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check'); c.add_argument('image'); c.add_argument('--alpha', action='store_true')
    c.add_argument('--box', nargs=5, action='append', metavar=('KIND', 'X0', 'Y0', 'X1', 'Y1'), required=True)
    a = ap.parse_args()
    from PIL import Image
    im = Image.open(a.image)
    if a.alpha:
        mask = np.asarray(im.convert('RGBA'))[..., 3] > 128
    else:
        hsv = np.asarray(im.convert('HSV')).astype(int)
        mask = (hsv[..., 2] > 225) & (hsv[..., 1] < 60)
    H = mask.shape[0]; rep = {}; ok = True
    for kind, *b in a.box:
        v = ink_height(mask, [float(t) for t in b], H); floor = SIZE_RULE[KEY[kind]]
        rep[kind] = {'ink_h': round(float(v), 4), 'floor': floor, 'ok': bool(v >= floor)}; ok = ok and bool(v >= floor)
    print(json.dumps(rep, ensure_ascii=False)); sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
