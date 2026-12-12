"""pen_measure: the measure-and-correct mind recovers known parameters and certifies honestly."""
import os, sys, glob, numpy as np, cv2, pytest
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'scripts'))
from pen_measure import fontclone as F, cutout as C, complete as P, metrics as M

def _font():
    for p in glob.glob(os.path.expanduser('~/.red-rose/fonts/dxhmen/DxhmenDuaClassic-Regular.ttf')) + \
             glob.glob(os.path.expanduser('~/golden-dragon/engine/tools/lyric_couple/fonts/Amiri-Bold.ttf')):
        return p
    pytest.skip('no Arabic font available')

def test_topology_and_robust():
    m = np.zeros((40, 40), bool); m[5:35, 5:35] = True; m[15:25, 15:25] = False
    assert M.topology(m) == dict(components=1, holes=1, euler=0)
    r = M.robust(list(np.full(60, 10.0)) + [500.0])
    assert r['median'] == 10.0 and r['inliers'] == 60

def test_fontclone_recovers_known_params():
    f = _font(); T = 'يا رب'
    truth = dict(size=90, xr=380, yb=120, sx=1.04, shear=0.05, delta=0.6)
    cov = F.render(f, T, (170, 420), truth)
    q, c, trace = F.fit(cov, f, T)
    met = M.shape(cov, c)
    assert met['iou'] >= 0.98 and met['hausdorff95_px'] <= 1.0, met
    assert abs(q['sx'] - 1.04) < 0.02 and abs(q['shear'] - 0.05) < 0.03 and abs(q['delta'] - 0.6) < 0.3
    losses = [t['loss'] for t in trace if 'loss' in t]; assert losses[-1] <= losses[0]

def test_certificate_fails_closed():
    cert = M.certificate('fontclone', 'modelled', dict(iou=0.9, hausdorff95_px=3.0), M.BOUNDS)
    assert cert['passed'] is False and not cert['checks']['iou_min']['ok']

def test_cutout_keeps_original_pixels():
    rng = np.random.default_rng(0)
    bg = (rng.random((120, 120, 3)) * 80 + 100).astype(np.uint8)
    a = np.zeros((120, 120), np.float32); cv2.circle(a, (60, 60), 30, 1.0, -1); a = cv2.GaussianBlur(a, (0, 0), 1.0)
    img = (a[..., None] * np.array([30, 60, 220]) + (1 - a[..., None]) * bg).astype(np.uint8)
    rgba, al, unc, cert = C.cutout(img, box=(20, 20, 80, 80), gt_alpha=a)
    assert cert['metrics']['iou_mask'] > 0.95
    op = al >= 0.996
    assert np.array_equal(rgba[op][:, :3], img[..., ::-1][op])      # opaque pixels are the source pixels

def test_complete_is_inferred_and_validated():
    g = np.tile(np.linspace(0, 255, 160, dtype=np.float32), (120, 1)); img = cv2.merge([g, g, g]).astype(np.uint8)
    hole = np.zeros((120, 160), bool); hole[50:70, 70:90] = True
    out, conf, cert = P.complete(img, hole, gt=img)
    assert cert['level'] == 'inferred' and cert['metrics']['psnr_hole_vs_truth'] > 30
    assert conf[~hole].min() == 1.0 and conf[hole].max() < 1.0
