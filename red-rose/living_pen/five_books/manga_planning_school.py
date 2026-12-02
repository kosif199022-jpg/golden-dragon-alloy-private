"""Manga Planning, Expressions, Perspective Box & Speed-Lines School V76 (Book 2).

V76 Deep Additions from *Sketching Manga-Style Vol. 1*:
- ``FacialExpressionRig`` (Ch. 2, pp. 41-42): Muscle-driven manga facial
  expressions (frontalis, corrugator, orbicularis, zygomaticus, jaw) across 7
  emotions: neutral, joy, anger, sadness, surprise, smirk, determination.
- ``PerspectiveBoxFigure`` (Ch. 4, pp. 144-149): "Imagining a Box" — projects
  a 3D bounding box (front, side, top/bottom planes) in perspective so figures
  remain grounded and foreshortened.
- ``build_character_archetype`` (Ch. 4, pp. 130-139): Parametric silhouette
  builders for all 5 builds (thin_trim, powerful_muscular, grotesque_muscular,
  slender_female, super_deformed_chibi).
- ``action_speed_lines`` (Ch. 1 p. 6 & Ch. 4 p. 158): Radial focus lines
  (shuchu-sen) and directional motion lines (koka-sen).
"""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np

from .core_compat import centripetal_catmull_rom, clamp, compile_plan_compat, number

JAW_TYPES = ("oval", "rectangular", "triangular", "trapezoidal", "home_base")

MANGA_RATIOS: dict[str, dict[str, float]] = {
    "attractive_male": {"heads": 8.0, "shoulder_w": 2.0, "hip_w": 1.35, "eye_scale": 0.95},
    "attractive_female": {"heads": 7.5, "shoulder_w": 1.55, "hip_w": 1.45, "eye_scale": 1.15},
    "realistic": {"heads": 5.8, "shoulder_w": 1.75, "hip_w": 1.40, "eye_scale": 0.85},
    "shonen": {"heads": 4.5, "shoulder_w": 1.45, "hip_w": 1.15, "eye_scale": 1.35},
    "chibi": {"heads": 2.5, "shoulder_w": 1.05, "hip_w": 1.00, "eye_scale": 1.75},
}

ARCHETYPES: dict[str, dict[str, float]] = {
    "thin_trim": {"heads": 7.8, "shoulder_w": 1.65, "waist_w": 0.92, "limb_bulk": 0.72},
    "powerful_muscular": {"heads": 8.2, "shoulder_w": 2.35, "waist_w": 1.35, "limb_bulk": 1.35},
    "grotesque_muscular": {"heads": 8.5, "shoulder_w": 2.85, "waist_w": 1.65, "limb_bulk": 1.75},
    "slender_female": {"heads": 7.5, "shoulder_w": 1.45, "waist_w": 0.85, "limb_bulk": 0.70},
    "super_deformed_chibi": {"heads": 2.5, "shoulder_w": 1.00, "waist_w": 0.95, "limb_bulk": 0.85},
}

EXPRESSION_MUSCLES: dict[str, dict[str, float]] = {
    "neutral": {"brow_lift": 0.0, "brow_angle": 0.0, "eye_open": 1.0, "mouth_curve": 0.05, "jaw_open": 0.0},
    "joy": {"brow_lift": 0.35, "brow_angle": 0.10, "eye_open": 0.75, "mouth_curve": 0.85, "jaw_open": 0.45},
    "anger": {"brow_lift": -0.35, "brow_angle": -0.75, "eye_open": 0.85, "mouth_curve": -0.55, "jaw_open": 0.50},
    "sadness": {"brow_lift": 0.20, "brow_angle": 0.65, "eye_open": 0.65, "mouth_curve": -0.60, "jaw_open": 0.10},
    "surprise": {"brow_lift": 0.80, "brow_angle": 0.15, "eye_open": 1.35, "mouth_curve": 0.0, "jaw_open": 0.85},
    "smirk": {"brow_lift": 0.15, "brow_angle": -0.25, "eye_open": 0.82, "mouth_curve": 0.55, "jaw_open": 0.05},
    "determination": {"brow_lift": -0.22, "brow_angle": -0.45, "eye_open": 0.90, "mouth_curve": -0.15, "jaw_open": 0.0},
}


def stylize_contour(points: Sequence[Sequence[float]], degree: int = 1) -> list[list[float]]:
    deg = int(clamp(degree, 0, 3))
    pts = [list(p) for p in points]
    if len(pts) <= 3 or deg == 0:
        return pts
    stride = {1: 2, 2: 3, 3: 4}[deg]
    if len(pts) < 4 * stride:
        # Sparse construction contours (a 5-point jaw) would lose their
        # cheek points to decimation and collapse into a V; resample the
        # curve first so simplification only removes redundant detail.
        pts = centripetal_catmull_rom(pts, samples_per_segment=4 * stride)
    kept = [pts[0]]
    for i in range(stride, len(pts) - 1, stride):
        p = list(pts[i])
        if deg >= 2 and len(p) >= 3:
            p[2] = clamp(float(p[2]) * (1.0 + 0.08 * deg), 0.1, 1.4)
        kept.append(p)
    kept.append(pts[-1])
    return centripetal_catmull_rom(kept, samples_per_segment=max(3, 7 - deg))


def seeking_lines_pass(
    base_points: Sequence[Sequence[float]],
    *,
    passes: int = 3,
    jitter_px: float = 4.5,
    seed: int = 2005,
) -> list[dict[str, Any]]:
    rng = np.random.default_rng(int(seed))
    n_passes = int(clamp(passes, 1, 6))
    out: list[dict[str, Any]] = []
    pts = [list(p) for p in base_points]
    if len(pts) < 2:
        return out
    for p_idx in range(n_passes):
        decay = 1.0 - (p_idx / max(n_passes, 1))
        sigma = float(jitter_px) * (0.35 + 0.65 * decay)
        alpha = int(clamp(70 + p_idx * 42, 60, 195))
        jittered = [
            [float(pt[0]) + float(rng.normal(0.0, sigma)), float(pt[1]) + float(rng.normal(0.0, sigma)),
             clamp((float(pt[2]) if len(pt) > 2 else 0.7) * (0.45 + 0.15 * p_idx), 0.2, 1.0)]
            for pt in pts
        ]
        out.append({
            "stage": 1 if p_idx == 0 else 2,
            "width": round(1.1 + 0.25 * p_idx, 2),
            "color": (108, 124, 152, alpha),
            "media": "col_erase_clay",
            "points": centripetal_catmull_rom(jittered, samples_per_segment=5),
        })
    return out


def circle_and_x_head(
    *,
    width: int = 512,
    height: int = 512,
    yaw_deg: float = 18.0,
    pitch_deg: float = -6.0,
    jaw_type: str = "oval",
    stylization: int = 1,
    emotion: str = "neutral",
    include_seeking: bool = True,
) -> dict[str, Any]:
    """Construct a 3D Circle-and-X manga head with modular jaw & muscle-driven expression."""
    if jaw_type not in JAW_TYPES:
        raise ValueError(f"Unknown jaw_type {jaw_type!r}; expected one of {JAW_TYPES}")
    if emotion not in EXPRESSION_MUSCLES:
        raise ValueError(f"Unknown emotion {emotion!r}; expected one of {tuple(EXPRESSION_MUSCLES)}")
    mus = EXPRESSION_MUSCLES[emotion]
    yaw = math.radians(clamp(number(yaw_deg, "yaw_deg"), -65.0, 65.0))
    pitch = math.radians(clamp(number(pitch_deg, "pitch_deg"), -40.0, 40.0))

    cx, cy = width * 0.5, height * 0.44
    r = min(width, height) * 0.22
    strokes: list[dict[str, Any]] = []

    cranium = [[cx + r * math.cos(2 * math.pi * i / 32), cy + r * math.sin(2 * math.pi * i / 32), 0.65] for i in range(33)]
    strokes.append({"stage": 1, "width": 1.3, "color": (122, 146, 182, 140), "media": "col_erase_clay", "points": cranium})

    x_shift = math.sin(yaw) * r * 0.82
    y_shift = math.sin(pitch) * r * 0.72
    chin_y = cy + r * (1.42 + 0.14 * mus["jaw_open"]) + y_shift * 0.35
    chin_x = cx + x_shift * 0.85

    meridian = [[cx + x_shift * math.sin(math.pi * t), cy - r + (chin_y - (cy - r)) * t, 0.7] for t in np.linspace(0.0, 1.0, 12)]
    eye_line = [[cx - r * math.cos(yaw * 0.3) + 2 * r * t, cy + y_shift + math.sin(math.pi * t) * y_shift * 0.25, 0.7] for t in np.linspace(0.0, 1.0, 12)]
    strokes.append({"stage": 1, "width": 1.3, "color": (182, 92, 92, 155), "media": "col_erase_clay", "points": meridian})
    strokes.append({"stage": 1, "width": 1.3, "color": (182, 92, 92, 155), "media": "col_erase_clay", "points": eye_line})

    jaw_profiles = {
        "oval": [(-0.96, 0.15), (-0.74, 0.92), (0.0, 1.42), (0.74, 0.92), (0.96, 0.15)],
        "rectangular": [(-0.96, 0.15), (-0.90, 1.12), (-0.42, 1.38), (0.42, 1.38), (0.90, 1.12), (0.96, 0.15)],
        "triangular": [(-0.96, 0.10), (-0.64, 0.82), (0.0, 1.48), (0.64, 0.82), (0.96, 0.10)],
        "trapezoidal": [(-0.96, 0.12), (-0.78, 1.16), (-0.32, 1.36), (0.32, 1.36), (0.78, 1.16), (0.96, 0.12)],
        "home_base": [(-0.96, 0.12), (-0.88, 0.86), (-0.36, 1.24), (0.0, 1.44), (0.36, 1.24), (0.88, 0.86), (0.96, 0.12)],
    }
    raw_jaw = [
        [cx + px * r + x_shift * (0.25 + 0.45 * max(0.0, py)), cy + py * r * (1.0 + 0.08 * mus["jaw_open"]) + y_shift * 0.25, 0.95]
        for px, py in jaw_profiles[jaw_type]
    ]
    styled_jaw = stylize_contour(raw_jaw, degree=stylization)
    if include_seeking:
        strokes.extend(seeking_lines_pass(raw_jaw, passes=3, jitter_px=4.0, seed=2010))
    strokes.append({"stage": 4, "width": 2.8, "color": (22, 20, 24, 245), "media": "verithin_hard", "points": styled_jaw})

    # Muscle-driven eyes, brows, and mouth
    eye_y = cy + y_shift + r * 0.10
    for side in (-1, 1):
        ex = cx + x_shift * 0.68 + side * r * (0.40 - 0.10 * abs(math.sin(yaw)))
        ew = r * (0.22 - (0.05 if side * yaw > 0 else 0.0))
        arc_h = ew * 0.48 * mus["eye_open"]
        arc = [[ex - ew, eye_y + 2, 0.7], [ex, eye_y - arc_h, 1.15], [ex + ew, eye_y + 2, 0.7]]
        strokes.append({"stage": 4, "width": 3.0, "color": (20, 20, 24, 245), "media": "ebony_pencil", "points": centripetal_catmull_rom(arc, 6)})
        # Eyebrow driven by frontalis (brow_lift) + corrugator (brow_angle)
        by = eye_y - r * (0.24 + 0.10 * mus["brow_lift"])
        dy_inner = -side * mus["brow_angle"] * r * 0.10
        brow = [[ex - ew * 0.9, by + (dy_inner if side == 1 else -dy_inner), 0.8], [ex + ew * 0.9, by + (-dy_inner if side == 1 else dy_inner), 0.85]]
        strokes.append({"stage": 4, "width": 2.6, "color": (26, 24, 28, 240), "media": "graphite_2b", "points": brow})

    # Mouth driven by zygomaticus/depressor & jaw_open
    mx = cx + x_shift * 0.76
    my = cy + y_shift + r * 0.86
    mw = r * (0.26 + 0.08 * abs(mus["mouth_curve"]))
    curve_dy = -mus["mouth_curve"] * r * 0.14
    mouth_top = [[mx - mw, my + curve_dy * 0.5, 0.8], [mx, my - curve_dy * 0.4, 1.0], [mx + mw, my + curve_dy * 0.5, 0.8]]
    strokes.append({"stage": 4, "width": 2.4, "color": (24, 22, 26, 240), "media": "verithin_hard", "points": centripetal_catmull_rom(mouth_top, 5)})
    if mus["jaw_open"] > 0.15:
        mouth_bot = [[mx - mw * 0.85, my + curve_dy * 0.5, 0.7], [mx, my + r * 0.24 * mus["jaw_open"], 0.95], [mx + mw * 0.85, my + curve_dy * 0.5, 0.7]]
        strokes.append({"stage": 4, "width": 2.2, "color": (160, 56, 62, 220), "media": "prismacolor_wax", "points": centripetal_catmull_rom(mouth_bot, 5)})

    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={
            "school": "manga_planning_school",
            "jaw_type": jaw_type,
            "emotion": emotion,
            "muscles": mus,
            "yaw_deg": yaw_deg,
            "pitch_deg": pitch_deg,
            "stylization_degree": stylization,
            "chin_xy": [round(chin_x, 2), round(chin_y, 2)],
        },
    )


def perspective_box_figure(
    *,
    width: int = 384,
    height: int = 512,
    horizon_y_ratio: float = 0.32,
    box_yaw_deg: float = 24.0,
) -> dict[str, Any]:
    """Ch. 4 'Imagining a Box' (pp. 144-149): 3D perspective bounding box for figure placement."""
    hy = height * clamp(number(horizon_y_ratio, "horizon_y_ratio"), 0.10, 0.85)
    yaw = math.radians(clamp(number(box_yaw_deg, "box_yaw_deg"), -55.0, 55.0))
    cx = width * 0.5
    top_y, bot_y = height * 0.16, height * 0.86
    half_w = width * 0.22
    depth_dx = math.sin(yaw) * width * 0.18
    depth_dy = (hy - (top_y + bot_y) * 0.5) * 0.16

    # Front plane (4 corners) + Back plane (foreshortened toward horizon)
    f_tl, f_tr = [cx - half_w, top_y, 0.8], [cx + half_w, top_y, 0.8]
    f_bl, f_br = [cx - half_w, bot_y, 0.8], [cx + half_w, bot_y, 0.8]
    scale_back = 0.82
    b_tl = [cx - half_w * scale_back + depth_dx, top_y + depth_dy, 0.6]
    b_tr = [cx + half_w * scale_back + depth_dx, top_y + depth_dy, 0.6]
    b_bl = [cx - half_w * scale_back + depth_dx, bot_y - depth_dy, 0.6]
    b_br = [cx + half_w * scale_back + depth_dx, bot_y - depth_dy, 0.6]

    strokes = [
        {"stage": 1, "width": 1.1, "color": (190, 90, 90, 140), "media": "col_erase_clay", "points": [[0, hy, 0.6], [width, hy, 0.6]]},
        {"stage": 2, "width": 1.8, "color": (72, 108, 158, 210), "media": "col_erase_clay", "points": [f_tl, f_tr, f_br, f_bl, f_tl]},
        {"stage": 2, "width": 1.4, "color": (118, 142, 178, 165), "media": "col_erase_clay", "points": [b_tl, b_tr, b_br, b_bl, b_tl]},
        {"stage": 2, "width": 1.5, "color": (92, 122, 168, 185), "media": "col_erase_clay", "points": [f_tl, b_tl]},
        {"stage": 2, "width": 1.5, "color": (92, 122, 168, 185), "media": "col_erase_clay", "points": [f_tr, b_tr]},
        {"stage": 2, "width": 1.5, "color": (92, 122, 168, 185), "media": "col_erase_clay", "points": [f_bl, b_bl]},
        {"stage": 2, "width": 1.5, "color": (92, 122, 168, 185), "media": "col_erase_clay", "points": [f_br, b_br]},
    ]
    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "manga_planning_school", "technique": "imagining_a_box", "horizon_y": round(hy, 2), "box_yaw_deg": box_yaw_deg},
    )


def action_speed_lines(
    *,
    width: int = 384,
    height: int = 384,
    mode: str = "radial_focus",
    focal_xy: Sequence[float] | None = None,
    count: int = 44,
    inner_clear_ratio: float = 0.28,
) -> dict[str, Any]:
    """Generate manga radial focus lines (shuchu-sen) or parallel motion lines (koka-sen)."""
    n_lines = int(clamp(count, 12, 96))
    fx, fy = (width * 0.5, height * 0.5) if focal_xy is None else (number(focal_xy[0]), number(focal_xy[1]))
    strokes: list[dict[str, Any]] = []
    max_r = math.hypot(width, height) * 0.65
    min_r = min(width, height) * clamp(inner_clear_ratio, 0.12, 0.48)

    if mode == "radial_focus":
        for i in range(n_lines):
            ang = 2 * math.pi * i / n_lines + (0.04 if i % 2 else -0.02)
            r0 = min_r * (0.88 + 0.24 * ((i * 7) % 5) / 4.0)
            p0 = [fx + r0 * math.cos(ang), fy + r0 * math.sin(ang), 0.15]
            p1 = [fx + max_r * math.cos(ang), fy + max_r * math.sin(ang), 1.15]
            strokes.append({"stage": 4, "width": 2.4, "color": (20, 20, 24, 225), "media": "ebony_pencil", "points": [p0, p1]})
    else:
        for i in range(n_lines):
            y = (height * i) / max(n_lines - 1, 1)
            x0 = width * (0.04 if i % 2 == 0 else 0.18)
            x1 = width * (0.96 if i % 3 != 0 else 0.78)
            strokes.append({"stage": 4, "width": 1.9, "color": (22, 22, 26, 210), "media": "verithin_hard", "points": [[x0, y, 0.25], [x1, y, 1.0]]})

    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "manga_planning_school", "technique": "action_speed_lines", "mode": mode, "line_count": n_lines},
    )


def build_character_archetype(archetype: str = "powerful_muscular") -> dict[str, Any]:
    if archetype not in ARCHETYPES:
        raise ValueError(f"Unknown archetype {archetype!r}; expected one of {tuple(ARCHETYPES)}")
    return {"archetype": archetype, **ARCHETYPES[archetype]}


def manga_figure_rig(proportion_type: str = "attractive_male", *, spine_s_curve: float = 0.14, lean_x: float = 0.0) -> dict[str, Any]:
    if proportion_type not in MANGA_RATIOS:
        raise ValueError(f"Unknown proportion_type {proportion_type!r}")
    cfg = MANGA_RATIOS[proportion_type]
    heads = cfg["heads"]
    s_amp = clamp(number(spine_s_curve, "spine_s_curve"), -0.35, 0.35)
    lx = clamp(number(lean_x, "lean_x"), -0.40, 0.40)
    head_u = 1.0 / heads
    joints = {
        "crown": [0.5 + lx * 0.9, 0.0],
        "chin": [0.5 + lx * 0.85, head_u],
        "sternum": [0.5 + lx * 0.65 + s_amp * 0.18, head_u * 1.45],
        "navel": [0.5 + lx * 0.35 - s_amp * 0.22, head_u * (heads * 0.38)],
        "pelvis": [0.5 + lx * 0.15 + s_amp * 0.10, head_u * (heads * 0.50)],
        "left_foot": [0.5 - 0.10 * cfg["hip_w"], 1.0],
        "right_foot": [0.5 + 0.10 * cfg["hip_w"], 1.0],
    }
    cog_x = 0.45 * joints["pelvis"][0] + 0.35 * joints["sternum"][0] + 0.20 * joints["chin"][0]
    foot_min = min(joints["left_foot"][0], joints["right_foot"][0])
    foot_max = max(joints["left_foot"][0], joints["right_foot"][0])
    balanced = foot_min <= cog_x <= foot_max
    return {
        "proportion_type": proportion_type,
        "head_to_body_ratio": heads,
        "joints_norm": joints,
        "axial_line": [joints["sternum"], joints["navel"], joints["pelvis"]],
        "center_of_gravity_x": round(cog_x, 4),
        "support_span_x": [round(foot_min, 4), round(foot_max, 4)],
        "is_balanced": balanced,
        "balance_status": "stable" if balanced else "dynamic_fall_or_run",
    }


def fabric_crease_plan(
    anchor_xy: Sequence[float],
    *,
    fabric_thickness: float = 0.45,
    gravity_dir: Sequence[float] = (0.0, 1.0),
    tension_pull: Sequence[float] = (0.65, 0.35),
    crease_count: int = 5,
    length_px: float = 120.0,
) -> list[dict[str, Any]]:
    ax, ay = number(anchor_xy[0], "ax"), number(anchor_xy[1], "ay")
    thick = clamp(number(fabric_thickness, "fabric_thickness"), 0.1, 1.0)
    g = np.array([number(gravity_dir[0]), number(gravity_dir[1])], dtype=np.float64)
    t = np.array([number(tension_pull[0]), number(tension_pull[1])], dtype=np.float64)
    g /= max(float(np.linalg.norm(g)), 1e-6)
    t /= max(float(np.linalg.norm(t)), 1e-6)
    eff_count = max(2, int(round(crease_count * (1.25 - 0.65 * thick))))
    strokes: list[dict[str, Any]] = []
    for i in range(eff_count):
        blend = i / max(eff_count - 1, 1)
        dir_v = (1.0 - blend) * t + blend * g
        dir_v /= max(float(np.linalg.norm(dir_v)), 1e-6)
        perp = np.array([-dir_v[1], dir_v[0]])
        seg_len = length_px * (0.55 + 0.45 * math.sin(math.pi * (0.2 + 0.6 * blend)))
        p0 = [ax, ay, 0.95]
        p1 = [ax + dir_v[0] * seg_len * 0.55 + perp[0] * (8.0 * (0.5 - blend)), ay + dir_v[1] * seg_len * 0.55 + perp[1] * (8.0 * (0.5 - blend)), 0.7]
        p2 = [ax + dir_v[0] * seg_len, ay + dir_v[1] * seg_len, 0.25]
        strokes.append({"stage": 4, "width": round(1.4 + 1.6 * thick, 2), "color": (34, 34, 42, 220), "media": "verithin_hard", "points": centripetal_catmull_rom([p0, p1, p2], 5)})
    return strokes


def cel_shade_ramp(base_rgb: Sequence[int]) -> dict[str, tuple[int, int, int]]:
    r, g, b = (int(clamp(c, 0, 255)) for c in base_rgb[:3])
    return {
        "rim_white": (252, 252, 255),
        "highlight": (int(clamp(r + 42, 0, 255)), int(clamp(g + 34, 0, 255)), int(clamp(b + 16, 0, 255))),
        "base": (r, g, b),
        "shadow_1": (int(clamp(r * 0.74 - 6, 0, 255)), int(clamp(g * 0.72, 0, 255)), int(clamp(b * 0.82 + 12, 0, 255))),
        "shadow_2": (int(clamp(r * 0.48 - 8, 0, 255)), int(clamp(g * 0.46, 0, 255)), int(clamp(b * 0.62 + 18, 0, 255))),
    }
