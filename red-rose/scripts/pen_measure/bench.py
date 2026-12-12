"""Ground-truth benchmarks: known fonts / known alphas / known pixels, distorted, then measured.
fontclone is scored on a HELD-OUT word it never saw while fitting (the honest test for 'new words in the same font')."""
import os, json, numpy as np, cv2
from . import fontclone as F, cutout as C, complete as P, metrics as M

TRAIN = ['اللهم اغفر لنا وارحمنا', 'يا رب السماوات والأرض', 'صباح الخير والبركة']
HELD = ['وتقبل منا دعاءنا', 'اجعل قلوبنا مطمئنة', 'برحمتك يا أرحم الراحمين']

def distort(cov, rng):
    img = (245 - cov * 225).astype(np.float32)
    img = cv2.GaussianBlur(img, (0, 0), float(rng.uniform(0.5, 1.1)))
    img += rng.normal(0, 2.0, img.shape)
    ok, b = cv2.imencode('.jpg', np.clip(img, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(60, 85))])
    return cv2.cvtColor(cv2.imdecode(b, 0), cv2.COLOR_GRAY2BGR)

def bench_fontclone(fonts, n=6, seed=7, log=print):
    rng = np.random.default_rng(seed); rows = []
    for i in range(n):
        truth = fonts[int(rng.integers(len(fonts)))]
        a, b = TRAIN[i % len(TRAIN)], HELD[i % len(HELD)]
        p = dict(size=float(rng.uniform(110, 170)), xr=920.0, yb=190.0, sx=float(rng.uniform(0.93, 1.08)),
                 shear=float(rng.uniform(-0.08, 0.08)), delta=float(rng.uniform(-0.8, 1.2)))
        if not (F.covers(truth, a) and F.covers(truth, b)): continue
        # canvas wide enough for both words (a clipped ground truth would test nothing)
        need = max(F.glyphs(truth, w).ink_w / F.glyphs(truth, w).ink_h for w in (a, b)) * p['size'] * p['sx'] * 1.15 + 120
        Wc = int(max(960, need)); p['xr'] = Wc - 40.0
        gt_a = F.render(truth, a, (300, Wc), p)
        cov = F.coverage_from_image(distort(gt_a, rng), 'auto')
        model, cl, cert = F.clone(cov, a, fonts, top=3, log=None)
        gt_b = F.render(truth, b, (300, Wc), p); new_b = F.draw_new(model, b, (300, Wc))
        mb = M.shape(gt_b, new_b)
        row = dict(truth=os.path.basename(truth), found=model['font_name'], same_font=os.path.basename(truth) == model['font_name'],
                   train_iou=round(cert['metrics']['iou'], 4), train_h95=cert['metrics']['hausdorff95_px'], certificate=cert['passed'],
                   heldout_iou=round(mb['iou'], 4), heldout_h95=mb['hausdorff95_px'], heldout_chamfer=round(mb['chamfer_px'], 3),
                   params_err={k: round(model['params'][k] - p[k], 3) for k in ('size', 'sx', 'shear', 'delta')})
        rows.append(row)
        if log: log(json.dumps(row, ensure_ascii=False))
    s = dict(trials=len(rows), font_identified=sum(r['same_font'] for r in rows), certificates_passed=sum(bool(r['certificate']) for r in rows),
             heldout_iou_median=float(np.median([r['heldout_iou'] for r in rows])), heldout_iou_min=float(min(r['heldout_iou'] for r in rows)),
             heldout_h95_max=float(max(r['heldout_h95'] for r in rows)))
    return dict(summary=s, trials=rows)

def soft_subject(h, w, rng):
    """Known alpha: a solid blob with hair-like fractional strands (the hard case for matting)."""
    a = np.zeros((h, w), np.float32)
    cv2.ellipse(a, (w // 2, h // 2 + 30), (w // 5, h // 3), 0, 0, 360, 1.0, -1)
    for _ in range(140):
        x0, y0 = int(rng.integers(w // 2 - w // 6, w // 2 + w // 6)), int(rng.integers(h // 5, h // 3))
        ang = rng.uniform(-2.6, -0.5); L = rng.uniform(25, 70)
        cv2.line(a, (x0, y0), (int(x0 + L * np.cos(ang)), int(y0 + L * np.sin(ang))), float(rng.uniform(0.4, 1.0)), 1, cv2.LINE_AA)
    return np.clip(cv2.GaussianBlur(a, (0, 0), 0.7), 0, 1)

def bench_cutout(bg_bgr, seed=3):
    rng = np.random.default_rng(seed); h, w = bg_bgr.shape[:2]
    a = soft_subject(h, w, rng)
    fg = np.zeros_like(bg_bgr, np.float32); fg[:] = (40, 90, 200)
    fg += cv2.GaussianBlur(rng.normal(0, 18, bg_bgr.shape).astype(np.float32), (0, 0), 3)
    img = (a[..., None] * fg + (1 - a[..., None]) * bg_bgr.astype(np.float32)).clip(0, 255).astype(np.uint8)
    ys, xs = np.nonzero(a > 0.05); box = (xs.min() - 12, ys.min() - 12, xs.max() - xs.min() + 24, ys.max() - ys.min() + 24)
    rgba, al, unc, cert = C.cutout(img, box=box, gt_alpha=a)
    return cert, img, rgba, unc

def bench_complete(bgr, seed=5):
    rng = np.random.default_rng(seed); h, w = bgr.shape[:2]; res = []
    for size in (24, 48, 96):
        y, x = int(rng.integers(h // 4, 3 * h // 4 - size)), int(rng.integers(w // 4, 3 * w // 4 - size))
        hole = np.zeros((h, w), bool); hole[y:y + size, x:x + size] = True
        out, conf, cert = P.complete(bgr, hole, gt=bgr)
        m = cert['metrics']
        res.append(dict(hole=f'{size}x{size}', method=m['method'], psnr_hole_vs_truth=round(m['psnr_hole_vs_truth'], 2),
                        dE_hole=round(m['dE_hole_vs_truth']['mean'], 2), confidence=round(m['mean_confidence_in_hole'], 3)))
    return res
