#!/usr/bin/env python3
"""font_lock: which font + stroke best reproduces a source dua line? (stroke-aware)

Fixes the weakness measured in white-rose text.font_match (stroke metric saturates
on bold Arabic): every candidate is rendered at several stroke widths, and scored by
tolerant IoU + aspect + vertical/horizontal ink profiles against the source fill mask.
Usage: font_lock.py match REF_MASK.png "النص" [--fonts DIR] [--top 8] [--board out.png]
       font_lock.py mask FRAME.png y0 y1 x0 x1 OUT.png   (white fill text -> black-on-white)
       font_lock.py qa FONT.ttf "النص المشكول" | text.txt     (coverage + shaping + marks gate)
"""
import sys, os, glob, json, argparse
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FAMS = ('Amiri','NotoNaskhArabic','NotoKufiArabic','NotoSansArabic','Cairo','Tajawal','Almarai','Changa',
        'ElMessiri','Harmattan','IBMPlexSansArabic','Lateef','Lalezar','Mada','Markazi','ReemKufi',
        'ScheherazadeNew','Vazirmatn','Rakkas','ArefRuqaa','Alexandria','Readex','Katibeh','Mirza',
        'Kufam','Marhey','BalooBhaijaan2','Gulzar','Beiruti','Lemonada','Alkalami','Jomhuria')
NH = 96

def tight(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max()+1, xs.min():xs.max()+1] if len(ys) else None

def norm(m, w=None):
    h0, w0 = m.shape
    w = w or max(8, round(w0 * NH / h0))
    return (cv2.resize(m.astype(np.uint8)*255, (w, NH), interpolation=cv2.INTER_AREA) > 127)

def prof(m, ax, n=48):
    p = m.sum(axis=ax).astype(float)
    p = np.interp(np.linspace(0, len(p)-1, n), np.arange(len(p)), p)
    return (p - p.mean()) / (p.std() + 1e-9)

def contrast(m):
    """thick/thin stroke modulation: CV of local stroke width on the ink skeleton."""
    u = norm(m).astype(np.uint8)
    dt = cv2.distanceTransform(u, cv2.DIST_L2, 3)
    sk = np.zeros_like(u); e = u.copy(); k = cv2.getStructuringElement(cv2.MORPH_CROSS, (3,3))
    while e.any():
        o = cv2.morphologyEx(e, cv2.MORPH_OPEN, k); sk |= (e - o); e = cv2.erode(e, k)
    w = dt[sk > 0]
    return float(w.std() / (w.mean() + 1e-9)) if len(w) > 10 else 0.0

def words(m, gap_frac=0.10):
    """split a line mask into word masks by empty column runs wider than gap_frac*height."""
    col = m.any(axis=0); h = m.shape[0]; segs = []; x = 0; n = len(col)
    while x < n:
        if not col[x]: x += 1; continue
        x0 = x
        while x < n:
            if col[x]: x += 1; continue
            g = x
            while g < n and not col[g]: g += 1
            if g - x > gap_frac*h or g == n: break
            x = g
        segs.append((x0, x)); 
    return [tight(m[:, a:b]) for a, b in segs if b - a > 2]

def score(ref, cand):
    asp_r, asp_c = ref.shape[1]/ref.shape[0], cand.shape[1]/cand.shape[0]
    aspect = min(asp_r, asp_c) / max(asp_r, asp_c)
    r = norm(ref); c = norm(cand, r.shape[1])
    k = np.ones((3,3), np.uint8)
    rd = cv2.dilate(r.astype(np.uint8), k) > 0; cd = cv2.dilate(c.astype(np.uint8), k) > 0
    inter = (r & cd).sum() + (c & rd).sum(); union = r.sum() + c.sum()
    iou = inter / max(1, union)
    ink = min(r.mean(), c.mean()) / max(r.mean(), c.mean(), 1e-9)   # weight / stroke fatness
    pv = max(0.0, float(np.corrcoef(prof(r,0), prof(c,0))[0,1]))
    ph = max(0.0, float(np.corrcoef(prof(r,1), prof(c,1))[0,1]))
    cr, cc = contrast(ref), contrast(cand)
    con = 1 - min(1.0, abs(cr - cc) / max(cr, 0.05))
    wr, wc = words(ref), words(cand); wiou = 0.0
    if len(wr) == len(wc) and wr:
        vals = []
        for a, b in zip(wr, wc):
            ra = norm(a, 64); cb = norm(b, 64)
            rd = cv2.dilate(ra.astype(np.uint8), k) > 0; cd2 = cv2.dilate(cb.astype(np.uint8), k) > 0
            vals.append(((ra & cd2).sum() + (cb & rd).sum()) / max(1, ra.sum() + cb.sum()))
        wiou = float(np.mean(vals))
    else:
        wiou = iou          # word split disagrees (noise/merged words): fall back to whole-line overlap
    s = 0.15*iou + 0.10*aspect + 0.15*ink + 0.05*pv + 0.05*ph + 0.25*con + 0.25*wiou
    return s, dict(iou=iou, aspect=aspect, ink=ink, pv=pv, ph=ph, contrast=con, word_iou=wiou,
                   words=f"{len(wr)}/{len(wc)}")

def render(text, path, size, sw):
    f = ImageFont.truetype(path, size)
    l, t, r, b = f.getbbox(text, direction='rtl', language='ar', stroke_width=sw)
    im = Image.new('L', (r-l+20, b-t+20), 0)
    ImageDraw.Draw(im).text((10-l, 10-t), text, font=f, fill=255, direction='rtl', language='ar',
                            stroke_width=sw, stroke_fill=255)
    return tight(np.array(im) > 127)

def cmd_mask(a):
    im = cv2.imread(a.frame)[a.y0:a.y1, a.x0:a.x1]
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    m = ((hsv[...,2] > a.vmin) & (hsv[...,1] < a.smax)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    keep = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 6])
    cv2.imwrite(a.out, np.where(keep, 0, 255).astype(np.uint8)); print(a.out)

def cmd_match(a):
    ref = tight(cv2.imread(a.ref, 0) < 128)
    paths = sorted(p for p in glob.glob(os.path.join(a.fonts, '*.ttf'))
                   if os.path.basename(p).split('-')[0] in FAMS)
    rows = []
    for p in paths:
        for sw in a.strokes:
            try: c = render(a.text, p, 120, sw)
            except Exception: continue
            if c is None: continue
            s, parts = score(ref, c)
            rows.append(dict(font=os.path.basename(p).split('-')[0], weight=os.path.basename(p).split('-')[1],
                             stroke_at_120=sw, score=round(s,4), path=p, **{k: (round(v,3) if isinstance(v, float) else v) for k,v in parts.items()}))
    rows.sort(key=lambda d: -d['score'])
    best = {}
    for d in rows:                       # best stroke per font face
        best.setdefault((d['font'], d['weight']), d)
    top = list(best.values())[:a.top]
    for d in top:
        print(f"{d['score']:.3f}  {d['font']} {d['weight']}  stroke@120={d['stroke_at_120']}  iou={d['iou']} ink={d['ink']} contrast={d['contrast']} word_iou={d['word_iou']} words={d['words']}")
    if a.json: json.dump(dict(ref=a.ref, text=a.text, ranking=top), open(a.json,'w'), ensure_ascii=False, indent=1)
    if a.board:
        tiles = [('SOURCE', (ref*255).astype(np.uint8))] + [
            (f"{i+1}. {d['font']} {d['weight']} sw{d['stroke_at_120']} {d['score']:.3f}",
             (render(a.text, d['path'], 120, d['stroke_at_120'])*255).astype(np.uint8)) for i, d in enumerate(top)]
        W = 1300; out = Image.new('L', (W, sum(110+28 for _ in tiles)), 255); dr = ImageDraw.Draw(out); y = 0
        for lab, t in tiles:
            im = Image.fromarray(255 - t); im = im.resize((max(1, round(im.width*100/im.height)), 100))
            if im.width > W-20: im = im.resize((W-20, round(100*(W-20)/im.width)))
            dr.text((8, y+4), lab, fill=0); out.paste(im, (W-10-im.width, y+26)); y += 138
        out.save(a.board); print('board', a.board)

def cmd_qa(a):
    """pre-render gate (idea from white-rose film.font_qa): codepoint coverage, Arabic shaping
    features, mark features when the text carries tashkeel, no presentation forms in source text."""
    from fontTools.ttLib import TTFont
    text = open(a.text, encoding='utf-8').read() if os.path.isfile(a.text) else a.text
    f = TTFont(a.font, lazy=True); cmap = f.getBestCmap() or {}
    def feats(tag):
        t = f[tag].table if tag in f else None
        return {r.FeatureTag for r in t.FeatureList.FeatureRecord} if t and t.FeatureList else set()
    gsub, gpos = feats('GSUB'), feats('GPOS')
    need = sorted({ord(c) for c in text if not c.isspace()})
    missing = [f"U+{c:04X} {chr(c)}" for c in need if c not in cmap]
    marks = any(0x064B <= c <= 0x065F or c == 0x0670 for c in need)
    pres = [f"U+{c:04X}" for c in need if 0xFB50 <= c <= 0xFDFF or 0xFE70 <= c <= 0xFEFF]
    fail = []
    if missing: fail.append(f"missing glyphs: {' '.join(missing)}")
    if not {'init','medi','fina'} <= gsub: fail.append(f"no Arabic joining features (GSUB has {sorted(gsub)})")
    if marks and not {'mark','mkmk'} <= gpos: fail.append("text has tashkeel but font lacks GPOS mark/mkmk")
    if pres: fail.append(f"source text uses presentation forms {pres}; type plain letters")
    print(json.dumps(dict(font=os.path.basename(a.font), chars=len(need), tashkeel=marks,
                          verdict='PASS' if not fail else 'FAIL', problems=fail), ensure_ascii=False))
    sys.exit(0 if not fail else 1)

ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest='cmd', required=True)
m = sp.add_parser('mask'); [m.add_argument(x) for x in ('frame',)]
for x in ('y0','y1','x0','x1'): m.add_argument(x, type=int)
m.add_argument('out'); m.add_argument('--vmin', type=int, default=205); m.add_argument('--smax', type=int, default=45)
t = sp.add_parser('match'); t.add_argument('ref'); t.add_argument('text')
t.add_argument('--fonts', default='/root/.red-rose/fonts/google'); t.add_argument('--top', type=int, default=8)
t.add_argument('--strokes', type=int, nargs='+', default=[0, 2, 4, 6, 8]); t.add_argument('--board'); t.add_argument('--json')
q = sp.add_parser('qa'); q.add_argument('font'); q.add_argument('text')
a = ap.parse_args(); {'mask': cmd_mask, 'match': cmd_match, 'qa': cmd_qa}[a.cmd](a)
