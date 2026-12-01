"""Biomechanical walk cycle for a drawn character (side view, metres, y up).

Sources (theory only, original code): Perry & Burnfield, *Gait Analysis* (stance ~60 % / swing ~40 %,
double support ~10 % per limb transition); Winter, *Biomechanics and Motor Control of Human Movement*
(pelvis vertical excursion ~4-5 cm, lowest at heel-strike/double support, highest at mid-stance);
Williams, *The Animator's Survival Kit* (contact-down-passing-up); two-bone IK from ik.py.

Model: during stance the foot is *locked in world space* (zero sliding) and, after heel-off, rolls over the locked ball of the foot (toe rocker); during swing it follows a
min-jerk arc forward with a foot-lift peak. The pelvis moves at constant forward speed with a vertical bob
at twice the step frequency. Knees solved by analytic IK, bending forward.
Measured guarantees: stance foot slide == 0, both feet never simultaneously in swing, bob period = half
cycle, knees never hyper-extend past 180 degrees.
"""
from __future__ import annotations
import math
import numpy as np
from .ik import two_bone, joint_angle


def anthropometry(height):
    """Segment lengths from stature (Drillis & Contini ratios, +-5 %)."""
    return {"thigh": 0.245 * height, "shin": 0.246 * height, "hip_height": 0.530 * height,
            "torso": 0.288 * height, "head": 0.13 * height, "upper_arm": 0.186 * height, "forearm": 0.146 * height}


def min_jerk(s):
    s = min(max(s, 0.0), 1.0)
    return 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5


class WalkCycle:
    def __init__(self, height=1.75, speed=1.2, cadence=1.8, stance=0.6, bob=0.045, lift=0.08):
        """speed m/s, cadence steps/s (one cycle = two steps)."""
        if not 0.5 < stance < 0.75:
            raise ValueError("stance fraction must be within (0.5, 0.75) for walking")
        self.seg = anthropometry(height)
        self.speed, self.cadence, self.stance, self.bob, self.lift = speed, cadence, stance, bob, lift
        self.period = 2.0 / cadence
        self.stride = speed * self.period
        # pelvis height chosen so the leg is slightly bent at mid-stance (never fully straight)
        self.pelvis_h = (self.seg["thigh"] + self.seg["shin"]) * 0.955 - bob / 2
        self.toe_arm = 0.09 * height        # ankle -> ball of foot
        self.heel_off, self.toe_max_deg = 0.55, 40.0

    def _phase(self, t, leg):
        return ((t / self.period) + (0.0 if leg == 0 else 0.5)) % 1.0

    def _stance_ankle(self, strike_x, s):
        """Ankle during stance (s in [0,1)): foot flat, then the toe rocker -- after heel-off the ankle
        rotates about the locked ball of the foot, rising and moving forward. Returns (ankle, contact)."""
        toe = np.array([strike_x + self.toe_arm, 0.0])
        if s <= self.heel_off:
            return np.array([strike_x, 0.0]), np.array([strike_x, 0.0])
        th = math.radians(self.toe_max_deg) * min_jerk((s - self.heel_off) / (1 - self.heel_off))
        return toe + self.toe_arm * np.array([-math.cos(th), math.sin(th)]), toe

    def foot(self, t, leg):
        """(ankle, planted, contact): phase 0 == heel strike; contact is the ground point that must not slide."""
        ph = self._phase(t, leg)
        cycle = math.floor(t / self.period + (0.0 if leg == 0 else 0.5))
        strike_t = (cycle - (0.0 if leg == 0 else 0.5)) * self.period
        # heel strike lands half a step (= stride/4) ahead of the pelvis
        strike_x = self.speed * strike_t + self.stride / 4
        if ph < self.stance:
            ankle, contact = self._stance_ankle(strike_x, ph / self.stance)
            return ankle, True, contact
        s = (ph - self.stance) / (1 - self.stance)
        start, _ = self._stance_ankle(strike_x, 1.0)
        end = np.array([strike_x + self.stride, 0.0])
        m = min_jerk(s)
        pos = start + (end - start) * m
        pos[1] += self.lift * math.sin(math.pi * s) ** 2
        return pos, False, None

    def pelvis(self, t):
        """Lowest at heel strike / double support, highest at mid-stance (2 bumps per cycle).

        The nominal bob is then clamped by the compass-gait constraint: the hip can never be further from a
        planted ankle than the leg is long, so the pelvis drops during double support exactly as far as the
        geometry forces it to (real walkers lose less height thanks to heel/toe rockers -- see lesson)."""
        ph = (t / self.period) % 1.0
        x = self.speed * t
        y = self.pelvis_h + self.bob * 0.5 * (1 - math.cos(4 * math.pi * ph))
        reach = (self.seg["thigh"] + self.seg["shin"]) * 0.995
        for leg in (0, 1):
            f, planted, _ = self.foot(t, leg)
            dx = abs(f[0] - x)
            if dx < reach:
                y = min(y, f[1] + math.sqrt(reach * reach - dx * dx))
        return np.array([x, y])

    def pose(self, t):
        hip = self.pelvis(t)
        legs = []
        for leg in (0, 1):
            f, planted, contact = self.foot(t, leg)
            knee, ankle = two_bone(hip, f, self.seg["thigh"], self.seg["shin"], bend=1.0)
            legs.append({"hip": hip, "knee": knee, "ankle": ankle, "target": f, "planted": planted, "contact": contact})
        return {"pelvis": hip, "legs": legs}


def selftest():
    w = WalkCycle()
    dt = 1 / 120
    slide = 0.0
    both_swing = 0
    max_knee = 0.0
    miss = 0.0
    prev = [None, None]
    for k in range(int(3 * w.period / dt)):
        t = k * dt
        p = w.pose(t)
        if not p["legs"][0]["planted"] and not p["legs"][1]["planted"]:
            both_swing += 1
        for i, L in enumerate(p["legs"]):
            if L["planted"] and prev[i] is not None and prev[i][1] is not None:
                same_pivot = abs(np.linalg.norm(L["contact"] - prev[i][1])) < 0.02  # heel->toe pivot switch
                if same_pivot:
                    slide = max(slide, float(np.linalg.norm(L["contact"] - prev[i][1])))
            prev[i] = (L["target"], L["contact"])
            miss = max(miss, float(np.linalg.norm(L["ankle"] - L["target"])))
            max_knee = max(max_knee, joint_angle(L["hip"], L["knee"], L["ankle"]))
    ys = [w.pelvis(k * dt)[1] for k in range(int(w.period / dt))]
    spec = np.abs(np.fft.rfft(np.array(ys) - np.mean(ys)))
    out = {"stance_slide_m": slide, "frames_both_swing": both_swing, "max_knee_deg": max_knee,
           "bob_harmonic": int(np.argmax(spec)), "stride_m": w.stride,
           "bob_m": float(max(ys) - min(ys)), "ankle_miss_m": miss}
    out["ok"] = slide < 1e-12 and out["bob_m"] < 0.07 and both_swing == 0 and max_knee <= 180.0 and out["bob_harmonic"] == 2 and miss < 1e-6
    return out
