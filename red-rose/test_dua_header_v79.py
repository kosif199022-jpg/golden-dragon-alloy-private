"""dua_header + Kosif Dua fonts: ligatures fire, ordinary text is untouched, header renders with the right dates."""
import os, sys, subprocess, json, tempfile, warnings
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(HERE, 'assets', 'fonts', 'kosif-dua')

def _shape(path, text):
    import uharfbuzz as hb
    from fontTools.ttLib import TTFont
    font = hb.Font(hb.Face(open(path, 'rb').read())); names = TTFont(path).getGlyphOrder()
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(font, b, {})
    return [names[i.codepoint] for i in b.glyph_infos]

def test_days_ligatures():
    p = os.path.join(F, 'KosifDuaDays-Regular.ttf')
    for w, g in [('السبت', 'day.sat'), ('الاثنين', 'day.mon'), ('يوم الجمعة', 'day.fri'), ('رجب', 'month.rajab'), ('جمادى الآخرة', 'month.jumada2a')]:
        assert _shape(p, w) == [g], (w, _shape(p, w))
    assert len(_shape(p, 'اللهم اغفر لنا')) > 3          # ordinary text is not swallowed

def test_date_layout():
    p = os.path.join(F, 'KosifDuaDate-BoldItalic.ttf')
    assert _shape(p, '12.12.2026') == ['one', 'two', 'period.sm', 'one.sm', 'two.sm', 'period.sm', 'two.sm', 'zero.sm', 'two.sm', 'six.sm']
    assert _shape(p, '2026') == ['two', 'zero', 'two', 'six']

def test_header_render():
    out = os.path.join(tempfile.mkdtemp(), 'h.png')
    r = subprocess.run([sys.executable, '-W', 'ignore', os.path.join(HERE, 'scripts', 'dua_header.py'), '--date', '2026-12-12', '--out', out, '--fonts', F],
                       capture_output=True, text=True, check=True)
    assert "'السبت'" in r.stdout and '3 رجب 1448' in r.stdout and "'12.12.2026'" in r.stdout, r.stdout
    from PIL import Image
    im = Image.open(out); assert im.size == (1080, 1920) and im.mode == 'RGBA'
    a = im.getchannel('A'); assert a.getbbox() is not None and a.getbbox()[3] < 900   # header stays in the top band

if __name__ == '__main__':
    for fn in (test_days_ligatures, test_date_layout, test_header_render): fn(); print('ok', fn.__name__)
