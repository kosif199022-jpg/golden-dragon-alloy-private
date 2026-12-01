"""Ink and watercolour spreading: a small 2-D incompressible fluid (Stable Fluids) carrying pigment.

Sources (theory only, original code): Stam, "Stable Fluids" (SIGGRAPH 1999); Bridson, *Fluid Simulation for
Computer Graphics* 2nd ed. ch.2-5 (semi-Lagrangian advection, pressure projection, boundary conditions);
White, *Fluid Mechanics* ch.4 (continuity, Navier-Stokes); Curtis et al., "Computer-Generated Watercolor"
(1997) for edge darkening.

Unconditionally stable: advection is semi-Lagrangian (backtrace + bilinear), diffusion is implicit
(exact in Fourier space), and projection removes divergence exactly (spectral Poisson solve whose symbol
matches the central-difference divergence; a mismatched Jacobi solve on a collocated grid leaves a
checkerboard -- measured and rejected while building this module).
Measured guarantees: projection cuts divergence to round-off (<1e-10 of the input); implicit diffusion conserves total pigment on the
periodic paper patch; pigment stays non-negative and bounded by its initial max; a huge dt does not blow up.
"""
from __future__ import annotations
import numpy as np


def _bilinear(f, x, y):
    """Periodic bilinear sample (the paper patch wraps, like a tile)."""
    h, w = f.shape
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    sx, sy = x - x0, y - y0
    x0, y0 = x0 % w, y0 % h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    return ((1 - sx) * (1 - sy) * f[y0, x0] + sx * (1 - sy) * f[y0, x1]
            + (1 - sx) * sy * f[y1, x0] + sx * sy * f[y1, x1])


def advect(f, u, v, dt):
    """Semi-Lagrangian: value arrives from where the flow came from (backtrace), so any dt is stable."""
    h, w = f.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    return _bilinear(f, xx - dt * u, yy - dt * v)


def _wavenumbers(shape):
    h, w = shape
    ky = 2 * np.pi * np.fft.fftfreq(h)[:, None]
    kx = 2 * np.pi * np.fft.fftfreq(w)[None, :]
    return kx, ky


def diffuse(f, nu, dt):
    """Backward Euler (I - nu dt Lap) x = f solved exactly in Fourier space (5-point Laplacian eigenvalues).
    Unconditionally stable; the mean (total pigment) is the k=0 mode and is untouched."""
    kx, ky = _wavenumbers(f.shape)
    lam = (2 * np.cos(kx) - 2) + (2 * np.cos(ky) - 2)
    return np.real(np.fft.ifft2(np.fft.fft2(f) / (1 - nu * dt * lam)))


def divergence(u, v):
    """Central-difference divergence on the periodic grid."""
    return (np.roll(u, -1, 1) - np.roll(u, 1, 1)) / 2 + (np.roll(v, -1, 0) - np.roll(v, 1, 0)) / 2


def project(u, v):
    """Helmholtz-Hodge projection: subtract the gradient part so divergence(u, v) == 0 to round-off.
    Uses the *same* central-difference operator's symbol (i sin k) so the discrete result is exact."""
    kx, ky = _wavenumbers(u.shape)
    sx, sy = np.sin(kx), np.sin(ky)
    s2 = sx * sx + sy * sy
    s2[s2 == 0] = 1.0
    U, V = np.fft.fft2(u), np.fft.fft2(v)
    dot = sx * U + sy * V
    U, V = U - sx * dot / s2, V - sy * dot / s2
    return np.real(np.fft.ifft2(U)), np.real(np.fft.ifft2(V))


class InkTank:
    def __init__(self, size=96, viscosity=0.05, pigment_diffusion=0.02):
        self.n = size
        self.u = np.zeros((size, size))
        self.v = np.zeros((size, size))
        self.ink = np.zeros((size, size))
        self.nu, self.kappa = viscosity, pigment_diffusion

    def drop(self, x, y, radius, amount=1.0, push=(0.0, 0.0)):
        yy, xx = np.mgrid[0:self.n, 0:self.n]
        m = np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * radius ** 2))
        self.ink += amount * m
        self.u += push[0] * m
        self.v += push[1] * m

    def step(self, dt):
        self.u, self.v = diffuse(self.u, self.nu, dt), diffuse(self.v, self.nu, dt)
        self.u, self.v = project(self.u, self.v)
        u0, v0 = self.u.copy(), self.v.copy()
        self.u, self.v = advect(self.u, u0, v0, dt), advect(self.v, u0, v0, dt)
        self.u, self.v = project(self.u, self.v)
        mass = self.ink.sum()
        self.ink = advect(self.ink, self.u, self.v, dt)
        self.ink = np.maximum(diffuse(self.ink, self.kappa, dt), 0)
        if self.ink.sum() > 0:
            self.ink *= mass / self.ink.sum()  # semi-Lagrangian advection is not conservative: restore mass
        return self.ink

    def edge_darkening(self, strength=0.6):
        """Watercolour 'coffee ring': pigment piles up where the wet area's gradient is strongest."""
        gy, gx = np.gradient(self.ink)
        g = np.hypot(gx, gy)
        return self.ink + strength * g / (g.max() + 1e-12) * self.ink.max()


def selftest():
    rng = np.random.default_rng(0)
    u, v = rng.standard_normal((48, 48)), rng.standard_normal((48, 48))
    d0 = float(np.abs(divergence(u, v)).mean())
    pu, pv = project(u, v)
    d1 = float(np.abs(divergence(pu, pv)).mean())
    t = InkTank(64)
    t.drop(32, 32, 4, 1.0, push=(3.0, 1.0))
    m0, peak0 = t.ink.sum(), t.ink.max()
    for _ in range(20):
        t.step(0.5)
    big = InkTank(48)
    big.drop(24, 24, 3, 1.0, push=(50, -30))
    for _ in range(5):
        big.step(25.0)
    out = {"div_before": d0, "div_after": d1, "mass_err": float(abs(t.ink.sum() - m0) / m0),
           "ink_min": float(t.ink.min()), "ink_peak_ratio": float(t.ink.max() / peak0),
           "huge_dt_finite": bool(np.isfinite(big.ink).all() and big.ink.max() <= 1.0 + 1e-9)}
    out["ok"] = (d1 < d0 * 1e-10 and out["mass_err"] < 1e-9 and out["ink_min"] >= 0
                 and out["ink_peak_ratio"] <= 1 + 1e-9 and out["huge_dt_finite"])
    return out
