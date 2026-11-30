"""Stable time integrators for the Living Pen (numerical analysis lessons).

Sources (theory only, original code): Feynman Lectures Vol. I ch.9 (stepping Newton's law by hand);
House & Keyser, *Foundations of Physically Based Modeling and Animation* ch.7 (explicit vs symplectic
schemes, stability); Numerical Recipes ch.17 (RK4); Verlet (1967).

Every integrator steps a state (x, v) under an acceleration a(x, v, t). The guarantees the tests measure:
- explicit Euler on an undamped oscillator *gains* energy every step (factor 1 + (w dt)^2) -> never for hair;
- symplectic Euler and velocity Verlet keep energy bounded (no drift) while w*dt < 2;
- RK4 is 4th-order accurate (error ratio ~16 when dt halves).
"""
from __future__ import annotations
import numpy as np


def explicit_euler(x, v, a, dt, t=0.0):
    acc = a(x, v, t)
    return x + dt * v, v + dt * acc


def symplectic_euler(x, v, a, dt, t=0.0):
    """Semi-implicit Euler: update v first, then x with the new v. First order, but energy stays bounded."""
    v = v + dt * a(x, v, t)
    return x + dt * v, v


def velocity_verlet(x, v, a, dt, t=0.0):
    """Second-order, time-reversible, symplectic for position-only forces."""
    a0 = a(x, v, t)
    x1 = x + dt * v + 0.5 * dt * dt * a0
    a1 = a(x1, v, t + dt)
    return x1, v + 0.5 * dt * (a0 + a1)


def rk4(x, v, a, dt, t=0.0):
    k1x, k1v = v, a(x, v, t)
    k2x, k2v = v + 0.5 * dt * k1v, a(x + 0.5 * dt * k1x, v + 0.5 * dt * k1v, t + 0.5 * dt)
    k3x, k3v = v + 0.5 * dt * k2v, a(x + 0.5 * dt * k2x, v + 0.5 * dt * k2v, t + 0.5 * dt)
    k4x, k4v = v + dt * k3v, a(x + dt * k3x, v + dt * k3v, t + dt)
    return (x + dt / 6 * (k1x + 2 * k2x + 2 * k3x + k4x),
            v + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v))


SCHEMES = {"explicit_euler": explicit_euler, "symplectic_euler": symplectic_euler,
           "velocity_verlet": velocity_verlet, "rk4": rk4}


def simulate(scheme, x0, v0, a, dt, steps):
    """Run `steps` steps; returns arrays xs, vs of shape (steps+1, ...)."""
    step = SCHEMES[scheme] if isinstance(scheme, str) else scheme
    x, v = np.asarray(x0, float), np.asarray(v0, float)
    xs, vs = [x], [v]
    for i in range(steps):
        x, v = step(x, v, a, dt, i * dt)
        xs.append(x)
        vs.append(v)
    return np.array(xs), np.array(vs)


def stable_dt(omega, safety=0.5):
    """Largest safe step for symplectic/Verlet on a spring of angular frequency omega: dt < 2/omega."""
    if omega <= 0:
        raise ValueError("omega must be positive")
    return safety * 2.0 / omega


def critically_damped_follow(current, velocity, target, half_life, dt):
    """Exact (closed-form) critically damped spring toward `target` -- unconditionally stable for any dt.

    Used for follow-through/overlap (scarf tip, hat brim, camera lag). half_life is the time to close half
    the gap. Source: solution of x'' + 2w x' + w^2 x = w^2 target with zeta = 1 (Taylor, Classical Mechanics ch.5).
    """
    if half_life <= 0:
        return np.asarray(target, float), np.zeros_like(np.asarray(velocity, float))
    w = 1.6783469900166605 / half_life  # solves (1 + w t) e^{-w t} = 1/2 at t = half_life
    x0 = np.asarray(current, float) - np.asarray(target, float)
    v0 = np.asarray(velocity, float)
    j = v0 + w * x0
    e = np.exp(-w * dt)
    x = (x0 + j * dt) * e
    v = (v0 - w * j * dt) * e
    return x + np.asarray(target, float), v


def oscillator_energy(x, v, omega):
    return 0.5 * np.sum(np.asarray(v) ** 2, axis=-1) + 0.5 * omega ** 2 * np.sum(np.asarray(x) ** 2, axis=-1)


def selftest():
    w = 2 * np.pi
    a = lambda x, v, t: -w * w * x
    out = {}
    for name in SCHEMES:
        xs, vs = simulate(name, [1.0], [0.0], a, 0.01, 1000)
        e = oscillator_energy(xs, vs, w)
        out[name + "_energy_drift"] = float(e[-1] / e[0] - 1)
    errs = []
    for dt in (0.02, 0.01):
        xs, _ = simulate("rk4", [1.0], [0.0], a, dt, int(round(0.3 / dt)))
        errs.append(abs(xs[-1, 0] - np.cos(w * 0.3)))
    out["rk4_order"] = float(np.log2(errs[0] / errs[1]))
    out["ok"] = (out["explicit_euler_energy_drift"] > 0.1 and abs(out["symplectic_euler_energy_drift"]) < 0.05
                 and abs(out["velocity_verlet_energy_drift"]) < 1e-3 and abs(out["rk4_order"] - 4) < 0.3)
    return out
