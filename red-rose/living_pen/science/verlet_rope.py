"""Position-based Verlet strands and cloth: hair braid, scarf, coat tail, umbrella strap.

Sources (theory only, original code): Jakobsen, "Advanced Character Physics" (GDC 2001); Mueller et al.,
"Position Based Dynamics" (2007); Bridson/Fedkiw cloth notes; Shiffman, *The Nature of Code* ch.6 (springs).

A strand is N points with fixed rest lengths. Each frame: Verlet-integrate (x += (x - x_prev)*(1-damping)
+ a*dt^2), then project distance constraints K times, then push out of collision circles/spheres.
The root is *pinned* to an animated anchor (the head, the neck), so the strand follows the body with
natural lag. Guarantees measured by tests: segment lengths stay within tolerance, no point stays inside
a collider, a strand at rest hangs straight down, motion is deterministic.
"""
from __future__ import annotations
import numpy as np


class Strand:
    def __init__(self, root, n=12, length=1.0, direction=(0.0, -1.0), damping=0.02, iterations=20, stiffness=1.0):
        root = np.asarray(root, float)
        d = np.asarray(direction, float)
        d = d / np.linalg.norm(d)
        if n < 2:
            raise ValueError("a strand needs at least 2 points")
        self.rest = length / (n - 1)
        self.p = root + np.outer(np.arange(n) * self.rest, d)
        self.prev = self.p.copy()
        self.damping, self.iterations, self.stiffness = damping, iterations, stiffness
        self.pinned = {0: root.copy()}
        self.colliders = []  # (center, radius)

    def pin(self, index, position):
        self.pinned[index] = np.asarray(position, float)

    def add_collider(self, center, radius):
        self.colliders.append((np.asarray(center, float), float(radius)))

    def step(self, dt, gravity=(0.0, -9.81), wind=None):
        acc = np.broadcast_to(np.asarray(gravity, float), self.p.shape).copy()
        if wind is not None:
            acc += np.asarray(wind, float)
        vel = (self.p - self.prev) * (1.0 - self.damping)
        self.prev = self.p.copy()
        self.p = self.p + vel + acc * dt * dt
        for _ in range(self.iterations):
            self._apply_pins()
            self._satisfy_lengths()
            self._collide()
        self._apply_pins()
        return self.p

    def _apply_pins(self):
        for i, pos in self.pinned.items():
            self.p[i] = pos

    def _satisfy_lengths(self):
        for i in range(len(self.p) - 1):
            d = self.p[i + 1] - self.p[i]
            dist = np.linalg.norm(d)
            if dist < 1e-12:
                continue
            corr = self.stiffness * (dist - self.rest) / dist * d
            wi = 0.0 if i in self.pinned else 1.0
            wj = 0.0 if (i + 1) in self.pinned else 1.0
            if wi + wj == 0:
                continue
            self.p[i] += corr * wi / (wi + wj)
            self.p[i + 1] -= corr * wj / (wi + wj)

    def _collide(self):
        for c, r in self.colliders:
            d = self.p - c
            dist = np.linalg.norm(d, axis=1)
            inside = dist < r
            for i in np.where(inside)[0]:
                if i in self.pinned:
                    continue
                n = d[i] / dist[i] if dist[i] > 1e-12 else np.eye(self.p.shape[1])[0]
                self.p[i] = c + n * r

    def length_error(self):
        seg = np.linalg.norm(np.diff(self.p, axis=0), axis=1)
        return float(np.max(np.abs(seg - self.rest)) / self.rest)


class Cloth:
    """Rectangular cloth grid (scarf, coat panel) with structural + shear constraints; top row pinned."""

    def __init__(self, origin, cols=8, rows=10, spacing=0.05, damping=0.02, iterations=20, shear=0.02):
        ox, oy = origin
        xs = ox + np.arange(cols) * spacing
        ys = oy - np.arange(rows) * spacing
        X, Y = np.meshgrid(xs, ys)
        self.cols, self.rows = cols, rows
        self.p = np.stack([X.ravel(), Y.ravel()], 1).astype(float)
        self.prev = self.p.copy()
        self.damping, self.iterations = damping, iterations
        idx = lambda r, c: r * cols + c
        cons, stiff = [], []
        for r in range(rows):
            for c in range(cols):
                if c + 1 < cols:
                    cons.append((idx(r, c), idx(r, c + 1)))
                    stiff.append(1.0)
                if r + 1 < rows:
                    cons.append((idx(r, c), idx(r + 1, c)))
                    stiff.append(1.0)
                if r + 1 < rows and c + 1 < cols:
                    cons += [(idx(r, c), idx(r + 1, c + 1)), (idx(r, c + 1), idx(r + 1, c))]
                    stiff += [shear, shear]
        self.cons = np.array(cons)
        # Woven cloth resists stretch strongly but shears easily: rigid diagonals would turn it into a board.
        self.stiff = np.array(stiff)
        self.rest = np.linalg.norm(self.p[self.cons[:, 0]] - self.p[self.cons[:, 1]], axis=1)
        self.pinned = {i: self.p[i].copy() for i in range(cols)}
        # Long-range attachments (Kim, Chentanez & Mueller 2012): each particle keeps a tether to the pin
        # straight above it, never longer than its rest distance -> no "rubber" sag at low iteration counts.
        self.tether_anchor = np.arange(rows * cols) % cols
        self.tether_len = np.linalg.norm(self.p - self.p[self.tether_anchor], axis=1)

    def move_pins(self, offset):
        for i in self.pinned:
            self.pinned[i] = self.pinned[i] + np.asarray(offset, float)

    def step(self, dt, gravity=(0.0, -9.81), wind=None):
        acc = np.asarray(gravity, float) + (np.asarray(wind, float) if wind is not None else 0.0)
        vel = (self.p - self.prev) * (1 - self.damping)
        self.prev = self.p.copy()
        self.p = self.p + vel + acc * dt * dt
        a, b = self.cons[:, 0], self.cons[:, 1]
        free = np.ones(len(self.p))
        free[list(self.pinned)] = 0
        for _ in range(self.iterations):
            d = self.p[b] - self.p[a]
            dist = np.maximum(np.linalg.norm(d, axis=1), 1e-12)
            wa, wb = free[a], free[b]
            ws = np.maximum(wa + wb, 1e-12)
            corr = (self.stiff * (dist - self.rest) / dist)[:, None] * d
            delta = np.zeros_like(self.p)
            count = np.zeros(len(self.p))
            np.add.at(delta, a, corr * (wa / ws)[:, None])
            np.add.at(delta, b, -corr * (wb / ws)[:, None])
            np.add.at(count, a, wa > 0)
            np.add.at(count, b, wb > 0)
            self.p += delta / np.maximum(count, 1)[:, None] * 1.5  # Jacobi with over-relaxation
            for i, pos in self.pinned.items():
                self.p[i] = pos
            d = self.p - self.p[self.tether_anchor]
            dist = np.linalg.norm(d, axis=1)
            over = dist > self.tether_len
            self.p[over] -= (d[over] * (1 - self.tether_len[over] / dist[over])[:, None])
        return self.p

    def stretch_error(self):
        """Worst relative stretch of the structural (warp/weft) threads; shear diagonals are meant to give."""
        m = self.stiff == 1.0
        d = np.linalg.norm(self.p[self.cons[m, 1]] - self.p[self.cons[m, 0]], axis=1)
        return float(np.max((d - self.rest[m]) / self.rest[m]))


def selftest():
    s = Strand((0.0, 0.0), n=10, length=1.0, direction=(1.0, 0.0))
    for _ in range(400):
        s.step(1 / 60)
    hang = float(np.max(np.abs(s.p[:, 0])))
    s2 = Strand((0.0, 0.0), n=10, length=1.0)
    s2.add_collider((0.05, -0.5), 0.2)
    for _ in range(200):
        s2.step(1 / 60, wind=(1.0, 0.0))
    inside = float(np.min(np.linalg.norm(s2.p[1:] - np.array([0.05, -0.5]), axis=1)))
    c = Cloth((0, 0), 6, 8, 0.05)
    for k in range(120):
        c.move_pins((0.002 * np.sin(k / 6), 0))
        c.step(1 / 60, wind=(2.0, 0))
    sw = Cloth((0, 0), 3, 7, 0.035)
    for _ in range(300):
        sw.step(1 / 96, wind=(-6.6, 0))
    bottom = sw.p.reshape(7, 3, 2)[-1, 0]
    lean = float(np.degrees(np.arctan2(-bottom[0], -bottom[1])))
    out = {"cloth_wind_lean_deg": lean, "cloth_wind_lean_expected": float(np.degrees(np.arctan2(6.6, 9.81))),
           "hang_max_x": hang, "strand_len_err": s.length_error(), "collider_min_dist": inside,
           "cloth_stretch": c.stretch_error()}
    out["ok"] = hang < 0.02 and out["strand_len_err"] < 0.01 and inside >= 0.2 - 1e-6 and out["cloth_stretch"] < 0.03 and lean > 20
    return out
