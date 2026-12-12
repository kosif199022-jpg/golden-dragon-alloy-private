import glob, os, sys, io, numpy as np, cv2
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFont
REFS = ['masks/date_sat_2026.png', 'masks/date_mon_2026.png', 'masks/date_wed_2026.png']
def tight(m):
    ys, xs = np.nonzero(m); return m[ys.min():ys.max()+1, xs.min():xs.max()+1]
def comps(m):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))
    idx = sorted([i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.02 * m.sum()], key=lambda i: st[i, cv2.CC_STAT_LEFT])
    return [tight(lab == i) for i in idx]
def nm(m, h=64, w=None):
    w = w or max(4, round(m.shape[1] * h / m.shape[0]))
    return cv2.resize(m.astype(np.uint8) * 255, (w, h), interpolation=cv2.INTER_AREA) > 127
def tiou(a, b):
    k = np.ones((3, 3), np.uint8); ad = cv2.dilate(a.astype(np.uint8), k) > 0; bd = cv2.dilate(b.astype(np.uint8), k) > 0
    return ((a & bd).sum() + (b & ad).sum()) / max(1, a.sum() + b.sum())
def score(ref, cand):
    rc, cc = comps(ref), comps(cand)
    if len(rc) != len(cc): return 0.0
    H = 64; per = []
    for a, b in zip(rc, cc):
        h_ratio = min(a.shape[0], b.shape[0]) / max(a.shape[0], b.shape[0])
        A = nm(a, H); B = nm(b, H, A.shape[1])
        asp = min(a.shape[1]/a.shape[0], b.shape[1]/b.shape[0]) / max(a.shape[1]/a.shape[0], b.shape[1]/b.shape[0])
        ink = min(A.mean(), B.mean()) / max(A.mean(), B.mean())
        per.append(0.55 * tiou(A, B) + 0.2 * asp + 0.25 * ink)
    R = nm(ref); C = nm(cand, 64, R.shape[1])
    return 0.75 * float(np.mean(per)) + 0.25 * tiou(R, C)
def render(path, text='2026', size=200):
    f = ImageFont.truetype(path, size); l, t, r, b = f.getbbox(text)
    im = Image.new('L', (r - l + 20, b - t + 20), 0); ImageDraw.Draw(im).text((10 - l, 10 - t), text, font=f, fill=255)
    return tight(np.array(im) > 127)
refs = [tight(cv2.imread(p, 0) < 128) for p in REFS]
rows = []
for p in sorted(glob.glob('cand/*.ttf')):
    tt = TTFont(p); base = os.path.basename(p).split('.')[0]
    if 'fvar' in tt:
        ax = {a.axisTag: a for a in tt['fvar'].axes}; w = ax.get('wght')
        weights = [x for x in (400, 500, 600, 700, 800, 900) if w and w.minValue <= x <= w.maxValue] or [None]
        for x in weights:
            out = f'cand/inst/{base}-{x}.ttf'
            if not os.path.exists(out):
                loc = {a: (x if a == 'wght' else ax[a].defaultValue) for a in ax}
                instancer.instantiateVariableFont(TTFont(p), loc).save(out)
            rows.append((base, x, out))
    else:
        rows.append((base, None, p))
res = []
for base, x, path in rows:
    try: c = render(path)
    except Exception as e: continue
    s = [score(r, c) for r in refs]; res.append((float(np.mean(s)), base, x, path, [round(v, 3) for v in s]))
res.sort(reverse=True)
for r in res[:12]: print(f'{r[0]:.3f}  {r[1]} {r[2]}  per-ref {r[4]}')
import json; json.dump([dict(score=r[0], font=r[1], weight=r[2], path=r[3]) for r in res[:12]], open('w/date_rank.json', 'w'), indent=1)
