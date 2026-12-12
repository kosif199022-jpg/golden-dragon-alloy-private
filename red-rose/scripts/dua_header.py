#!/usr/bin/env python3
"""dua_header: the dua-reel header from a date alone, in the account-matched Kosif Dua fonts.

Gives a transparent 1080x1920 PNG with: the weekday calligraphy (Kosif Dua Days), the date with a
large coloured day and small month/year (Kosif Dua Date, automatic layout), and on the left the
Hijri day number over the Hijri month (calligraphy when the font has it, Amiri Bold otherwise) with
an optional Latin line (RAJAB). Layout, sizes and colours were measured on @dxhmen reels
(1080x1920): day right edge x=985, top y=340, calligraphy at its traced size, date digits 73 px.

usage:
  dua_header.py --date 2026-12-12 --out header.png [--sep .|/] [--hijri-offset -1|0|1]
                [--top 340] [--no-hijri] [--no-latin] [--fonts DIR] [--preview BG.png]
The PNG goes over the footage as a still layer (the account keeps the header fixed all reel).
Needs Pillow built with libraqm (Arabic shaping) and, for the Hijri date, hijri-converter.
"""
import argparse, os, sys, datetime, warnings
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIRS = [os.path.join(HERE, '..', 'assets', 'fonts', 'kosif-dua'), '/root/.red-rose/fonts/kosif',
             os.path.expanduser('~/.red-rose/fonts/kosif')]
W, H = 1080, 1920
DAYS = ['الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس', 'يوم الجمعة', 'السبت', 'الأحد']   # Python weekday()
MONTHS = ['محرم', 'صفر', 'ربيع الأول', 'ربيع الآخر', 'جمادى الأولى', 'جمادى الآخرة',
          'رجب', 'شعبان', 'رمضان', 'شوال', 'ذو القعدة', 'ذو الحجة']
LATIN = ['MUHARRAM', 'SAFAR', "RABI' AL-AWWAL", "RABI' AL-AKHIR", 'JUMADA AL-ULA', 'JUMADA AL-AKHIRA',
         'RAJAB', "SHA'BAN", 'RAMADAN', 'SHAWWAL', "DHU AL-QA'DAH", 'DHU AL-HIJJAH']
CALLIGRAPHY = {'رجب', 'جمادى الآخرة', 'جمادى الثاني', 'جمعة مباركة'}   # traced in Kosif Dua Days
MONTH_COLOR = {'رجب': '#63EFAA'}          # measured; other months use the measured yellow
YELLOW = '#F7E900'
DAY_DIGITS = '#FBEB00'
WHITE = '#FFFFFF'
DAYS_SIZE = 167                           # 1000 units / 6 units-per-source-px = traced size
DATE_DIGIT_PX = 73                        # measured height of the big day digits


def find_font(name, extra=None):
    for d in ([extra] if extra else []) + FONT_DIRS:
        p = os.path.join(d, name)
        if d and os.path.isfile(p):
            return p
    raise SystemExit(f'font not found: {name} (looked in {FONT_DIRS})')


def find_amiri(extra=None):
    for d in ([extra] if extra else []) + FONT_DIRS + ['/root/.red-rose/fonts/google']:
        if d and os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.startswith(('Amiri-Bold', 'Amiri-700')) and f.endswith('.ttf'):
                    return os.path.join(d, f)
    raise SystemExit('Amiri Bold not found')


def hijri(date, offset):
    try:
        warnings.simplefilter('ignore')
        from hijri_converter import Gregorian
    except ImportError:
        raise SystemExit('pip install hijri-converter (or pass --no-hijri)')
    h = Gregorian(date.year, date.month, date.day).to_hijri()
    if offset:
        from hijri_converter import Hijri
        g = (date + datetime.timedelta(days=offset)); h = Gregorian(g.year, g.month, g.day).to_hijri()
    return h.day, h.month, h.year


def text_layer(draw_fn):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(lay)); return lay


def shadowed(layer, dy=5, blur=7, alpha=0.6):
    a = layer.getchannel('A').filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha))
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh.putalpha(a)
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0)); out.alpha_composite(sh, (0, dy)); out.alpha_composite(layer)
    return out


def drop_wasl_hamza(layer):
    """The traced Monday calligraphy carries «الأثنين» (hamza + fatha over the second alef), a spelling error:
    the word takes hamzat al-wasl, «الاثنين». Erase those two small marks (owner rule: fix spelling, keep the
    lettering). Found by position inside the word box: small blobs at 68-84 % of the width, top 8-38 %."""
    import numpy as np, cv2
    rgba = np.array(layer); a = (rgba[..., 3] > 40).astype(np.uint8)
    ys, xs = np.nonzero(a); x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    n, lab, st, cen = cv2.connectedComponentsWithStats(a, 8); gone = 0
    for i in range(1, n):
        rx = (cen[i][0] - x0) / (x1 - x0); ry = (cen[i][1] - y0) / (y1 - y0)
        if st[i][4] < 400 and 0.68 <= rx <= 0.84 and 0.08 <= ry <= 0.38:
            m = cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            rgba[m, 3] = 0; gone += 1
    if gone != 2:
        raise SystemExit(f'hamza fix: expected 2 marks, found {gone}; check the Monday glyph')
    return Image.fromarray(rgba)


def build(a):
    if not features.check('raqm'):
        raise SystemExit('Pillow lacks libraqm: Arabic would not join; install Pillow with raqm')
    date = datetime.date.fromisoformat(a.date)
    days_font = ImageFont.truetype(find_font('KosifDuaDays-Regular.ttf', a.fonts), DAYS_SIZE)
    date_path = find_font('KosifDuaDate-BoldItalic.ttf', a.fonts)
    probe = ImageFont.truetype(date_path, 100); l, t, r, b = probe.getbbox('1')
    date_font = ImageFont.truetype(date_path, round(100 * DATE_DIGIT_PX / (b - t)))
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    right = a.right
    # weekday calligraphy
    word = DAYS[date.weekday()]
    l, t, r, b = days_font.getbbox(word, direction='rtl', language='ar')
    day_lay = text_layer(lambda d: d.text((right - r, a.top - t), word, font=days_font, fill=WHITE,
                                          direction='rtl', language='ar'))
    if word == 'الاثنين' and not a.keep_hamza:
        day_lay = drop_wasl_hamza(day_lay)
    out.alpha_composite(shadowed(day_lay))
    day_bottom = a.top + (b - t)
    # date: big coloured day + small rest (the font's calt does the sizing)
    ds = f'{date.day}{a.sep}{date.month:02d}{a.sep2}{date.year}'
    l2, t2, r2, b2 = date_font.getbbox(ds, features=['calt'])
    x0 = right - r2; y0 = day_bottom + a.gap - t2
    def draw_date(d):
        d.text((x0, y0), ds, font=date_font, fill=WHITE, features=['calt'])
        d.text((x0, y0), str(date.day), font=date_font, fill=DAY_DIGITS, features=['calt'])
    out.alpha_composite(shadowed(text_layer(draw_date), dy=4, blur=5))
    report = {'weekday': word, 'date': ds}
    if not a.no_hijri:
        hd, hm, hy = hijri(date, a.hijri_offset)
        mname = MONTHS[hm - 1]
        col = MONTH_COLOR.get(mname, YELLOW)
        cx = a.left_center
        if mname in CALLIGRAPHY:
            mf = days_font; size_note = 'calligraphy'
        else:
            mf = ImageFont.truetype(find_amiri(a.fonts), 120); size_note = 'Amiri Bold (no traced calligraphy yet)'
        ml, mt, mr, mb = mf.getbbox(mname, direction='rtl', language='ar')
        mtop = a.top + 60
        num_font = ImageFont.truetype(date_path, 78)
        nl, nt, nr, nb = num_font.getbbox(str(hd))
        def draw_left(d):
            d.text((cx - (nr + nl) / 2, a.top - 40 - nt), str(hd), font=num_font, fill=col)
            d.text((cx - (mr + ml) / 2, mtop - mt), mname, font=mf, fill=col, direction='rtl', language='ar')
            if not a.no_latin:
                lf_path = None
                for dd in FONT_DIRS + ['/root/.red-rose/fonts/google']:
                    if os.path.isdir(dd):
                        for f in sorted(os.listdir(dd)):
                            if f.startswith(('Cinzel-700', 'Cinzel-Bold')): lf_path = os.path.join(dd, f)
                if lf_path:
                    lf = ImageFont.truetype(lf_path, 34); lt = LATIN[hm - 1]
                    ll, lt_, lr, lb = lf.getbbox(lt)
                    d.text((cx - (lr + ll) / 2, mtop + (mb - mt) + 14 - lt_), lt, font=lf, fill=col)
        out.alpha_composite(shadowed(text_layer(draw_left)))
        report.update(hijri=f'{hd} {mname} {hy}', month_style=size_note)
    out.save(a.out)
    if a.preview:
        bg = Image.open(a.preview).convert('RGBA').resize((W, H)); bg.alpha_composite(out)
        bg.convert('RGB').save(os.path.splitext(a.out)[0] + '_preview.jpg', quality=90)
    print(report)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--date', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--sep', default='.'); ap.add_argument('--sep2', default=None)
    ap.add_argument('--keep-hamza', action='store_true', help='keep the traced «الأثنين» as drawn'); ap.add_argument('--top', type=int, default=340); ap.add_argument('--right', type=int, default=985)
    ap.add_argument('--gap', type=int, default=18); ap.add_argument('--left-center', type=int, default=250)
    ap.add_argument('--hijri-offset', type=int, default=0); ap.add_argument('--no-hijri', action='store_true')
    ap.add_argument('--no-latin', action='store_true'); ap.add_argument('--fonts'); ap.add_argument('--preview')
    a = ap.parse_args(); a.sep2 = a.sep2 or a.sep
    build(a)
