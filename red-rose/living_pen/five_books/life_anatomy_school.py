"""Scientific Life Anatomy & Biomechanics School V76 (Book 5: Gottfried Bammes).

V76 Deep Additions from *Complete Guide to Life Drawing*:
- ``shoulder_girdle_kinematics`` (pp. 136-140): Coupled clavicle elevation and
  scapula upward rotation as a function of arm abduction angle (0..180 deg).
- ``bammes_geometric_blocks`` (p. 18): Breaks the figure into stereometric
  3D primitives (head ovoid, ribcage egg, pelvis trapezoid, knee cuboid, foot wedge).
- ``bammes_profile_canon`` (p. 30): Side-view physiological S-curve alignment
  (ear -> shoulder -> hip -> ankle plumb line) + 2/3 cranium / 1/4 facial skull.
- ``bammes_movement_library`` (pp. 72-86): Expressive biomechanics presets for
  sitting_lean, reclining_rest, running_sprint, and carrying_weight.
"""

from __future__ import annotations

import math
from typing import Any

from .core_compat import centripetal_catmull_rom, clamp, compile_plan_compat, number

AGE_CANONS: dict[str, dict[str, float]] = {
    "infant_4y": {"heads": 5.5, "shoulder_h": 1.35, "pelvis_h": 1.15, "pubic_at_h": 2.95, "knee_at_h": 4.25, "arm_h": 2.4},
    "child_10y": {"heads": 6.5, "shoulder_h": 1.55, "pelvis_h": 1.25, "pubic_at_h": 3.40, "knee_at_h": 4.95, "arm_h": 2.85},
    "youth_12y": {"heads": 7.0, "shoulder_h": 1.65, "pelvis_h": 1.35, "pubic_at_h": 3.60, "knee_at_h": 5.30, "arm_h": 3.10},
    "adult_male": {"heads": 8.0, "shoulder_h": 2.00, "pelvis_h": 1.45, "pubic_at_h": 4.00, "knee_at_h": 6.00, "arm_h": 3.50},
    "adult_female": {"heads": 8.0, "shoulder_h": 1.55, "pelvis_h": 1.60, "pubic_at_h": 4.00, "knee_at_h": 6.00, "arm_h": 3.40},
}

MOVEMENT_PRESETS: dict[str, dict[str, Any]] = {
    "sitting_lean": {"torso_lean_deg": 18.0, "hip_flex_deg": 92.0, "knee_flex_deg": 88.0, "cog_zone": "ischial_tuberosity"},
    "reclining_rest": {"torso_lean_deg": 72.0, "hip_flex_deg": 24.0, "knee_flex_deg": 35.0, "cog_zone": "distributed_back_pelvis"},
    "running_sprint": {"torso_lean_deg": 28.0, "hip_flex_deg": 55.0, "knee_flex_deg": 70.0, "cog_zone": "ahead_of_front_toe"},
    "carrying_weight": {"torso_lean_deg": -14.0, "hip_flex_deg": 8.0, "knee_flex_deg": 12.0, "cog_zone": "counterbalanced_midline"},
}


def proportion_canon(profile: str = "adult_male", height_px: float = 480.0) -> dict[str, Any]:
    if profile not in AGE_CANONS:
        raise ValueError(f"Unknown canon {profile!r}; expected one of {tuple(AGE_CANONS)}")
    cfg = AGE_CANONS[profile]
    h_px = clamp(number(height_px, "height_px"), 120.0, 1800.0)
    unit = h_px / cfg["heads"]
    return {
        "profile": profile,
        "heads": cfg["heads"],
        "head_unit_px": round(unit, 2),
        "landmarks_y_px": {
            "crown": 0.0,
            "eye_axis": round(unit * 0.50, 2),
            "chin": round(unit * 1.00, 2),
            "shoulder_line": round(unit * 1.33, 2),
            "navel": round(unit * (cfg["pubic_at_h"] - 1.0), 2),
            "pubic_midpoint": round(unit * cfg["pubic_at_h"], 2),
            "knee_lower_edge": round(unit * cfg["knee_at_h"], 2),
            "soles": round(h_px, 2),
        },
        "widths_px": {
            "shoulders": round(unit * cfg["shoulder_h"], 2),
            "pelvis": round(unit * cfg["pelvis_h"], 2),
            "arm_length": round(unit * cfg["arm_h"], 2),
        },
    }


def shoulder_girdle_kinematics(arm_abduction_deg: float) -> dict[str, Any]:
    """Bammes scapulohumeral rhythm (pp. 136-140): ~2:1 glenohumeral to scapular motion.

    Raising the arm past 30 deg progressively elevates the clavicle and rotates
    the scapula upward so shoulder silhouettes rise naturally.
    """
    abd = clamp(number(arm_abduction_deg, "arm_abduction_deg"), 0.0, 180.0)
    if abd <= 30.0:
        clavicle_elev = abd * 0.10
        scapula_rot = abd * 0.08
    else:
        clavicle_elev = 3.0 + (abd - 30.0) * 0.22
        scapula_rot = 2.4 + (abd - 30.0) * 0.36
    return {
        "arm_abduction_deg": round(abd, 2),
        "clavicle_elevation_deg": round(clamp(clavicle_elev, 0.0, 36.0), 2),
        "scapula_upward_rotation_deg": round(clamp(scapula_rot, 0.0, 60.0), 2),
        "deltoid_compression": round(clamp(abd / 180.0, 0.0, 1.0), 3),
    }


def bammes_profile_canon(width: int = 384, height: int = 512) -> dict[str, Any]:
    """Side-view S-curve posture alignment & 2/3 cranium + 1/4 facial skull canon (p. 30)."""
    cx = width * 0.5
    y0, h_fig = height * 0.08, height * 0.84
    u = h_fig / 8.0
    # Physiological spinal S-curve offsets around vertical plumb line
    plumb = [[cx, y0, 0.6], [cx, y0 + h_fig, 0.6]]
    s_spine = [
        [cx + u * 0.06, y0 + u * 0.55, 0.8],   # ear/atlas
        [cx - u * 0.08, y0 + u * 1.45, 0.9],   # thoracic upper curve
        [cx + u * 0.14, y0 + u * 2.95, 0.95],  # lumbar lordosis
        [cx - u * 0.10, y0 + u * 4.00, 1.0],   # sacrum/pelvis
        [cx + u * 0.05, y0 + u * 6.00, 0.9],   # knee
        [cx, y0 + h_fig, 0.9],                 # ankle plumb
    ]
    # Cranium circle (2/3 H) + Facial skull circle centered at lower 1/4
    r_cr = u * 0.36
    cranium = [[cx - u * 0.06 + r_cr * math.cos(2 * math.pi * i / 24), y0 + u * 0.38 + r_cr * math.sin(2 * math.pi * i / 24), 0.75] for i in range(25)]
    r_fc = u * 0.24
    facial = [[cx + u * 0.16 + r_fc * math.cos(2 * math.pi * i / 20), y0 + u * 0.72 + r_fc * math.sin(2 * math.pi * i / 20), 0.75] for i in range(21)]

    strokes = [
        {"stage": 1, "width": 1.1, "color": (190, 72, 72, 155), "media": "col_erase_clay", "points": plumb},
        {"stage": 2, "width": 1.8, "color": (72, 104, 152, 195), "media": "col_erase_clay", "points": cranium},
        {"stage": 2, "width": 1.6, "color": (72, 104, 152, 185), "media": "col_erase_clay", "points": facial},
        {"stage": 4, "width": 3.0, "color": (24, 24, 28, 245), "media": "ebony_pencil", "points": centripetal_catmull_rom(s_spine, 6)},
    ]
    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "life_anatomy_school", "topic": "bammes_profile_canon", "head_unit_px": round(u, 2)},
    )


def bammes_geometric_blocks(profile: str = "adult_male", width: int = 384, height: int = 512) -> dict[str, Any]:
    """Bammes geometric block decomposition (p. 18): trapezoid torso, pelvis wedge, knee cuboid."""
    canon = proportion_canon(profile, height_px=height * 0.84)
    lm = canon["landmarks_y_px"]
    w_sh = canon["widths_px"]["shoulders"]
    w_pv = canon["widths_px"]["pelvis"]
    u = canon["head_unit_px"]
    y0, cx = height * 0.08, width * 0.5

    # Ribcage trapezoid block
    rib = [
        [cx - w_sh * 0.5, y0 + lm["shoulder_line"], 0.85],
        [cx + w_sh * 0.5, y0 + lm["shoulder_line"], 0.85],
        [cx + w_pv * 0.36, y0 + lm["navel"], 0.85],
        [cx - w_pv * 0.36, y0 + lm["navel"], 0.85],
        [cx - w_sh * 0.5, y0 + lm["shoulder_line"], 0.85],
    ]
    # Pelvis wedge block
    pel = [
        [cx - w_pv * 0.48, y0 + lm["navel"] + u * 0.25, 0.85],
        [cx + w_pv * 0.48, y0 + lm["navel"] + u * 0.25, 0.85],
        [cx + w_pv * 0.28, y0 + lm["pubic_midpoint"] + u * 0.15, 0.85],
        [cx - w_pv * 0.28, y0 + lm["pubic_midpoint"] + u * 0.15, 0.85],
        [cx - w_pv * 0.48, y0 + lm["navel"] + u * 0.25, 0.85],
    ]
    fills = [
        {"stage": 2, "color": (124, 152, 192, 65), "polygon": [p[:2] for p in rib[:-1]]},
        {"stage": 2, "color": (192, 134, 114, 65), "polygon": [p[:2] for p in pel[:-1]]},
    ]
    strokes = [
        {"stage": 3, "width": 2.2, "color": (42, 62, 96, 235), "media": "verithin_hard", "points": rib},
        {"stage": 3, "width": 2.2, "color": (124, 52, 42, 235), "media": "verithin_hard", "points": pel},
    ]
    return compile_plan_compat(
        width=width,
        height=height,
        fills=fills,
        strokes=strokes,
        metadata={"school": "life_anatomy_school", "topic": "bammes_geometric_blocks", "profile": profile},
    )


def bammes_movement_preset(name: str) -> dict[str, Any]:
    if name not in MOVEMENT_PRESETS:
        raise ValueError(f"Unknown movement preset {name!r}; expected one of {tuple(MOVEMENT_PRESETS)}")
    return {"preset": name, **MOVEMENT_PRESETS[name]}


def contrapposto_rig(
    *,
    support_leg: str = "right",
    weight_shift: float = 0.78,
    profile: str = "adult_male",
    arm_abduction_deg: float = 18.0,
    width: int = 384,
    height: int = 512,
) -> tuple[dict[str, Any], dict[str, Any]]:
    sign = 1.0 if support_leg == "right" else -1.0
    w_shift = clamp(number(weight_shift, "weight_shift"), 0.0, 1.0)
    canon = proportion_canon(profile, height_px=height * 0.84)
    girdle = shoulder_girdle_kinematics(arm_abduction_deg)
    lm = canon["landmarks_y_px"]
    y0, cx = height * 0.08, width * 0.5

    pelvis_w = canon["widths_px"]["pelvis"]
    shoulder_w = canon["widths_px"]["shoulders"]
    s2_x = cx + sign * pelvis_w * 0.42 * w_shift

    pelvis_tilt_deg = -sign * 10.5 * w_shift
    shoulder_tilt_deg = sign * (8.5 * w_shift + girdle["clavicle_elevation_deg"] * 0.15)
    pt, st = math.radians(pelvis_tilt_deg), math.radians(shoulder_tilt_deg)

    pelvis_y = y0 + lm["pubic_midpoint"] - canon["head_unit_px"] * 0.35
    shoulder_y = y0 + lm["shoulder_line"]

    pelvis_c = [s2_x, pelvis_y]
    navel_c = [cx + sign * pelvis_w * 0.18 * w_shift, y0 + lm["navel"]]
    sternum_c = [cx - sign * pelvis_w * 0.08 * w_shift, shoulder_y + 10.0]
    head_c = [s2_x - sign * pelvis_w * 0.06 * w_shift, y0 + lm["eye_axis"]]

    l_hip = [pelvis_c[0] - 0.5 * pelvis_w * math.cos(pt), pelvis_c[1] - 0.5 * pelvis_w * math.sin(pt)]
    r_hip = [pelvis_c[0] + 0.5 * pelvis_w * math.cos(pt), pelvis_c[1] + 0.5 * pelvis_w * math.sin(pt)]
    l_sh = [sternum_c[0] - 0.5 * shoulder_w * math.cos(st), shoulder_y - 0.5 * shoulder_w * math.sin(st)]
    r_sh = [sternum_c[0] + 0.5 * shoulder_w * math.cos(st), shoulder_y + 0.5 * shoulder_w * math.sin(st)]

    sole_y, knee_y = y0 + lm["soles"], y0 + lm["knee_lower_edge"]
    if support_leg == "right":
        r_knee, r_foot = [s2_x + 4.0, knee_y], [s2_x, sole_y]
        l_knee, l_foot = [l_hip[0] - 10.0 * w_shift, knee_y + 8.0 * w_shift], [l_hip[0] - 18.0 * w_shift, sole_y - 4.0 * w_shift]
    else:
        l_knee, l_foot = [s2_x - 4.0, knee_y], [s2_x, sole_y]
        r_knee, r_foot = [r_hip[0] + 10.0 * w_shift, knee_y + 8.0 * w_shift], [r_hip[0] + 18.0 * w_shift, sole_y - 4.0 * w_shift]

    def oval_pts(c_xy: list[float], rx: float, ry: float, tilt_rad: float, n: int = 24) -> list[list[float]]:
        return [
            [c_xy[0] + rx * math.cos(2 * math.pi * i / n) * math.cos(tilt_rad) - ry * math.sin(2 * math.pi * i / n) * math.sin(tilt_rad),
             c_xy[1] + rx * math.cos(2 * math.pi * i / n) * math.sin(tilt_rad) + ry * math.sin(2 * math.pi * i / n) * math.cos(tilt_rad), 0.75]
            for i in range(n + 1)
        ]

    strokes = [
        {"stage": 1, "width": 1.2, "color": (190, 72, 72, 165), "media": "col_erase_clay", "points": [[s2_x, y0, 0.7], [s2_x, sole_y + 8, 0.7]]},
        {"stage": 2, "width": 1.8, "color": (78, 108, 152, 190), "media": "col_erase_clay", "points": oval_pts([sternum_c[0], (shoulder_y + navel_c[1]) * 0.5], shoulder_w * 0.38, canon["head_unit_px"] * 0.85, st)},
        {"stage": 2, "width": 1.8, "color": (78, 108, 152, 190), "media": "col_erase_clay", "points": oval_pts(pelvis_c, pelvis_w * 0.52, canon["head_unit_px"] * 0.52, pt)},
        {"stage": 2, "width": 1.8, "color": (78, 108, 152, 200), "media": "col_erase_clay", "points": oval_pts(head_c, canon["head_unit_px"] * 0.36, canon["head_unit_px"] * 0.50, st * 0.5)},
        {"stage": 3, "width": 2.4, "color": (184, 84, 54, 220), "media": "prismacolor_wax", "points": [[l_sh[0], l_sh[1], 0.9], [r_sh[0], r_sh[1], 0.9]]},
        {"stage": 3, "width": 2.4, "color": (184, 84, 54, 220), "media": "prismacolor_wax", "points": [[l_hip[0], l_hip[1], 0.9], [r_hip[0], r_hip[1], 0.9]]},
        {"stage": 4, "width": 2.8, "color": (28, 26, 28, 240), "media": "graphite_2b", "points": centripetal_catmull_rom([[head_c[0], head_c[1], 0.8], [sternum_c[0], sternum_c[1], 1.0], [navel_c[0], navel_c[1], 1.0], [pelvis_c[0], pelvis_c[1], 1.0]], 6)},
        {"stage": 4, "width": 3.0, "color": (24, 24, 28, 245), "media": "ebony_pencil", "points": [[r_hip[0], r_hip[1], 1.0], [r_knee[0], r_knee[1], 0.9], [r_foot[0], r_foot[1], 0.85]]},
        {"stage": 4, "width": 2.6, "color": (56, 56, 62, 220), "media": "graphite_2b", "points": [[l_hip[0], l_hip[1], 0.85], [l_knee[0], l_knee[1], 0.8], [l_foot[0], l_foot[1], 0.75]]},
    ]

    rig_data = {
        "school": "life_anatomy_school",
        "profile": profile,
        "support_leg": support_leg,
        "weight_shift": w_shift,
        "plumb_line_s2_x": round(s2_x, 2),
        "pelvis_tilt_deg": round(pelvis_tilt_deg, 2),
        "shoulder_tilt_deg": round(shoulder_tilt_deg, 2),
        "shoulder_girdle": girdle,
        "abdominal_tissue": {"compressed": support_leg, "extended": "left" if support_leg == "right" else "right"},
        "bones": {
            "head": head_c, "sternum": sternum_c, "navel": navel_c, "pelvis": pelvis_c,
            "l_shoulder": l_sh, "r_shoulder": r_sh, "l_hip": l_hip, "r_hip": r_hip,
            "l_knee": l_knee, "r_knee": r_knee, "l_foot": l_foot, "r_foot": r_foot,
        },
    }
    return rig_data, compile_plan_compat(width=width, height=height, strokes=strokes, metadata=rig_data)


def locomotion_phase(phase_t: float) -> dict[str, Any]:
    t = float(phase_t) % 1.0
    angle = 2.0 * math.pi * t
    return {
        "phase_t": round(t, 4),
        "stage": "contact" if t < 0.25 else ("down_absorption" if t < 0.50 else ("passing_balance" if t < 0.75 else "high_point_pushoff")),
        "cog_forward_lead": round(0.14 + 0.08 * math.sin(angle * 2.0), 4),
        "pelvis_vertical_bob": round(-0.04 * abs(math.sin(angle)), 4),
        "right_foot_stride_x": round(0.24 * math.sin(angle), 4),
        "left_foot_stride_x": round(-0.24 * math.sin(angle), 4),
        "right_arm_swing_x": round(-0.20 * math.sin(angle), 4),
        "left_arm_swing_x": round(0.20 * math.sin(angle), 4),
    }


def joint_architecture_plan(joint: str = "forearm_pronation", width: int = 384, height: int = 384) -> dict[str, Any]:
    cx, cy = width * 0.5, height * 0.5
    strokes: list[dict[str, Any]] = []
    if joint == "forearm_pronation":
        strokes.append({"stage": 2, "width": 3.0, "color": (72, 104, 152, 220), "media": "col_erase_clay", "points": [[cx - 28, cy - 110, 0.9], [cx - 24, cy + 110, 0.85]]})
        strokes.append({"stage": 3, "width": 3.0, "color": (182, 78, 62, 225), "media": "prismacolor_wax", "points": [[cx + 26, cy - 110, 0.9], [cx + 2, cy, 0.95], [cx - 34, cy + 110, 0.85]]})
    elif joint == "foot_arch":
        heel, arch_peak, ball, ankle = [cx - 110, cy + 50, 1.0], [cx - 10, cy - 15, 0.9], [cx + 95, cy + 50, 1.0], [cx - 70, cy - 65, 0.9]
        strokes.append({"stage": 2, "width": 2.4, "color": (78, 108, 152, 200), "media": "col_erase_clay", "points": [heel, ankle, ball, heel]})
        strokes.append({"stage": 4, "width": 3.2, "color": (28, 26, 28, 240), "media": "ebony_pencil", "points": centripetal_catmull_rom([heel, arch_peak, ball], 8)})
    elif joint == "hand_fan":
        wrist = [cx, cy + 100, 1.0]
        for deg in (-32, -16, 0, 16, 36):
            rad = math.radians(deg - 90)
            length = 145 if deg == 0 else (130 if abs(deg) == 16 else 102)
            strokes.append({"stage": 3, "width": 2.2, "color": (38, 36, 40, 230), "media": "graphite_2b", "points": [wrist, [cx + length * math.cos(rad), cy + 100 + length * math.sin(rad), 0.7]]})
    else:
        raise ValueError(f"Unknown joint {joint!r}")
    return compile_plan_compat(width=width, height=height, strokes=strokes, metadata={"school": "life_anatomy_school", "joint": joint})
