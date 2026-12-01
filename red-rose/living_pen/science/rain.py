"""Physically grounded rain for night street scenes: drop speed, streak length, splashes and puddle ripples.

Sources (theory only, original code): Gunn & Kinzer (1949) terminal velocities; Atlas, Srivastava & Sekhon
(1973) fit v(D) = 9.65 - 10.3 exp(-0.6 D) m/s, D in mm; Marshall & Palmer (1948) drop-size distribution
N(D) = N0 exp(-L D), L = 4.1 R^-0.21 /mm; quadratic drag (Feynman Vol. I ch.12; White, *Fluid Mechanics*);
camera motion blur = speed * shutter time (*Real-Time Rendering* ch.12). Capillary ripples: rings expand at
roughly constant speed and decay exponentially (Hecht/Feynman Vol. I ch.51 for wave speed).

Measured guarantees: integrated drops converge to the empirical terminal speed; streak angle equals
atan(wind / v_t); the drop-size sampler reproduces the Marshall-Palmer mean (with the 0.3 mm floor); everything is seeded.
"""
from __future__ import annotations
import math
import numpy as np


def terminal_velocity(d_mm):
    """Empirical terminal speed (m/s) of a raindrop of diameter d_mm (valid ~0.1-6 mm)."""
    d = np.asarray(d_mm, float)
    return np.maximum(9.65 - 10.3 * np.exp(-0.6 * d), 0.0)


def drag_coefficient_for(d_mm, g=9.81):
    """k in a = g - k v^2 such that the steady state equals terminal_velocity(d)."""
    vt = terminal_velocity(d_mm)
    return g / np.maximum(vt, 1e-9) ** 2


def marshall_palmer(n, rain_rate_mm_h=5.0, seed=0, d_max=6.0):
    """Sample n drop diameters (mm): exponential with slope L = 4.1 R^-0.21, truncated at d_max."""
    lam = 4.1 * rain_rate_mm_h ** -0.21
    rng = np.random.default_rng(seed)
    d = rng.exponential(1.0 / lam, size=n)
    while np.any(d > d_max):
        bad = d > d_max
        d[bad] = rng.exponential(1.0 / lam, size=int(bad.sum()))
    return np.maximum(d, 0.3)  # below ~0.3 mm it is drizzle/mist; the empirical fit needs D > 0.11 mm


def mp_mean(rain_rate_mm_h=5.0, d_min=0.3):
    """Mean of max(D, d_min) for D ~ Exp(L): d_min + exp(-L d_min) / L."""
    lam = 4.1 * rain_rate_mm_h ** -0.21
    return d_min + math.exp(-lam * d_min) / lam


class RainField:
    """2-D rain in a box [0,W] x [0,H] metres (y up). Each drop falls at its own terminal speed plus wind."""

    def __init__(self, n=800, width=8.0, height=6.0, rain_rate=5.0, wind=1.5, seed=0):
        self.rng = np.random.default_rng(seed)
        self.W, self.H, self.wind = width, height, wind
        self.d = marshall_palmer(n, rain_rate, seed)
        self.vt = terminal_velocity(self.d)
        self.k = drag_coefficient_for(self.d)
        self.pos = np.stack([self.rng.uniform(0, width, n), self.rng.uniform(0, height, n)], 1)
        self.vel = np.stack([np.full(n, wind), -self.vt], 1)
        self.splashes = []  # (x, t0, size)

    def step(self, dt, t=0.0, g=9.81):
        # relative-air quadratic drag; wind carries drops horizontally
        rel = self.vel - np.array([self.wind, 0.0])
        speed = np.linalg.norm(rel, axis=1)
        # gravity explicitly, quadratic drag semi-implicitly: rel / (1 + k|rel|dt) never overshoots, any dt
        rel = (rel + np.array([0.0, -g]) * dt) / (1 + self.k[:, None] * speed[:, None] * dt)
        self.vel = rel + np.array([self.wind, 0.0])
        self.pos = self.pos + self.vel * dt
        hit = self.pos[:, 1] < 0
        for i in np.where(hit)[0]:
            self.splashes.append((float(self.pos[i, 0] % self.W), t, float(self.d[i])))
        self.pos[hit, 1] += self.H
        self.pos[:, 0] %= self.W
        return self.pos

    def streaks(self, shutter=1 / 48):
        """Line segments (start, end) a camera with this exposure would record for each drop."""
        return self.pos, self.pos - self.vel * shutter


def streak_angle_deg(wind, d_mm=2.0):
    """Lean of the streak from vertical (degrees)."""
    return math.degrees(math.atan2(abs(wind), float(terminal_velocity(d_mm))))


def ripple(r, t, speed=0.25, decay=1.8, wavelength=0.03, amp=1.0):
    """Height of a puddle ripple at distance r (m), t seconds after impact. Ring front travels at `speed`."""
    if t < 0:
        return np.zeros_like(np.asarray(r, float))
    r = np.asarray(r, float)
    front = speed * t
    envelope = np.exp(-((r - front) / (2 * wavelength)) ** 2) * math.exp(-decay * t)
    return amp * envelope * np.cos(2 * math.pi * (r - front) / wavelength)


def selftest():
    d = 2.0
    k = float(drag_coefficient_for(d))
    v, dt = 0.0, 1 / 240
    for _ in range(2400):
        v += (9.81 - k * v * v) * dt
    f = RainField(n=300, seed=3)
    for i in range(60):
        f.step(1 / 60, i / 60)
    s0, s1 = f.streaks()
    seg = s0 - s1
    lean = np.degrees(np.arctan2(np.abs(seg[:, 0]), np.abs(seg[:, 1])))
    expect = np.degrees(np.arctan2(f.wind, f.vt))
    sample = marshall_palmer(200000, 5.0, seed=1, d_max=50)
    out = {"v_terminal_sim": v, "v_terminal_emp": float(terminal_velocity(d)),
           "streak_angle_err_deg": float(np.max(np.abs(lean - expect))),
           "mp_mean_mm": float(sample.mean()), "mp_expected_mm": mp_mean(5.0),
           "splashes": len(f.splashes)}
    out["ok"] = (abs(v - out["v_terminal_emp"]) < 1e-3 and out["streak_angle_err_deg"] < 0.5
                 and abs(out["mp_mean_mm"] - out["mp_expected_mm"]) < 0.02 and out["splashes"] > 0)
    return out
