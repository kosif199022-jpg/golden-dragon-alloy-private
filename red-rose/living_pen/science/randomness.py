"""Controlled randomness: Perlin gradient noise, fBm, Bridson Poisson-disk sampling, seeded jitter.

Sources (theory only, original code): Perlin, "Improving Noise" (SIGGRAPH 2002, quintic fade);
Bridson, "Fast Poisson Disk Sampling in Arbitrary Dimensions" (SIGGRAPH 2007 sketch);
Shiffman, *The Nature of Code* ch.0 (randomness, Gaussian, Perlin noise); Ebert et al., *Texturing &
Modeling: A Procedural Approach* (fBm).

Pen use: hand tremor on strokes, paper grain, wind gusts for the scarf, lamp flicker, scattering of
puddles/leaves/stars without clumps (Poisson disk). Measured guarantees: noise is zero at lattice points,
bounded, continuous and deterministic per seed; Poisson-disk points respect the minimum distance and fill
the domain (maximal: no gap larger than 2r).
"""
from __future__ import annotations
import math
import numpy as np


class Perlin2D:
    def __init__(self, seed=0):
        rng = np.random.default_rng(seed)
        self.perm = np.concatenate([rng.permutation(256)] * 2)
        ang = rng.uniform(0, 2 * math.pi, 256)
        self.grad = np.stack([np.cos(ang), np.sin(ang)], 1)

    @staticmethod
    def _fade(t):
        return t * t * t * (t * (t * 6 - 15) + 10)

    def __call__(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
        xf, yf = x - xi, y - yi
        xi, yi = xi & 255, yi & 255
        def g(ix, iy, dx, dy):
            h = self.perm[self.perm[ix] + iy]
            gr = self.grad[h]
            return gr[..., 0] * dx + gr[..., 1] * dy
        n00 = g(xi, yi, xf, yf)
        n10 = g(xi + 1, yi, xf - 1, yf)
        n01 = g(xi, yi + 1, xf, yf - 1)
        n11 = g(xi + 1, yi + 1, xf - 1, yf - 1)
        u, v = self._fade(xf), self._fade(yf)
        return (n00 * (1 - u) + n10 * u) * (1 - v) + (n01 * (1 - u) + n11 * u) * v

    def fbm(self, x, y, octaves=5, lacunarity=2.0, gain=0.5):
        total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
        for _ in range(octaves):
            total = total + amp * self(np.asarray(x) * freq, np.asarray(y) * freq)
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm


def poisson_disk(width, height, r, k=30, seed=0):
    """Bridson's algorithm: blue-noise points with pairwise distance >= r, O(N)."""
    rng = np.random.default_rng(seed)
    cell = r / math.sqrt(2)
    gw, gh = int(math.ceil(width / cell)), int(math.ceil(height / cell))
    grid = -np.ones((gh, gw), int)
    pts = []
    def fits(p):
        gx, gy = int(p[0] / cell), int(p[1] / cell)
        for yy in range(max(gy - 2, 0), min(gy + 3, gh)):
            for xx in range(max(gx - 2, 0), min(gx + 3, gw)):
                j = grid[yy, xx]
                if j >= 0 and (pts[j][0] - p[0]) ** 2 + (pts[j][1] - p[1]) ** 2 < r * r:
                    return False
        return True
    first = (rng.uniform(0, width), rng.uniform(0, height))
    pts.append(first)
    grid[int(first[1] / cell), int(first[0] / cell)] = 0
    active = [0]
    while active:
        idx = active[rng.integers(len(active))]
        base = pts[idx]
        for _ in range(k):
            a = rng.uniform(0, 2 * math.pi)
            rad = rng.uniform(r, 2 * r)
            p = (base[0] + rad * math.cos(a), base[1] + rad * math.sin(a))
            if 0 <= p[0] < width and 0 <= p[1] < height and fits(p):
                pts.append(p)
                grid[int(p[1] / cell), int(p[0] / cell)] = len(pts) - 1
                active.append(len(pts) - 1)
                break
        else:
            active.remove(idx)
    return np.array(pts)


def tremor(points, amplitude=0.6, frequency=0.08, seed=0):
    """Hand tremor along a polyline: displace along the normal by smooth 1-D noise (pixels)."""
    p = np.asarray(points, float)
    n = Perlin2D(seed)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    tang = np.gradient(p, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-12)
    normal = np.stack([-tang[:, 1], tang[:, 0]], 1)
    return p + normal * (amplitude * n(s * frequency, np.full_like(s, 0.5)))[:, None]


def selftest():
    n = Perlin2D(7)
    xs = np.arange(0, 10)
    lattice = float(np.max(np.abs(n(xs, xs * 0 + 3))))
    grid = np.linspace(0, 20, 400)
    vals = n(grid[:, None], grid[None, :])
    step = np.abs(np.diff(vals, axis=0)).max()
    same = float(np.max(np.abs(Perlin2D(7)(grid, grid) - n(grid, grid))))
    pts = poisson_disk(10, 10, 0.5, seed=2)
    d = np.linalg.norm(pts[:, None] - pts[None], axis=2) + np.eye(len(pts)) * 99
    probes = np.random.default_rng(5).uniform(0, 10, (2000, 2))
    gap = float(np.max(np.min(np.linalg.norm(probes[:, None] - pts[None], axis=2), axis=1)))
    out = {"lattice_zero": lattice, "range": [float(vals.min()), float(vals.max())], "max_step": float(step),
           "deterministic_err": same, "poisson_min_dist": float(d.min()), "poisson_n": len(pts), "max_gap": gap}
    out["ok"] = (lattice < 1e-12 and vals.min() > -1 and vals.max() < 1 and step < 0.1 and same == 0
                 and d.min() >= 0.5 and gap < 1.0)
    return out
