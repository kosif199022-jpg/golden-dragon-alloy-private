#!/usr/bin/env python3
"""pen_measure: measure -> model -> draw -> compare -> correct, with an error certificate for every result.

  pen_measure_cli.py fontclone IMG --text "..." [--box X0 Y0 X1 Y1] [--ink white|dark|auto] [--fonts DIR ...] --out DIR [--exact]
  pen_measure_cli.py draw MODEL.json --text "..." --out new.png [--canvas H W] [--xr X --yb Y]
  pen_measure_cli.py cutout IMG (--box X Y W H | --mask M.png) --out DIR
  pen_measure_cli.py complete IMG --mask HOLE.png --out DIR
  pen_measure_cli.py bench --bg FRAME.png --out DIR [--n 6]
Levels: exact (vector + residual, same size/place), modelled (new words from a fitted font model), inferred (completion).
Dua reels: lettering must be the modelled level (RD_RULES 13: never source text pixels); --exact is for archives/proofs.
"""
import argparse, glob, json, os, sys, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pen_measure import fontclone as F, cutout as C, complete as P, metrics as M

FONT_DIRS = ['~/.red-rose/fonts/dxhmen', '~/.red-rose/fonts/kosif', '~/.red-rose/libraries/fonts-library-v1/_extracted',
             '~/.red-rose/fonts/google']

def font_list(dirs):
    out = []
    for d in dirs or FONT_DIRS:
        for ext in ('ttf', 'otf'): out += glob.glob(os.path.join(os.path.expanduser(d), '**', '*.' + ext), recursive=True)
    return sorted(set(out))

def save_rgba_cov(path, cov, rgb=(255, 255, 255)):
    im = np.zeros(cov.shape + (4,), np.uint8); im[..., :3] = rgb[::-1]; im[..., 3] = np.clip(cov * 255 + .5, 0, 255).astype(np.uint8)
    cv2.imwrite(path, im)

def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('fontclone'); a.add_argument('image'); a.add_argument('--text', required=True)
    a.add_argument('--box', nargs=4, type=int); a.add_argument('--ink', default='auto'); a.add_argument('--fonts', nargs='*')
    a.add_argument('--top', type=int, default=3); a.add_argument('--out', required=True); a.add_argument('--exact', action='store_true'); a.add_argument('--fast', action='store_true', help='skip the full-resolution fit of the winning font')
    a.add_argument('--ltr', action='store_true'); a.add_argument('--no-trace', action='store_true')
    d = sub.add_parser('draw'); d.add_argument('model'); d.add_argument('--text', required=True); d.add_argument('--out', required=True)
    d.add_argument('--canvas', nargs=2, type=int); d.add_argument('--xr', type=float); d.add_argument('--yb', type=float)
    c = sub.add_parser('cutout'); c.add_argument('image'); c.add_argument('--box', nargs=4, type=int); c.add_argument('--mask'); c.add_argument('--out', required=True)
    k = sub.add_parser('complete'); k.add_argument('image'); k.add_argument('--mask', required=True); k.add_argument('--out', required=True)
    b = sub.add_parser('bench'); b.add_argument('--bg', required=True); b.add_argument('--out', required=True); b.add_argument('--n', type=int, default=6)
    b.add_argument('--fonts', nargs='*')
    o = ap.parse_args()
    if o.cmd != 'draw': os.makedirs(o.out, exist_ok=True)
    if o.cmd == 'fontclone':
        img = cv2.imread(o.image)
        if o.box: x0, y0, x1, y1 = o.box; img = img[y0:y1, x0:x1]
        cov = F.coverage_from_image(img, o.ink)
        fonts = font_list(o.fonts)
        model, cl, cert = F.clone(cov, o.text, fonts, rtl=not o.ltr, top=o.top, full=not o.fast)
        model['box'] = o.box
        json.dump(model, open(f'{o.out}/model.json', 'w'), ensure_ascii=False, indent=1, default=float)
        save_rgba_cov(f'{o.out}/clone.png', cl); save_rgba_cov(f'{o.out}/source_coverage.png', cov)
        cv2.imwrite(f'{o.out}/diff.png', F.diff_image(cov, cl))
        if o.exact:
            from pen_measure.residual_clone import build_clone, save_package
            rgba = np.dstack([img[..., ::-1], np.full(img.shape[:2], 255, np.uint8)])
            r = build_clone(rgba); save_package(r, f'{o.out}/exact'); cert['exact_level'] = r.certificate['reconstruction']
        route = 'font'
        if not cert['passed'] and not o.no_trace:          # no font met the bounds: draw new vector paths from the source
            contours, tc, tcert = F.trace(cov)
            tcert['font_attempt'] = dict(font=model['font_name'], checks=cert['checks'], candidates=cert.get('candidates'))
            open(f'{o.out}/trace.svg', 'w').write(F.contours_svg(contours, cov.shape[1], cov.shape[0]))
            save_rgba_cov(f'{o.out}/trace.png', tc); cv2.imwrite(f'{o.out}/trace_diff.png', F.diff_image(cov, tc))
            cert, route = tcert, 'vector-trace'
        cert['route'] = route
        json.dump(cert, open(f'{o.out}/certificate.json', 'w'), ensure_ascii=False, indent=1, default=float)
        print(json.dumps(dict(route=route, font=model['font_name'], passed=cert['passed'], checks=cert['checks']), ensure_ascii=False, default=float))
        sys.exit(0 if cert['passed'] else 1)
    if o.cmd == 'draw':
        m = json.load(open(o.model)); cov = F.draw_new(m, o.text, o.canvas, o.xr, o.yb); save_rgba_cov(o.out, cov); print(o.out)
    if o.cmd == 'cutout':
        img = cv2.imread(o.image); mask = cv2.imread(o.mask, 0) if o.mask else None
        box = (o.box[0], o.box[1], o.box[2], o.box[3]) if o.box else None
        rgba, al, unc, cert = C.cutout(img, box=box, mask=mask)
        cv2.imwrite(f'{o.out}/cutout.png', cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA)); cv2.imwrite(f'{o.out}/alpha.png', (al * 255).astype(np.uint8))
        cv2.imwrite(f'{o.out}/uncertainty.png', (np.clip(unc * 4, 0, 1) * 255).astype(np.uint8))
        json.dump(cert, open(f'{o.out}/certificate.json', 'w'), indent=1, default=float); print(json.dumps(cert['checks'], default=float))
    if o.cmd == 'complete':
        img = cv2.imread(o.image); hole = cv2.imread(o.mask, 0) > 127
        out, conf, cert = P.complete(img, hole)
        cv2.imwrite(f'{o.out}/completed.png', out); cv2.imwrite(f'{o.out}/confidence.png', (conf * 255).astype(np.uint8))
        json.dump(cert, open(f'{o.out}/certificate.json', 'w'), indent=1, default=float); print(cert['metrics']['method'], cert['level'])
    if o.cmd == 'bench':
        from pen_measure import bench as B
        fonts = font_list(o.fonts)
        rep = dict(fontclone=B.bench_fontclone(fonts, n=o.n))
        bg = cv2.imread(o.bg); bg = cv2.resize(bg, (540, 960), interpolation=cv2.INTER_AREA)
        cert, img, rgba, unc = B.bench_cutout(bg)
        cv2.imwrite(f'{o.out}/cutout_input.png', img); cv2.imwrite(f'{o.out}/cutout.png', cv2.cvtColor(rgba, cv2.COLOR_RGBA2BGRA))
        rep['cutout'] = cert
        rep['complete'] = B.bench_complete(bg)
        json.dump(rep, open(f'{o.out}/bench.json', 'w'), ensure_ascii=False, indent=1, default=float)
        print(json.dumps(dict(fontclone=rep['fontclone']['summary'], cutout=cert['checks'], complete=rep['complete']), ensure_ascii=False, default=float))

if __name__ == '__main__':
    main()
