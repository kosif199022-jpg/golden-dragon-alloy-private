#!/usr/bin/env python3
"""Build «Kosif Dua Date» from Spectral Bold Italic (OFL): the account's date layout in one font.

Type «12.12.2026» or «7.12/2026»: the digits before the first separator stay full size (the day),
and every digit/separator from the first «.» or «/» on is drawn smaller (measured ratio 0.72),
through a 'calt' contextual lookup, so no per-character resizing is needed in CapCut/Photoshop.
Existing Spectral GSUB/GPOS features are kept; new lookups are appended and wired into 'calt'.
usage: build_date_font.py BASE.ttf OUT.ttf [ratio]
"""
import sys, os, tempfile
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib.tables import otTables as ot

base, out = sys.argv[1], sys.argv[2]
R = float(sys.argv[3]) if len(sys.argv) > 3 else 0.72
f = TTFont(base)
cmap = f.getBestCmap(); gs = f.getGlyphSet(); glyf = f['glyf']; hmtx = f['hmtx']
src = [cmap[ord(c)] for c in '0123456789./']
order = f.getGlyphOrder(); small = []
for g in src:
    rec = DecomposingRecordingPen(gs); gs[g].draw(rec)
    pen = TTGlyphPen(None); rec.replay(TransformPen(pen, (R, 0, 0, R, 0, 0)))
    n = g + '.sm'; glyf[n] = pen.glyph(); glyf[n].recalcBounds(glyf)
    aw, lsb = hmtx[g]; hmtx[n] = (round(aw * R), getattr(glyf[n], 'xMin', 0))
    if n not in order: order.append(n)
    small.append(n)
f.setGlyphOrder(order); f['maxp'].numGlyphs = len(order)
if 'GDEF' in f and f['GDEF'].table.GlyphClassDef:
    for n in small: f['GDEF'].table.GlyphClassDef.classDefs[n] = 1
digits = ' '.join(src[:10]); seps = ' '.join(src[10:]); allsrc = ' '.join(src); sm = ' '.join(small)
fea = f"""
@SRC = [{allsrc}];
@SM  = [{sm}];
@SEP = [{seps}];
lookup toSmall {{ sub @SRC by @SM; }} toSmall;
lookup dateLayout {{
    sub @SEP' lookup toSmall;
    sub @SM @SRC' lookup toSmall;
}} dateLayout;
feature calt {{ script DFLT; language dflt; lookup dateLayout; script latn; language dflt; lookup dateLayout; }} calt;
"""
# build the new lookups into a scratch copy, then append them to the base's own GSUB
tmp = TTFont(base); tmp.setGlyphOrder(order)
for k in ('glyf', 'hmtx', 'maxp'):
    tmp[k] = f[k]
if 'GSUB' in tmp: del tmp['GSUB']
addOpenTypeFeaturesFromString(tmp, fea, tables=['GSUB'])
new = tmp['GSUB'].table
if 'GSUB' not in f:
    f['GSUB'] = tmp['GSUB']
else:
    g = f['GSUB'].table; N = len(g.LookupList.Lookup)
    def bump(st):
        st = getattr(st, 'ExtSubTable', None) or st
        for attr in ('SubstLookupRecord',):
            for r in getattr(st, attr, None) or []: r.LookupListIndex += N
        for rs_name in ('ChainSubRuleSet', 'ChainSubClassSet', 'SubRuleSet', 'SubClassSet'):
            for rs in getattr(st, rs_name, None) or []:
                if rs is None: continue
                for rule in (getattr(rs, 'ChainSubRule', None) or getattr(rs, 'ChainSubClassRule', None)
                             or getattr(rs, 'SubRule', None) or getattr(rs, 'SubClassRule', None) or []):
                    for r in rule.SubstLookupRecord: r.LookupListIndex += N
    for L in new.LookupList.Lookup:
        for st in L.SubTable: bump(st)
        g.LookupList.Lookup.append(L)
    g.LookupList.LookupCount = len(g.LookupList.Lookup)
    calt_lookups = [i + N for fr in new.FeatureList.FeatureRecord if fr.FeatureTag == 'calt' for i in fr.Feature.LookupListIndex]
    calt_lookups = sorted(set(calt_lookups))
    feat = ot.Feature(); feat.FeatureParams = None; feat.LookupListIndex = calt_lookups; feat.LookupCount = len(calt_lookups)
    fr = ot.FeatureRecord(); fr.FeatureTag = 'calt'; fr.Feature = feat
    g.FeatureList.FeatureRecord.append(fr); g.FeatureList.FeatureCount = len(g.FeatureList.FeatureRecord)
    fi = len(g.FeatureList.FeatureRecord) - 1
    for sr in g.ScriptList.ScriptRecord:
        for ls in [sr.Script.DefaultLangSys] + [l.LangSys for l in sr.Script.LangSysRecord]:
            if ls is None: continue
            ls.FeatureIndex.append(fi); ls.FeatureCount = len(ls.FeatureIndex)
    # FeatureRecords must be sorted by tag; re-sort and remap indices
    recs = g.FeatureList.FeatureRecord; perm = sorted(range(len(recs)), key=lambda i: recs[i].FeatureTag)
    inv = {old: new_ for new_, old in enumerate(perm)}
    g.FeatureList.FeatureRecord = [recs[i] for i in perm]
    for sr in g.ScriptList.ScriptRecord:
        for ls in [sr.Script.DefaultLangSys] + [l.LangSys for l in sr.Script.LangSysRecord]:
            if ls is None: continue
            ls.FeatureIndex = sorted(inv[i] for i in ls.FeatureIndex)
            if getattr(ls, 'ReqFeatureIndex', 0xFFFF) != 0xFFFF: ls.ReqFeatureIndex = inv[ls.ReqFeatureIndex]
fam = 'Kosif Dua Date'; ps = 'KosifDuaDate-BoldItalic'; nm = f['name']
for rec in list(nm.names):
    if rec.nameID in (1, 2, 3, 4, 6, 16, 17, 21, 22): nm.removeNames(nameID=rec.nameID)
for pid, eid, lid in ((3, 1, 0x409), (1, 0, 0)):
    nm.setName(fam, 1, pid, eid, lid); nm.setName('Bold Italic', 2, pid, eid, lid)
    nm.setName(f'{ps};kosif;2026', 3, pid, eid, lid); nm.setName(f'{fam} Bold Italic', 4, pid, eid, lid); nm.setName(ps, 6, pid, eid, lid)
    nm.setName('Modified from Spectral Bold Italic (SIL Open Font License 1.1): automatic big-day / small month-year date layout for dua reels.', 10, pid, eid, lid)
f.save(out); print('saved', out, 'small glyphs', len(small), 'ratio', R)
