"""Enhanced Magic Ink & Unified Scene Upgrader V76 (PR #92 Compatible).

Extends ``living_pen.magic_ink`` with 6 biomechanically & cinematically grounded
motion clips (adding ``arm-abduction-girdle`` and ``running-sprint-fall`` in V76)
while preserving 100% compatibility with PR #91 (``scene.py``) and PR #92
(``unified_scene.py``).
"""

from __future__ import annotations

import math
from typing import Any

from .cartoon_cinematography_school import CameraDirector, tweak_pose_progression
from .core_compat import clamp, number
from .life_anatomy_school import contrapposto_rig, locomotion_phase, shoulder_girdle_kinematics

ORIGINAL_CLIPS = ("idle", "sway", "side-step", "arm-flow", "stretch", "squat", "side-bend")
NEW_CLIPS = (
    "contrapposto-shift",
    "locomotion-stride",
    "arm-abduction-girdle",
    "running-sprint-fall",
    "manga-dynamic-turn",
    "cartoon-tweak-take",
)
ALL_CLIPS = ORIGINAL_CLIPS + NEW_CLIPS


def ease_min_jerk(t: float) -> float:
    u = clamp(number(t, "t"), 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def damped_spring(targets: list[float], fps: int = 24, omega: float = 10.0) -> list[float]:
    if not targets:
        return []
    dt = 1.0 / max(1, int(fps))
    w = float(omega)
    x = float(targets[0])
    v = 0.0
    out: list[float] = []
    for tgt in targets:
        acc = w * w * (float(tgt) - x) - 2.0 * w * v
        v += acc * dt
        x += v * dt
        out.append(round(x, 5))
    return out


def enhanced_motion_plan(clip: str, *, seconds: float = 4.0, fps: int = 24) -> dict[str, Any]:
    if clip not in ALL_CLIPS:
        raise ValueError(f"Unknown clip {clip!r}; expected one of {ALL_CLIPS}")
    if type(fps) is not int or not 12<=fps<=60 or type(seconds) not in (int,float) or not math.isfinite(seconds) or not 1<=seconds<=30 or round(seconds*fps)>240:
        raise ValueError("invalid motion duration or frame budget")
    fps_i=fps
    n_frames=round(seconds*fps)
    frames: list[dict[str, Any]] = []
    raw_driver: list[float] = []

    for f in range(n_frames):
        q = f / max(n_frames - 1, 1)
        if clip == "contrapposto-shift":
            shift = ease_min_jerk(0.5 - 0.5 * math.cos(2.0 * math.pi * q))
            rig, _ = contrapposto_rig(support_leg="right", weight_shift=shift)
            frames.append({"frame": f, "pelvis_tilt_deg": rig["pelvis_tilt_deg"], "shoulder_tilt_deg": rig["shoulder_tilt_deg"], "plumb_line_s2_x": rig["plumb_line_s2_x"]})
            raw_driver.append(rig["plumb_line_s2_x"])
        elif clip == "locomotion-stride":
            ph = locomotion_phase(q * 2.0)
            frames.append({"frame": f, **ph})
            raw_driver.append(ph["cog_forward_lead"])
        elif clip == "arm-abduction-girdle":
            abd = 165.0 * ease_min_jerk(0.5 - 0.5 * math.cos(2.0 * math.pi * q))
            kin = shoulder_girdle_kinematics(abd)
            frames.append({"frame": f, **kin})
            raw_driver.append(kin["clavicle_elevation_deg"])
        elif clip == "running-sprint-fall":
            ph = locomotion_phase(q * 3.0)
            lean_deg = 24.0 + 6.0 * math.sin(2.0 * math.pi * q * 3.0)
            frames.append({"frame": f, "forward_fall_lean_deg": round(lean_deg, 2), **ph})
            raw_driver.append(lean_deg)
        elif clip == "manga-dynamic-turn":
            head_yaw = 42.0 * math.sin(2.0 * math.pi * q)
            shoulder_yaw = 28.0 * math.sin(2.0 * math.pi * max(0.0, q - 0.08))
            waist_yaw = 14.0 * math.sin(2.0 * math.pi * max(0.0, q - 0.16))
            frames.append({"frame": f, "head_yaw_deg": round(head_yaw, 2), "shoulder_yaw_deg": round(shoulder_yaw, 2), "waist_yaw_deg": round(waist_yaw, 2), "camera_low_angle_deg": round(-12.0 * abs(math.sin(math.pi * q)), 2)})
            raw_driver.append(waist_yaw)
        elif clip == "cartoon-tweak-take":
            lvl = 0 if q < 0.30 else (1 if q < 0.55 else 2)
            tw = tweak_pose_progression(12.0, level=lvl)
            frames.append({"frame": f, "delayed_beat": q < 0.30, **tw})
            raw_driver.append(tw["action_line_lean_deg"])
        else:
            frames.append({"frame": f, "phase": round(q, 4), "delegate_legacy": True})
            raw_driver.append(math.sin(2.0 * math.pi * q))

    for f_obj, ft in zip(frames, damped_spring(raw_driver, fps=fps_i, omega=10.0)):
        f_obj["spring_follow_through"] = ft

    return {"schema": "living-pen/magic-ink-v2", "clip": clip, "fps": fps_i, "frames_count": n_frames, "frames": frames}


def validate_unified_scene_upgrade(scene_doc: dict[str, Any]) -> dict[str, Any]:
    w, h = int(scene_doc.get("width", 0)), int(scene_doc.get("height", 0))
    fps, frames = int(scene_doc.get("fps", 24)), int(scene_doc.get("frames", 24))
    errors: list[str] = []
    if scene_doc.get("version") != 1:
        errors.append("version must be 1 (PR #92 unified_scene contract)")
    if not (32 <= w <= 768 and 32 <= h <= 768):
        errors.append(f"dimensions {w}x{h} outside unified_scene 32..768 bounds")
    if not (12 <= fps <= 60):
        errors.append(f"fps {fps} outside 12..60 bounds")
    if not (12 <= frames <= 240):
        errors.append(f"frames {frames} outside 12..240 bounds")
    if len(scene_doc.get("rigs", [])) > 4:
        errors.append("rigs exceeds max 4")
    if len(scene_doc.get("layers", [])) > 16:
        errors.append("layers exceeds max 16")

    cam_report = None
    cam_cfg = scene_doc.get("camera", {})
    if isinstance(cam_cfg, dict) and "subject_line" in cam_cfg and "shot_positions" in cam_cfg:
        a_xy, b_xy = cam_cfg["subject_line"]
        cam_report = CameraDirector.validate_180_rule(a_xy, b_xy, cam_cfg["shot_positions"])
        if not cam_report["valid"]:
            errors.append(f"180-degree camera violation at shots {cam_report['crossing_shot_indices']}")

    return {"valid": len(errors) == 0, "errors": errors, "camera_180_check": cam_report}
