#!/usr/bin/env python3
"""Build «Kosif Dua Days»: traced calligraphy logotypes as ligatures on an OFL Naskh base.

Each mask (black ink on white PNG) becomes one glyph. A ligature lookup in 'ccmp' (applied
before Arabic joining in HarfBuzz/CoreText/DirectWrite) maps the plain typed word to it, so
typing «السبت» gives the calligraphy; any other text falls back to the base font's own glyphs.

usage: build_days_font.py spec.json out.ttf
spec: {"base": "...ttf", "family": "Kosif Dua Days", "px_to_units": 5.2, "baseline_frac": 0.22,
       "glyphs": [{"name": "day.sat", "mask": "masks/sat.png", "words": ["السبت"]}, ...]}
"""
import sys, json, math
import numpy as np, cv2
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.otlLib import builder as otl
from fontTools.ttLib.tables import otTables as ot

UP = 4            # trace at 4x for smooth outlines
EPS = 1.6         # polygon simplification (in 4x px)
CORNER_DEG = 62   # turning angle above which a point stays a sharp on-curve corner


def trace(mask_path):
    m = cv2.imread(mask_path, 0) < 128
    h, w = m.shape
    big = cv2.resize(m.astype(np.float32), (w * UP, h * UP), interpolation=cv2.INTER_CUBIC)
    big = cv2.GaussianBlur(big, (0, 0), UP * 0.45)
    b = (big > 0.5).astype(np.uint8)
    cs, hier = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for i, c in enumerate(cs):
        if cv2.contourArea(c) < (UP * UP * 4):
            continue
        p = cv2.approxPolyDP(c, EPS, True)[:, 0, :].astype(float) / UP
        if len(p) < 3:
            continue
        out.append((p, hier[0][i][3] != -1))
    return out, h, w


def corners(p):
    n = len(p); flags = []
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]
        v1, v2 = b - a, c - b
        n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if n1 < 1e-6 or n2 < 1e-6:
            flags.append(False); continue
        ang = math.degrees(math.acos(max(-1, min(1, float(v1 @ v2) / (n1 * n2)))))
        flags.append(ang > CORNER_DEG)
    return flags


def area(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def draw_glyph(contours, h, scale, ybase, xpad):
    pen = TTGlyphPen(None)
    for p, is_hole in contours:
        q = np.column_stack([p[:, 0] * scale + xpad, (h - p[:, 1]) * scale - ybase])
        a = area(q)
        # TrueType: outer contours clockwise (negative area in y-up), holes counter-clockwise
        if (not is_hole and a > 0) or (is_hole and a < 0):
            q = q[::-1]
        q = np.round(q).astype(int)
        fl = corners(q.astype(float))
        n = len(q)
        if not any(fl):
            pen.qCurveTo(*[tuple(map(int, t)) for t in q], None)
            pen.closePath(); continue
        k = fl.index(True)
        q = np.roll(q, -k, axis=0); fl = fl[k:] + fl[:k]
        pen.moveTo(tuple(map(int, q[0])))
        offs = []
        for j in range(1, n + 1):
            pt = tuple(map(int, q[j % n])); on = fl[j % n]
            if on:
                if offs:
                    pen.qCurveTo(*offs, pt)
                elif j < n:
                    pen.lineTo(pt)
                offs = []
            else:
                offs.append(pt)
        if offs:
            pen.qCurveTo(*offs, tuple(map(int, q[0])))
        pen.closePath()
    return pen.glyph()


def main(spec_path, out_path):
    spec = json.load(open(spec_path, encoding='utf-8'))
    f = TTFont(spec['base'])
    upm = f['head'].unitsPerEm
    cmap = f.getBestCmap()
    gorder = f.getGlyphOrder()
    glyf, hmtx = f['glyf'], f['hmtx']
    s = spec['px_to_units']
    ligs = {}
    for g in spec['glyphs']:
        cont, h, w = trace(g['mask'])
        ybase = h * s * spec.get('baseline_frac', 0.22)
        pad = round(0.06 * upm)
        glyph = draw_glyph(cont, h, s, ybase, pad)
        name = g['name']
        if name not in glyf.glyphs:
            gorder.append(name)
        glyf[name] = glyph
        glyph.recalcBounds(glyf)
        hmtx[name] = (int(round(w * s + 2 * pad)), glyph.xMin if hasattr(glyph, 'xMin') else 0)
        for word in g['words']:
            seq = []
            for ch in word:
                gn = cmap.get(ord(ch))
                if gn is None:
                    raise SystemExit(f'base font lacks U+{ord(ch):04X} for {word}')
                seq.append(gn)
            ligs[tuple(seq)] = name
    f.setGlyphOrder(gorder)
    f['maxp'].numGlyphs = len(gorder)
    # ---- GSUB: one ligature lookup (IgnoreMarks) prepended to every 'ccmp' feature of arab/DFLT
    gsub = f['GSUB'].table
    st = otl.buildLigatureSubstSubtable(ligs)
    lk = otl.buildLookup([st], flags=otl.LOOKUP_FLAG_IGNORE_MARKS)
    # must run BEFORE the base's own ccmp lookups (Noto decomposes dotted letters into
    # dotless + dot marks there), and lookups run in LookupList order: insert at index 0
    # and bump every lookup reference (features + contextual SubstLookupRecords).
    def bump_records(st):
        if st is None:
            return
        if getattr(st, 'ExtSubTable', None) is not None:
            bump_records(st.ExtSubTable); return
        for attr in ('SubstLookupRecord',):
            for r in getattr(st, attr, None) or []:
                r.LookupListIndex += 1
        for setattr_ in ('SubRuleSet', 'SubClassSet', 'ChainSubRuleSet', 'ChainSubClassSet'):
            for rs in getattr(st, setattr_, None) or []:
                if rs is None:
                    continue
                for rule in (getattr(rs, 'SubRule', None) or getattr(rs, 'SubClassRule', None)
                             or getattr(rs, 'ChainSubRule', None) or getattr(rs, 'ChainSubClassRule', None) or []):
                    for r in rule.SubstLookupRecord:
                        r.LookupListIndex += 1
    for L in gsub.LookupList.Lookup:
        for st_ in L.SubTable:
            bump_records(st_)
    for fr in gsub.FeatureList.FeatureRecord:
        fr.Feature.LookupListIndex = [i + 1 for i in fr.Feature.LookupListIndex]
    gsub.LookupList.Lookup.insert(0, lk)
    li = 0
    gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
    added = 0
    for fr in gsub.FeatureList.FeatureRecord:
        if fr.FeatureTag == 'ccmp':
            fr.Feature.LookupListIndex.insert(0, li)
            fr.Feature.LookupCount = len(fr.Feature.LookupListIndex)
            added += 1
    if not added:
        raise SystemExit('base has no ccmp feature')
    # ---- vertical metrics wide enough for tall calligraphy
    ymax = max(glyf[g['name']].yMax for g in spec['glyphs'])
    ymin = min(glyf[g['name']].yMin for g in spec['glyphs'])
    os2 = f['OS/2']
    os2.usWinAscent = max(os2.usWinAscent, ymax); os2.usWinDescent = max(os2.usWinDescent, -ymin)
    f['hhea'].ascent = max(f['hhea'].ascent, ymax); f['hhea'].descent = min(f['hhea'].descent, ymin)
    # ---- rename (OFL: modified fonts must not use the original name)
    fam = spec['family']; ps = fam.replace(' ', '') + '-Regular'
    nm = f['name']
    for rec in list(nm.names):
        if rec.nameID in (1, 3, 4, 6, 16, 17, 21, 22):
            nm.removeNames(nameID=rec.nameID)
    for pid, eid, lid in ((3, 1, 0x409), (1, 0, 0)):
        nm.setName(fam, 1, pid, eid, lid); nm.setName('Regular', 2, pid, eid, lid)
        nm.setName(f'{ps};kosif;2026', 3, pid, eid, lid); nm.setName(fam, 4, pid, eid, lid)
        nm.setName(ps, 6, pid, eid, lid)
        nm.setName('Modified from Amiri (SIL Open Font License 1.1): added traced calligraphy ligatures for dua reels.', 10, pid, eid, lid)
    f['post'].formatType = 2.0          # keep readable glyph names (Amiri ships post format 3)
    f['post'].extraNames = []; f['post'].mapping = {}
    f.save(out_path)
    print(f'saved {out_path}: {len(spec["glyphs"])} logotype glyphs, {len(ligs)} typed spellings, ccmp features patched: {added}, yMax {ymax} yMin {ymin}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
