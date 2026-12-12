"""complete: fill a hidden region, say how sure we are, and never call it the original.

Candidates: OpenCV Telea and Navier-Stokes inpainting, and mirror completion about the best symmetry axis
(for symmetric subjects). The method is chosen by self-validation: a ring of KNOWN pixels around the hole is hidden,
each method predicts it, and the lowest error wins (then fills the real hole). Output: filled image, a confidence
map (1 at the known edge, falling with distance into the hole) and a certificate whose level is 'inferred'.
"""
import numpy as np, cv2
from scipy import ndimage
from . import metrics as M

def _mirror(bgr, hole):
    h, w = hole.shape; best = None
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(float); known = ~hole
    for cx in np.linspace(0.3 * w, 0.7 * w, 41):
        xs = np.arange(w); mx = np.round(2 * cx - xs).astype(int); ok = (mx >= 0) & (mx < w)
        a = g[:, ok]; b = g[:, mx[ok]]; kk = known[:, ok] & known[:, mx[ok]]
        if kk.sum() < 500: continue
        err = float(np.abs(a - b)[kk].mean())
        if best is None or err < best[0]: best = (err, cx)
    if best is None: return None, None
    cx = best[1]; out = bgr.copy(); ys, xs = np.nonzero(hole)
    mx = np.round(2 * cx - xs).astype(int); ok = (mx >= 0) & (mx < w) & ~hole[ys, np.clip(mx, 0, w - 1)]
    out[ys[ok], xs[ok]] = bgr[ys[ok], mx[ok]]
    rest = hole.copy(); rest[ys[ok], xs[ok]] = False
    if rest.any(): out = cv2.inpaint(out, rest.astype(np.uint8), 5, cv2.INPAINT_TELEA)
    return out, dict(axis_x=float(cx), symmetry_err=best[0])

def _hp(img, sg=2.0):
    f = img.astype(np.float32); return f - cv2.GaussianBlur(f, (0, 0), sg)

def _texture(bgr, hole, P=12, cands=700, seed=0):
    """Structure from Navier-Stokes, texture from the image itself: every hole patch borrows the high-frequency
    detail of the known patch whose low-frequency look best matches the structure fill there (exemplar transfer)."""
    rng = np.random.default_rng(seed)
    base = cv2.inpaint(bgr, hole.astype(np.uint8), 7, cv2.INPAINT_NS).astype(np.float32)
    low = cv2.GaussianBlur(base, (0, 0), 2.0); hp = _hp(bgr)
    H, W = hole.shape
    ring = (cv2.dilate(hole.astype(np.uint8), np.ones((6 * P + 1,) * 2, np.uint8)) > 0) & ~hole
    okc = ring.copy(); okc[:P, :] = okc[-P:, :] = False; okc[:, :P] = okc[:, -P:] = False
    known_full = ~(cv2.dilate(hole.astype(np.uint8), np.ones((P + 1, P + 1), np.uint8)) > 0)
    cy, cx = np.nonzero(okc & known_full)
    if len(cy) < 20: return base.astype(np.uint8), {}
    pick = rng.choice(len(cy), min(cands, len(cy)), replace=False); cy, cx = cy[pick] - P // 2, cx[pick] - P // 2
    lowS = np.stack([low[y:y + P, x:x + P] for y, x in zip(cy, cx)]).reshape(len(cy), -1)
    hpS = np.stack([hp[y:y + P, x:x + P] for y, x in zip(cy, cx)])
    out = base.copy(); acc = np.zeros((H, W, 3), np.float32); wsum = np.zeros((H, W, 1), np.float32)
    win = np.outer(np.hanning(P + 2)[1:-1], np.hanning(P + 2)[1:-1]).astype(np.float32)[..., None]
    ys, xs = np.nonzero(hole); step = P // 2
    for y in range(max(0, ys.min() - step), min(H - P, ys.max()) + 1, step):
        for x in range(max(0, xs.min() - step), min(W - P, xs.max()) + 1, step):
            if not hole[y:y + P, x:x + P].any(): continue
            q = low[y:y + P, x:x + P].reshape(-1)
            i = int(np.argmin(((lowS - q) ** 2).sum(1)))
            acc[y:y + P, x:x + P] += hpS[i] * win; wsum[y:y + P, x:x + P] += win
    detail = np.where(wsum > 1e-6, acc / np.maximum(wsum, 1e-6), 0)
    out[hole] = (base + detail)[hole]
    return np.clip(out, 0, 255).astype(np.uint8), {}

METHODS = {
    'texture': _texture,
    'telea': lambda img, hole: (cv2.inpaint(img, hole.astype(np.uint8), 7, cv2.INPAINT_TELEA), {}),
    'navier_stokes': lambda img, hole: (cv2.inpaint(img, hole.astype(np.uint8), 7, cv2.INPAINT_NS), {}),
    'mirror': _mirror,
}

def complete(bgr, hole, gt=None, ring=None):
    hole = hole.astype(bool)
    ring = ring or max(4, int(round(0.25 * np.sqrt(hole.sum()))))
    grown = cv2.dilate(hole.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * ring + 1,) * 2)) > 0
    test = grown & ~hole                                      # known pixels we pretend are missing
    scores = {}
    for name, fn in METHODS.items():
        pred, info = fn(bgr, grown)
        if pred is None: continue
        lp = lambda im: cv2.GaussianBlur(im, (0, 0), 2.0)
        e_ref = float(np.std(_hp(bgr)[test])); e_pred = float(np.std(_hp(pred)[test]))
        ratio = e_pred / max(e_ref, 1e-6)
        sc = dict(psnr_ring=M.psnr(pred, bgr, test), psnr_lowpass_ring=M.psnr(lp(pred), lp(bgr), test),
                  texture_energy_ratio=ratio, dE_ring=M.delta_e(pred, bgr, test)['mean'], **info)
        # structure (low-pass PSNR) and texture (high-frequency energy close to the surroundings); PSNR alone rewards blur
        sc['score'] = sc['psnr_lowpass_ring'] - 10 * abs(np.log(max(ratio, 1e-3)))
        scores[name] = sc
    choice = max(scores, key=lambda k: scores[k]['score'])
    out, info = METHODS[choice](bgr, hole)
    d = ndimage.distance_transform_edt(hole)
    conf = np.where(hole, np.exp(-d / max(ring, 1)), 1.0).astype(np.float32)
    met = dict(hole_px=int(hole.sum()), inferred_pct=float(100 * hole.mean()), method=choice, validation=scores,
               mean_confidence_in_hole=float(conf[hole].mean()) if hole.any() else 1.0)
    if gt is not None:
        met.update(psnr_hole_vs_truth=M.psnr(out, gt, hole), dE_hole_vs_truth=M.delta_e(out, gt, hole))
    cert = dict(gate='complete', level='inferred', passed=None, metrics=met,
                note='the filled pixels are a best hypothesis chosen by self-validation on known pixels; they are not the original. '
                     'Confidence map: 1 = known, falling with distance into the hole.')
    return out, conf, cert
