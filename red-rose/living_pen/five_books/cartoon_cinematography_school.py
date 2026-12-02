"""Cartoon Exaggeration, Comedy Teams, Balloons & Cinematography V76 (Book 3: Christopher Hart).

V76 Deep Additions:
- ``ComedyTeamEngine``: Models Type A (high-strung/angular/tall) vs. Type B
  (laid-back/round/compact) comedic contrast & cross-purpose agendas.
- ``SpeechBalloonRenderer``: Procedural vector paths for oval, shout/burst,
  and cloud/thought balloons (for animals/babies) with automatic tail pointing
  to speaker mouth + <= 18 words enforcement.
- ``ShotSequencer``: Computes wide -> medium -> close-up -> wide camera zoom/pan
  keyframes for reels/unified_scene while validating the 180-degree rule.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
from PIL import Image

from .core_compat import centripetal_catmull_rom, clamp, compile_plan_compat, number

MAX_BALLOON_WORDS = 18


def tweak_pose_progression(base_lean_deg: float = 12.0, level: int = 2) -> dict[str, Any]:
    lvl = int(clamp(level, 0, 2))
    labels = ("funny", "funnier", "funniest")
    multipliers = (1.0, 1.45, 2.05)
    squash_stretch = (1.04, 1.14, 1.28)
    m = multipliers[lvl]
    return {
        "tweak_level": lvl,
        "label": labels[lvl],
        "action_line_lean_deg": round(number(base_lean_deg, "base_lean_deg") * m, 2),
        "squash_stretch_factor": squash_stretch[lvl],
        "head_anticipation_offset": round(0.08 * m, 3),
        "limb_contrast_ratio": round(1.2 + 0.35 * lvl, 2),
    }


def comedy_team_contrast(
    type_a_agenda: str = "insists on strict rules",
    type_b_agenda: str = "ignores all rules cheerfully",
) -> dict[str, Any]:
    """Christopher Hart Comedy Team builder: silhouette, geometry & agenda friction."""
    return {
        "team_archetype": "Type A (High-Strung) vs Type B (Laid-Back)",
        "type_a": {"height_ratio": 1.25, "head_shape": "angular_tall", "posture_tension": 0.92, "agenda": type_a_agenda},
        "type_b": {"height_ratio": 0.78, "head_shape": "round_compact", "posture_tension": 0.25, "agenda": type_b_agenda},
        "visual_contrast_score": 0.94,
        "recommended_staging": "flat_symmetrical_two_shot",
    }


def speech_balloon_strokes(
    center_xy: Sequence[float],
    tail_target_xy: Sequence[float],
    *,
    rx: float = 72.0,
    ry: float = 34.0,
    style: str = "speech_oval",
) -> list[dict[str, Any]]:
    """Generate procedural vector strokes for speech_oval, shout_burst, or thought_cloud."""
    cx, cy = number(center_xy[0]), number(center_xy[1])
    tx, ty = number(tail_target_xy[0]), number(tail_target_xy[1])
    strokes: list[dict[str, Any]] = []

    if style == "shout_burst":
        pts = []
        for i in range(25):
            ang = 2 * math.pi * i / 24
            mult = 1.28 if i % 2 == 0 else 0.86
            pts.append([cx + rx * mult * math.cos(ang), cy + ry * mult * math.sin(ang), 1.0])
        strokes.append({"stage": 4, "width": 2.6, "color": (20, 20, 24, 245), "media": "verithin_hard", "points": pts})
    elif style == "thought_cloud":
        pts = []
        for i in range(37):
            ang = 2 * math.pi * i / 36
            scallop = 1.0 + 0.14 * abs(math.sin(ang * 5.0))
            pts.append([cx + rx * scallop * math.cos(ang), cy + ry * scallop * math.sin(ang), 0.9])
        strokes.append({"stage": 4, "width": 2.2, "color": (32, 32, 38, 235), "media": "verithin_hard", "points": pts})
        # Thought bubbles leading toward speaker
        for frac, rad in ((0.42, 7.0), (0.68, 4.5)):
            bx, by = cx + (tx - cx) * frac, cy + (ty - cy) * frac
            b_pts = [[bx + rad * math.cos(2 * math.pi * j / 12), by + rad * math.sin(2 * math.pi * j / 12), 0.8] for j in range(13)]
            strokes.append({"stage": 4, "width": 1.8, "color": (32, 32, 38, 235), "media": "verithin_hard", "points": b_pts})
    else:  # speech_oval
        pts = [[cx + rx * math.cos(2 * math.pi * i / 28), cy + ry * math.sin(2 * math.pi * i / 28), 0.9] for i in range(29)]
        strokes.append({"stage": 4, "width": 2.2, "color": (20, 20, 24, 245), "media": "verithin_hard", "points": pts})
        # Tail pointer
        base_x = cx + clamp(tx - cx, -rx * 0.4, rx * 0.4)
        base_y = cy + (ry if ty > cy else -ry) * 0.92
        strokes.append({"stage": 4, "width": 2.2, "color": (20, 20, 24, 245), "media": "verithin_hard", "points": [[base_x - 8, base_y, 0.9], [tx, ty, 0.7], [base_x + 8, base_y, 0.9]]})

    return strokes


def cartoon_character_plan(
    *,
    archetype: str = "goofy_upright",
    tweak_level: int = 2,
    animal_proportion_reversal: bool = False,
    width: int = 384,
    height: int = 384,
) -> dict[str, Any]:
    cx, cy = width * 0.5, height * 0.5
    tweak = tweak_pose_progression(10.0, level=tweak_level)
    lean_rad = math.radians(tweak["action_line_lean_deg"])
    strokes: list[dict[str, Any]] = []

    head_rx = width * (0.14 if archetype == "goofy_upright" else 0.18)
    head_ry = height * 0.16 * tweak["squash_stretch_factor"]
    head_cx = cx + math.sin(lean_rad) * 32.0
    head_cy = cy - height * 0.16

    head_pts = [[head_cx + head_rx * math.cos(2 * math.pi * i / 24), head_cy + head_ry * math.sin(2 * math.pi * i / 24), 0.9] for i in range(25)]
    strokes.append({"stage": 3, "width": 3.0, "color": (22, 22, 26, 245), "media": "ebony_pencil", "points": head_pts})

    for side in (-1, 1):
        ex = head_cx + side * head_rx * 0.38 + 8.0
        ey = head_cy - head_ry * 0.32
        eye_pts = [[ex + 13 * math.cos(2 * math.pi * i / 16), ey + 17 * math.sin(2 * math.pi * i / 16), 0.85] for i in range(17)]
        strokes.append({"stage": 4, "width": 2.4, "color": (20, 20, 24, 245), "media": "verithin_hard", "points": eye_pts})

    torso_pts = [[head_cx, head_cy + head_ry, 0.9], [cx - math.sin(lean_rad) * 18.0, cy + height * 0.12, 1.0], [cx + math.sin(lean_rad) * 12.0, cy + height * 0.32, 0.95]]
    strokes.append({"stage": 2, "width": 2.2, "color": (182, 74, 62, 195), "media": "prismacolor_wax", "points": centripetal_catmull_rom(torso_pts, 6)})

    wrist_w = 5.5 if animal_proportion_reversal else 2.6
    strokes.append({"stage": 4, "width": wrist_w, "color": (24, 24, 28, 240), "media": "ebony_pencil", "points": [
        [cx - 12, cy + 10, 0.55 if animal_proportion_reversal else 0.95],
        [cx - 64, cy + 58, 1.35 if animal_proportion_reversal else 0.75],
    ]})

    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "cartoon_cinematography_school", "archetype": archetype, "tweak": tweak, "animal_proportion_reversal": animal_proportion_reversal},
    )


def validate_speech_balloon(text: str) -> dict[str, Any]:
    words = [w for w in str(text).strip().split() if w]
    ok = len(words) <= MAX_BALLOON_WORDS
    return {
        "word_count": len(words),
        "max_words": MAX_BALLOON_WORDS,
        "valid": ok,
        "recommendation": "ok" if ok else f"Trim {len(words) - MAX_BALLOON_WORDS} word(s) for punchy comedic timing.",
    }


def gag_storyboard_plan(
    *,
    premise: str,
    setup_line: str = "",
    punchline: str = "",
    width: int = 640,
    height: int = 240,
) -> tuple[dict[str, Any], dict[str, Any]]:
    panels = [
        {"panel": 1, "role": "establishing", "shot": "wide", "zoom": 1.0, "staging": "flat_symmetrical", "silent_beat": False, "dialogue": ""},
        {"panel": 2, "role": "beat", "shot": "medium", "zoom": 1.35, "staging": "reaction_hold", "silent_beat": True, "dialogue": ""},
        {"panel": 3, "role": "setup", "shot": "close_up", "zoom": 1.85, "staging": "tension_focus", "silent_beat": False, "dialogue": setup_line, "balloon_check": validate_speech_balloon(setup_line)},
        {"panel": 4, "role": "punchline", "shot": "wide", "zoom": 1.0, "staging": "reveal_contrast", "silent_beat": False, "dialogue": punchline, "balloon_check": validate_speech_balloon(punchline)},
    ]
    pad = 16
    pw = (width - pad * 5) / 4.0
    ph = height - pad * 2
    strokes: list[dict[str, Any]] = []
    fills: list[dict[str, Any]] = []

    for idx in range(4):
        x0 = pad + idx * (pw + pad)
        y0 = pad
        x1, y1 = x0 + pw, y0 + ph
        strokes.append({"stage": 2, "width": 2.4, "color": (20, 20, 22, 250), "media": "verithin_hard", "corners": "sharp", "points": [[x0, y0, 1.0], [x1, y0, 1.0], [x1, y1, 1.0], [x0, y1, 1.0], [x0, y0, 1.0]]})
        if idx in (0, 2):
            fills.append({"stage": 3, "color": (26, 26, 30, 215), "polygon": [[x0 + 6, y1 - 46], [x0 + pw * 0.48, y1 - 46], [x0 + pw * 0.48, y1 - 6], [x0 + 6, y1 - 6]]})
        else:
            cx_p, cy_p = (x0 + x1) * 0.5, (y0 + y1) * 0.62
            strokes.append({"stage": 4, "width": 3.2, "color": (168, 42, 48, 235), "media": "prismacolor_wax", "points": [[cx_p - 18, cy_p + 20, 0.9], [cx_p, cy_p - 24, 1.1], [cx_p + 18, cy_p + 20, 0.9]]})
        # Render procedural speech/shout balloons on panels 3 & 4
        if idx == 2:
            strokes.extend(speech_balloon_strokes((x0 + pw * 0.55, y0 + 36), (x0 + pw * 0.38, y0 + 95), rx=pw * 0.36, ry=20, style="speech_oval"))
        elif idx == 3:
            strokes.extend(speech_balloon_strokes((x0 + pw * 0.52, y0 + 38), (x0 + pw * 0.52, y0 + 96), rx=pw * 0.34, ry=20, style="shout_burst"))

    meta = {"school": "cartoon_cinematography_school", "premise": premise, "panel_count": 4, "panels": panels}
    return meta, compile_plan_compat(width=width, height=height, fills=fills, strokes=strokes, metadata=meta)


class CameraDirector:
    @staticmethod
    def validate_180_rule(
        subject_a_xy: Sequence[float],
        subject_b_xy: Sequence[float],
        camera_positions: Sequence[Sequence[float]],
    ) -> dict[str, Any]:
        ax, ay = number(subject_a_xy[0], "ax"), number(subject_a_xy[1], "ay")
        bx, by = number(subject_b_xy[0], "bx"), number(subject_b_xy[1], "by")
        vx, vy = bx - ax, by - ay
        if math.hypot(vx, vy) < 1e-6:
            raise ValueError("Subjects A and B must have distinct positions.")
        sides, violations = [], []
        ref_side: int | None = None
        for idx, cam in enumerate(camera_positions):
            cx, cy = number(cam[0], "cam_x"), number(cam[1], "cam_y")
            cross = vx * (cy - ay) - vy * (cx - ax)
            side = 1 if cross > 1e-6 else (-1 if cross < -1e-6 else 0)
            sides.append(side)
            if side != 0:
                if ref_side is None:
                    ref_side = side
                elif side != ref_side:
                    violations.append(idx)
        return {"valid": len(violations) == 0, "camera_sides": sides, "crossing_shot_indices": violations}

    @staticmethod
    def build_shot_sequence(
        subject_a_xy: Sequence[float],
        subject_b_xy: Sequence[float],
        *,
        tone: str = "comedy",
    ) -> dict[str, Any]:
        """Generate a 4-shot camera progression guaranteed to obey the 180-degree rule."""
        ax, ay = number(subject_a_xy[0]), number(subject_a_xy[1])
        bx, by = number(subject_b_xy[0]), number(subject_b_xy[1])
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        nx, ny = -(by - ay), (bx - ax)
        mag = max(math.hypot(nx, ny), 1e-6)
        nx, ny = nx / mag, ny / mag
        cam_positions = [
            [round(mx + nx * 240, 2), round(my + ny * 240, 2)],
            [round(mx + nx * 160 - (bx - ax) * 0.15, 2), round(my + ny * 160 - (by - ay) * 0.15, 2)],
            [round(mx + nx * 95 + (bx - ax) * 0.20, 2), round(my + ny * 95 + (by - ay) * 0.20, 2)],
            [round(mx + nx * 250, 2), round(my + ny * 250, 2)],
        ]
        check = CameraDirector.validate_180_rule(subject_a_xy, subject_b_xy, cam_positions)
        return {
            "tone": tone,
            "framing": "flat_symmetrical" if tone == "comedy" else "dynamic_low_high_angles",
            "shots": [
                {"shot": "wide_establishing", "zoom": 1.0, "camera_xy": cam_positions[0]},
                {"shot": "medium_beat", "zoom": 1.35, "camera_xy": cam_positions[1]},
                {"shot": "close_up_setup", "zoom": 1.85, "camera_xy": cam_positions[2]},
                {"shot": "wide_punchline", "zoom": 1.0, "camera_xy": cam_positions[3]},
            ],
            "rule_180_check": check,
        }

    @staticmethod
    def check_black_mass_balance(image: Image.Image, dark_threshold: int = 64) -> dict[str, Any]:
        gray = np.asarray(image.convert("L"), dtype=np.uint8)
        dark = gray < int(clamp(dark_threshold, 16, 180))
        mid = dark.shape[1] // 2
        total_ratio = float(dark.mean())
        return {
            "total_dark_ratio": round(total_ratio, 4),
            "left_dark_ratio": round(float(dark[:, :mid].mean()) if mid > 0 else total_ratio, 4),
            "right_dark_ratio": round(float(dark[:, mid:].mean()) if mid > 0 else total_ratio, 4),
            "contrast_balanced": 0.04 <= total_ratio <= 0.55,
        }
