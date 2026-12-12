"""Playbook 0.9: phone-readability size floor gate."""
import subprocess, sys, os, tempfile
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'scripts', 'dua_size_rule.py')
sys.path.insert(0, os.path.join(HERE, 'scripts'))
import dua_size_rule as R


def _img(h_px):
    im = Image.new('RGBA', (1080, 1920), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle([100, 900, 980, 900 + h_px], fill=(255, 255, 255, 255))
    p = os.path.join(tempfile.mkdtemp(), 'o.png'); im.save(p); return p


def test_floor_numbers():
    assert R.SIZE_RULE['line_width_longest'] == 0.90
    assert R.SIZE_RULE['line_min_h'] == 0.060 and R.SIZE_RULE['line_max_h'] == 0.095


def test_big_line_passes():
    r = subprocess.run([sys.executable, TOOL, 'check', _img(130), '--alpha', '--box', 'line', '0', '850', '1080', '1100'])
    assert r.returncode == 0


def test_small_line_fails():
    r = subprocess.run([sys.executable, TOOL, 'check', _img(80), '--alpha', '--box', 'line', '0', '850', '1080', '1100'])
    assert r.returncode == 1
