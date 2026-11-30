"""Media physics for the student pen, rebuilt natively from the ideas in the owner's V78 package.

The V78 package was read, not executed, and none of its code is copied here. Its principles were checked against
the books before adopting them:
- km_mix / km_glaze      VAL-07, COL-06  pigment mixing by absorption/scattering (Kubelka-Munk, 3 bands:
                         an RGB approximation, not a spectral model): complements make rich darks, not grey.
- bristle_stroke         VAL-14, STY-15  a brush is many bristles with their own ink; dry brush when ink runs low.
- VerletChain            MAN-03, FIG-15  hair and ribbons as a chain of fixed-length links with gravity, wind and a
                         body collider (position-based Verlet).
- sdf_form_values        VAL-01, FIG-08  a mannequin of blended volumes (signed distance fields), ray-marched, and
                         sorted into Hammond's five values to study light on form.
- balloon_ok             STO-04, CAR-08  at most 18 words in a balloon (hart p.96).
"""
import math

import numpy as np

from .book_exercises import GUIDE, INK, _Sheet, _straight

# ---------------------------------------------------------------- Kubelka-Munk pigments
PIGMENTS = {          # reflectance per R, G, B band (0..1): an artist palette, not measured spectra
    "ultramarine": (.10, .20, .66), "burnt_sienna": (.62, .26, .12), "crimson": (.70, .10, .18),
    "ochre": (.84, .64, .22), "viridian": (.12, .48, .36), "lamp_black": (.04, .04, .05), "white": (.96, .96, .94),
}


def ks(r):
    r = np.clip(np.asarray(r, float), .01, .995)
    return (1 - r) ** 2 / (2 * r)


def reflect(k):
    k = np.maximum(0., np.asarray(k, float))
    return np.clip(1 + k - np.sqrt(k * k + 2 * k), 0., 1.)


def km_mix(weights):
    """Mix pigments by adding their K/S in proportion (single-constant Kubelka-Munk)."""
    tot = sum(max(0., float(w)) for w in weights.values())
    if tot <= 0 or any(p not in PIGMENTS for p in weights):
        raise ValueError("known pigments with positive total weight required")
    k = sum(max(0., float(w)) / tot * ks(PIGMENTS[p]) for p, w in weights.items())
    r = reflect(k)
    return {"rgb": [int(round(v * 255)) for v in r], "ks": [round(float(v), 4) for v in k]}


def km_glaze(base_rgb01, pigment, thickness):
    """A translucent layer over a canvas: interpolate in K/S space, not in RGB."""
    t = np.clip(np.asarray(thickness, float), 0, 1)[..., None]
    return reflect(ks(base_rgb01) * (1 - t) + ks(PIGMENTS[pigment]) * t)


def paper_tooth(h, w, seed=78, rough=.4):
    rng = np.random.default_rng(seed)
    coarse = rng.random((max(2, h // 6), max(2, w // 6)))
    coarse = np.kron(coarse, np.ones((6, 6)))[:h, :w]
    if coarse.shape != (h, w):
        coarse = np.pad(coarse, ((0, h - coarse.shape[0]), (0, w - coarse.shape[1])), mode="edge")
    return np.clip((1 - rough) * coarse + rough * rng.random((h, w)), 0, 1)


# ---------------------------------------------------------------- bristle brush
def bristle_stroke(path, h, w, bristles=16, width=18., ink=360., seed=7):
    """Thickness map of a multi-bristle stroke; each bristle spends its own ink, dry brush appears near the end."""
    rng = np.random.default_rng(seed)
    tooth = paper_tooth(h, w, seed)
    off = np.linspace(-.5, .5, bristles) + rng.normal(0, .03, bristles)
    res = ink * rng.uniform(.75, 1.15, bristles)
    out = np.zeros((h, w)); skipped = laid = 0
    P = [np.array(p[:2], float) for p in path]; pr = [p[2] if len(p) > 2 else 1. for p in path]
    for i in range(len(P) - 1):
        seg = P[i + 1] - P[i]; L = float(np.linalg.norm(seg))
        if L < 1e-6:
            continue
        n = np.array([-seg[1], seg[0]]) / L
        for s in range(max(2, int(L * 1.5))):
            u = s / max(2, int(L * 1.5)); c = P[i] + seg * u; p = pr[i] * (1 - u) + pr[i + 1] * u
            for b in range(bristles):
                if res[b] <= 0:
                    continue
                x, y = (c + n * off[b] * width * p).round().astype(int)
                if not (1 <= x < w - 1 and 1 <= y < h - 1):
                    continue
                level = res[b] / ink
                if level < .35 and tooth[y, x] > level * 2.4:      # bristle skips the paper's high grain
                    skipped += 1
                    continue
                out[y - 1:y + 2, x - 1:x + 2] = np.maximum(out[y - 1:y + 2, x - 1:x + 2], .3 * p * min(1, level * 1.5))
                res[b] -= L / max(2, int(L * 1.5)) * (.65 + .5 * p); laid += 1
    return out, {"ink_left": round(float(np.clip(res, 0, None).mean() / ink), 3), "dry_skips": skipped, "dabs": laid}


# ---------------------------------------------------------------- Verlet hair / ribbon
class VerletChain:
    def __init__(self, anchor, links=10, length=12., gravity=.5, damping=.985):
        if links < 2 or length <= 0:
            raise ValueError("at least 2 links of positive length")
        self.L, self.g, self.d = float(length), float(gravity), float(damping)
        self.p = np.array([[anchor[0], anchor[1] + i * length] for i in range(links + 1)], float)
        self.q = self.p.copy()

    def step(self, anchor=None, wind=0., collider=None, iters=12):
        if anchor is not None:
            self.p[0] = anchor
        v = (self.p - self.q) * self.d
        self.q = self.p.copy()
        self.p[1:] += v[1:] + np.array([wind, self.g])
        for _ in range(iters):
            if collider is not None:                  # push out first, then restore link lengths
                c, r = np.array(collider[0], float), float(collider[1])
                dv = self.p[1:] - c; dist = np.linalg.norm(dv, axis=1)
                inside = dist < r
                self.p[1:][inside] = c + dv[inside] / np.maximum(dist[inside], 1e-9)[:, None] * r
            for i in range(len(self.p) - 1):
                d = self.p[i + 1] - self.p[i]; dist = max(float(np.linalg.norm(d)), 1e-9)
                corr = d * (dist - self.L) / dist
                if i == 0:
                    self.p[1] -= corr
                else:
                    self.p[i] += corr / 2; self.p[i + 1] -= corr / 2
        return self.p.copy()

    def stretch(self):
        seg = np.linalg.norm(np.diff(self.p, axis=0), axis=1)
        return float(np.max(np.abs(seg - self.L)) / self.L)


# ---------------------------------------------------------------- SDF form study
def _smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def _capsule(p, a, b, r):
    a, b = np.array(a), np.array(b); pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - ba * h[..., None], axis=-1) - r


def _sphere(p, c, r):
    return np.linalg.norm(p - np.array(c), axis=-1) - r


def mannequin_sdf(p):
    """Head, chest, pelvis and limbs as blended volumes (contrapposto-ish), y up."""
    d = _sphere(p, (0, .78, 0), .12)
    d = _smin(d, _capsule(p, (0, .66, 0), (0, .55, 0), .05), .04)
    d = _smin(d, _sphere(p, (-.02, .36, 0), .2), .06)
    d = _smin(d, _capsule(p, (-.02, .36, 0), (.05, 0, 0), .12), .08)
    d = _smin(d, _sphere(p, (.06, -.02, 0), .17), .06)
    for a, b, r in (((-.24, .5, 0), (-.3, .18, .04), .06), ((-.3, .18, .04), (-.26, -.1, .08), .045),
                    ((.24, .46, 0), (.32, .2, -.04), .06), ((.32, .2, -.04), (.4, 0, .06), .045),
                    ((.14, -.08, 0), (.15, -.52, .03), .08), ((.15, -.52, .03), (.12, -.94, 0), .06),
                    ((-.08, -.1, 0), (-.2, -.5, .1), .08), ((-.2, -.5, .1), (-.24, -.9, .04), .06)):
        d = _smin(d, _capsule(p, a, b, r), .05)
    return d


def sdf_form_values(w=160, h=240, light=(-.55, .6, .6)):
    """Ray-march the mannequin; return the five-value map (1 light .. 5 cast shadow, 0 background)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    u = (xx / (w - 1) * 2 - 1) * w / h * 1.15; v = (1 - yy / (h - 1) * 2) * 1.15
    ro = np.array([0., -.05, 3.]); rd = np.stack([u, v, np.full_like(u, -2.5)], -1)
    rd /= np.linalg.norm(rd, axis=-1, keepdims=True)
    t = np.zeros((h, w)); hit = np.zeros((h, w), bool)
    for _ in range(48):
        d = mannequin_sdf(ro + rd * t[..., None])
        hit |= d < .003
        t = np.where(hit | (t > 5), t, t + d)
    p = ro + rd * t[..., None]; e = .003
    n = np.stack([mannequin_sdf(p + dv) - mannequin_sdf(p - dv) for dv in np.eye(3) * e], -1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    L = np.array(light, float); L /= np.linalg.norm(L)
    nl = (n * L).sum(-1)
    # self shadow toward the light (soft cast shadow on the body itself)
    sh = np.ones((h, w)); ts = np.full((h, w), .02)
    for _ in range(24):
        d = mannequin_sdf(p + L * ts[..., None])
        sh = np.minimum(sh, np.clip(8 * d / ts, 0, 1)); ts += np.clip(d, .01, .2)
    vals = np.zeros((h, w), int)
    bounce = (n[..., 1] < -.2) & (nl < 0)
    vals[hit] = 2
    vals[hit & (nl > .55)] = 1                          # full light
    vals[hit & (nl < .12)] = 3                          # core shadow edge
    vals[hit & bounce] = 4                              # reflected light from the ground
    vals[hit & (nl > .12) & (sh < .35)] = 5             # cast shadow
    counts = {k: int((vals == k).sum()) for k in range(6)}
    return vals, {"hit": round(float(hit.mean()), 4), "counts": counts}


def balloon_ok(text, limit=18):
    """Hart's rule of thumb: 18 words or fewer per dialogue balloon (fewer is better)."""
    words = len(text.split())
    return {"words": words, "ok": words <= limit, "better": words <= 14}


# ---------------------------------------------------------------- exercises (pen-drawn sheets)
def km_darks():
    """VAL-07/COL-06: a complementary pair mixed by K/S; the middle steps are rich darks, not mud-grey."""
    sh = _Sheet(); rows = []
    for i in range(7):
        t = i / 6; c = km_mix({"ultramarine": 1 - t, "burnt_sienna": t})["rgb"]
        x = .1 + .8 * i / 6
        for k in range(9):
            sh.line(_straight((x - .045, .3 + k * .03), (x + .045, .3 + k * .03), 4), width=9, rgb=c, angle=90)
        rows.append(c)
    lin = [int((a + b) / 2) for a, b in zip(rows[0], rows[-1])]
    for k in range(9):
        sh.line(_straight((.455, .7 + k * .02), (.545, .7 + k * .02), 4), width=6, rgb=lin, angle=90)
    _, spec = sh.spec()
    mid = rows[3]
    return spec, {"lesson": "VAL-07", "km_steps": rows, "linear_mid": lin,
                  "km_mid_darker_than_linear": sum(mid) < sum(lin)}


def verlet_hair():
    """MAN-03: five hair ribbons fall over a shoulder; links keep their length (no rubber hair)."""
    sh = _Sheet(); worst = 0.
    col = ((.5, .52), .09)
    sh.ellipse(*col[0], col[1], col[1], width=1.6, rgb=GUIDE)
    for k in range(5):
        ch = VerletChain((.34 + k * .05, .16), links=12, length=.032, gravity=.0009)
        for s in range(70):
            ch.step(wind=.0004 * (1 + math.sin(s * .2)), collider=col)
        worst = max(worst, ch.stretch())
        sh.line([tuple(p) for p in ch.p], width=2.6 - k * .2, rgb=INK)
    _, spec = sh.spec()
    return spec, {"lesson": "MAN-03", "max_link_stretch": round(worst, 4), "links_hold": worst < .05}


def sdf_five_values():
    """VAL-01: a ray-marched mannequin sorted into the five values, drawn as value bands with the pen."""
    vals, rep = sdf_form_values(64, 96)
    sh = _Sheet(); tone = {1: 236, 2: 190, 3: 70, 4: 140, 5: 40}
    for v in (2, 1, 4, 3, 5):
        for y in range(0, 96, 2):
            xs = np.where(vals[y] == v)[0]
            if len(xs) == 0:
                continue
            runs = np.split(xs, np.where(np.diff(xs) > 1)[0] + 1)
            for r in runs[:2]:
                if len(r) < 2:
                    continue
                x0, x1 = .2 + r[0] / 64 * .6, .2 + r[-1] / 64 * .6
                g = tone[v]
                try:
                    sh.line(_straight((x0, .06 + y / 96 * .88), (x1, .06 + y / 96 * .88), 2), width=5, rgb=[g, g - 4, g - 10], angle=90)
                except ValueError:
                    break
    _, spec = sh.spec()
    return spec, {"lesson": "VAL-01", **rep, "all_five": all(rep["counts"][k] > 0 for k in range(1, 6))}


MEDIA_EXERCISES = {"km-darks": km_darks, "verlet-hair": verlet_hair, "sdf-five-values": sdf_five_values}
