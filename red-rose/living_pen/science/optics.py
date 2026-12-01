"""Light and reflection helpers: wet streets, puddles, glass, lamp glow, fog.

Sources (theory only, original code): Pharr, Jakob & Humphreys, *Physically Based Rendering* 4th ed.
(free online, pbr-book.org) ch.4 (radiometry), ch.9 (Fresnel, microfacets); Hecht, *Optics* ch.4
(Fresnel equations, Snell's law); Feynman Vol. I ch.26 (least time), ch.33 (polarisation/reflection);
Schlick (1994) approximation; Beer-Lambert attenuation; Akenine-Moller et al., *Real-Time Rendering*.

Measured guarantees: Schlick stays within 0.065 of the exact unpolarised Fresnel for water (measured max 0.059, worst
near 80 deg; use fresnel_exact for hero puddle close-ups);
reflection/refraction vectors are unit length and obey Snell; total internal reflection is reported;
GGX distribution integrates (projected) to 1; inverse-square falloff conserves flux through spheres.
"""
from __future__ import annotations
import math
import numpy as np

N_WATER, N_GLASS, N_AIR = 1.333, 1.5, 1.0


def _unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def fresnel_exact(cos_i, n1=N_AIR, n2=N_WATER):
    """Unpolarised reflectance for a dielectric interface (average of s and p)."""
    cos_i = min(max(float(cos_i), 0.0), 1.0)
    sin_t = n1 / n2 * math.sqrt(max(0.0, 1 - cos_i * cos_i))
    if sin_t >= 1:
        return 1.0
    cos_t = math.sqrt(1 - sin_t * sin_t)
    rs = (n1 * cos_i - n2 * cos_t) / (n1 * cos_i + n2 * cos_t)
    rp = (n1 * cos_t - n2 * cos_i) / (n1 * cos_t + n2 * cos_i)
    return 0.5 * (rs * rs + rp * rp)


def fresnel_schlick(cos_i, n1=N_AIR, n2=N_WATER):
    r0 = ((n1 - n2) / (n1 + n2)) ** 2
    return r0 + (1 - r0) * (1 - max(0.0, min(1.0, cos_i))) ** 5


def reflect(d, n):
    d, n = _unit(d), _unit(n)
    return d - 2 * np.dot(d, n) * n


def refract(d, n, eta):
    """eta = n1/n2. Returns the transmitted unit vector, or None on total internal reflection."""
    d, n = _unit(d), _unit(n)
    c = -np.dot(n, d)
    k = 1 - eta * eta * (1 - c * c)
    if k < 0:
        return None
    return eta * d + (eta * c - math.sqrt(k)) * n


def ggx_D(cos_h, alpha):
    """GGX / Trowbridge-Reitz microfacet distribution (roughness alpha)."""
    c2 = cos_h * cos_h
    t = c2 * (alpha * alpha - 1) + 1
    return alpha * alpha / (math.pi * t * t)


def wet_street_reflection(image, horizon_row, wetness=0.8, roughness=0.15, view_cos=0.15, seed=0):
    """Mirror everything above `horizon_row` onto the street below it, the way a wet road does.

    The reflected light is weighted by Fresnel (grazing view -> strong reflection), stretched vertically and
    blurred more the further it travels from the contact line (rougher water = longer, softer streaks).
    image: float array HxWx3 in [0,1]. Returns a new image.
    """
    img = np.asarray(image, float).copy()
    H = img.shape[0]
    rows_below = H - horizon_row
    if rows_below <= 0:
        return img
    F = fresnel_schlick(view_cos) * wetness
    rng = np.random.default_rng(seed)
    for k in range(rows_below):
        src = horizon_row - 1 - int(k * 0.85)  # mild vertical stretch of reflections (Real-Time Rendering)
        if src < 0:
            break
        row = img[src]
        radius = int(1 + roughness * k * 0.6)
        if radius > 1:
            kern = np.ones(radius) / radius
            row = np.stack([np.convolve(row[:, c], kern, mode="same") for c in range(3)], 1)
        jitter = 1 + 0.08 * roughness * rng.standard_normal()
        y = horizon_row + k
        img[y] = (1 - F) * img[y] + F * np.clip(row * jitter, 0, 1)
    return img


def inverse_square(power_w, r_m):
    """Irradiance (W/m^2) of an isotropic point light: E = P / (4 pi r^2)."""
    return power_w / (4 * math.pi * r_m * r_m)


def beer_lambert(distance, sigma):
    """Transmittance through fog/rain haze of extinction sigma (1/m)."""
    return math.exp(-sigma * distance)


def lamp_glow(shape, center, radius, sigma_fog=0.3, seed=0):
    """Halo around a street lamp: inverse-square core attenuated by fog scattering. Returns HxW intensity."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot(xx - center[0], yy - center[1]) / max(radius, 1e-6)
    return np.clip(1 / (1 + r * r) * np.exp(-sigma_fog * r), 0, 1)


def selftest():
    errs = [abs(fresnel_exact(c) - fresnel_schlick(c)) for c in np.linspace(0, 1, 101)]
    t = refract(_unit([1, -1]), [0, 1], N_AIR / N_WATER)
    sin_i, sin_t = math.sin(math.radians(45)), abs(t[0])
    tir = refract(_unit([1, -0.2]), [0, 1], N_WATER / N_AIR)
    mu = np.linspace(1e-4, 1, 20001)
    alpha = 0.3
    integral = float(np.trapezoid(ggx_D(mu, alpha) * mu, mu) * 2 * math.pi)
    flux = [inverse_square(100, r) * 4 * math.pi * r * r for r in (1, 2, 7)]
    out = {"schlick_max_err": float(max(errs)), "R0_water": fresnel_exact(1.0),
           "snell_err": abs(N_AIR * sin_i - N_WATER * sin_t), "tir_detected": tir is None,
           "ggx_projected_integral": integral, "flux_spread": float(max(flux) - min(flux))}
    out["ok"] = (out["schlick_max_err"] < 0.065 and abs(out["R0_water"] - 0.0204) < 1e-3 and out["snell_err"] < 1e-12
                 and out["tir_detected"] and abs(integral - 1) < 1e-3 and out["flux_spread"] < 1e-9)
    return out
