"""365-Day Daily Drawing Practice & Colour Theory Curriculum V76 (Book 4: Lorna Scobie).

V76 Deep Additions directly grounded in *365 Days of Drawing*:
- ``two_handed_mirror_plan`` (Day 59, p. 62): Simultaneous bilateral drawing
  with subtle organic human asymmetry between dominant & non-dominant hands.
- ``monochrome_block_tone`` (p. 215): 3-value single-hue watercolor/ink wash
  block builder (lightest -> midtone -> darkest tone).
- ``extract_palette_swatches`` (p. 45): Deterministic CPU 5-swatch color palette
  extractor from ANY input reference image + analogous/complementary analysis.
- ``negative_space_profile_plan`` (Day 349, p. 300): Draws a side-profile face
  exclusively by filling the surrounding negative space.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image

from .core_compat import centripetal_catmull_rom, clamp, compile_plan_compat, safe_write_json

PILLARS: tuple[str, ...] = ("imagination", "tutorial", "relaxation", "colour_theory", "observational")

PILLAR_COLORS: dict[str, tuple[int, int, int]] = {
    "imagination": (196, 88, 124),
    "tutorial": (58, 118, 168),
    "relaxation": (74, 148, 118),
    "colour_theory": (214, 152, 48),
    "observational": (118, 92, 156),
}

CAPSTONE_PROJECTS: dict[int, dict[str, Any]] = {
    361: {"title": "Personal Visual Vocabulary Map", "pillar": "imagination", "minutes": 30},
    362: {"title": "Four-Stage Observational Study", "pillar": "observational", "minutes": 35},
    363: {"title": "Complementary Harmony Still Life", "pillar": "colour_theory", "minutes": 35},
    364: {"title": "Continuous Mindful Botanical Pattern", "pillar": "relaxation", "minutes": 30},
    365: {"title": "Signature Mixed-Media Final Piece", "pillar": "tutorial", "minutes": 45},
}


def get_daily_exercise(day: int) -> dict[str, Any]:
    d = int(day)
    if not (1 <= d <= 365):
        raise ValueError(f"day must be between 1 and 365, got {day!r}")
    if d in CAPSTONE_PROJECTS:
        cap = CAPSTONE_PROJECTS[d]
        return {"day": d, "is_capstone": True, "pillar": cap["pillar"], "pillar_rgb": list(PILLAR_COLORS[cap["pillar"]]), "title": cap["title"], "duration_minutes": cap["minutes"], "drill_type": "capstone_project"}
    if d == 59:
        return {"day": 59, "is_capstone": False, "pillar": "observational", "pillar_rgb": list(PILLAR_COLORS["observational"]), "title": "Day 59: Two-Handed Mirror Face Drawing", "duration_minutes": 10, "drill_type": "two_handed_mirror"}
    if d == 349:
        return {"day": 349, "is_capstone": False, "pillar": "observational", "pillar_rgb": list(PILLAR_COLORS["observational"]), "title": "Day 349: Negative-Space Face Profile", "duration_minutes": 12, "drill_type": "negative_space_profile"}

    pillar = PILLARS[(d - 1) % len(PILLARS)]
    drills_by_pillar = {
        "imagination": ("progressive_abstraction", "4-Stage Progressive Abstraction"),
        "tutorial": ("pressure_loop", "Thin-to-Thick Pressure Brush Loops"),
        "relaxation": ("blind_contour", "Continuous Blind Contour Flow"),
        "colour_theory": ("complementary_swatch", "Complementary Natural Dark Swatching"),
        "observational": ("minimalist_line_budget", "8-10 Line Minimalist Observation"),
    }
    drill_key, drill_title = drills_by_pillar[pillar]
    return {"day": d, "is_capstone": False, "pillar": pillar, "pillar_rgb": list(PILLAR_COLORS[pillar]), "title": f"Day {d}: {drill_title}", "duration_minutes": 3 if (d % 7 == 1) else 12, "drill_type": drill_key}


def two_handed_mirror_plan(width: int = 384, height: int = 384, *, seed: int = 59) -> dict[str, Any]:
    """Day 59 (p. 62): Simultaneous two-handed mirror portrait with natural hand asymmetry."""
    rng = np.random.default_rng(int(seed))
    cx = width * 0.5
    right_contour = [
        [cx, height * 0.14, 0.8],
        [cx + width * 0.24, height * 0.24, 0.9],
        [cx + width * 0.26, height * 0.48, 0.95],
        [cx + width * 0.18, height * 0.72, 0.85],
        [cx, height * 0.84, 0.8],
    ]
    left_contour = [
        [cx - (pt[0] - cx) + float(rng.normal(0.0, 4.5)), pt[1] + float(rng.normal(0.0, 3.5)), pt[2]]
        for pt in right_contour
    ]
    strokes = [
        {"stage": 1, "width": 1.0, "color": (160, 172, 192, 130), "media": "col_erase_clay", "points": [[cx, 24, 0.6], [cx, height - 24, 0.6]]},
        {"stage": 4, "width": 2.6, "color": (32, 36, 46, 235), "media": "graphite_2b", "points": centripetal_catmull_rom(right_contour, 6)},
        {"stage": 4, "width": 2.6, "color": (92, 54, 68, 225), "media": "col_erase_clay", "points": centripetal_catmull_rom(left_contour, 6)},
    ]
    return compile_plan_compat(width=width, height=height, strokes=strokes, metadata={"school": "daily_practice_curriculum", "drill": "two_handed_mirror", "day": 59})


def negative_space_profile_plan(width: int = 384, height: int = 384) -> dict[str, Any]:
    """Day 349 (p. 300): Render a face profile strictly via the surrounding negative space."""
    # Profile silhouette edge (forehead -> brow -> nose -> upper lip -> lower lip -> chin -> neck)
    profile_edge = [
        [width * 0.56, 0.0],
        [width * 0.54, height * 0.22],
        [width * 0.52, height * 0.34],
        [width * 0.40, height * 0.50],  # nose tip
        [width * 0.50, height * 0.54],  # under nose
        [width * 0.46, height * 0.60],  # upper lip
        [width * 0.48, height * 0.66],  # lower lip
        [width * 0.47, height * 0.76],  # chin
        [width * 0.58, height * 0.84],  # jaw/neck
        [width * 0.60, float(height)],
    ]
    neg_poly = [[0.0, 0.0]] + profile_edge + [[0.0, float(height)]]
    fills = [{"stage": 4, "color": (38, 46, 62, 235), "polygon": neg_poly}]
    return compile_plan_compat(
        width=width,
        height=height,
        fills=fills,
        metadata={"school": "daily_practice_curriculum", "drill": "negative_space_profile", "day": 349},
    )


def monochrome_block_tone(image: Image.Image, base_hue_rgb: Sequence[int] = (46, 92, 134)) -> Image.Image:
    """p. 215: Build an observational drawing in 3 tonal wash blocks using a single hue."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    # 3 distinct watercolor wash tiers: light wash, midtone wash, dark accent
    tier = np.where(gray > 185, 0.88, np.where(gray > 105, 0.52, 0.18))
    hue = np.array([clamp(c, 0, 255) for c in base_hue_rgb[:3]], dtype=np.float32)
    paper = np.array([248.0, 246.0, 240.0], dtype=np.float32)
    rgb = hue[None, None, :] * (1.0 - tier[:, :, None]) + paper[None, None, :] * tier[:, :, None]
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")


def extract_palette_swatches(image: Image.Image, count: int = 5) -> dict[str, Any]:
    """p. 45: Deterministically extract a harmonious 5-color swatch strip from any reference image."""
    k = int(clamp(count, 3, 8))
    small = image.convert("RGB").resize((96, 96), Image.Resampling.LANCZOS)
    quant = small.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = quant.getpalette() or []
    swatches = [[int(pal[i * 3]), int(pal[i * 3 + 1]), int(pal[i * 3 + 2])] for i in range(k) if (i * 3 + 2) < len(pal)]
    # Sort swatches from darkest to lightest luminance
    swatches.sort(key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
    return {
        "swatch_count": len(swatches),
        "swatches_rgb": swatches,
        "swatches_hex": [f"#{r:02X}{g:02X}{b:02X}" for r, g, b in swatches],
    }


def blind_contour_exercise(width: int = 384, height: int = 384, *, seed: int = 365) -> dict[str, Any]:
    rng = np.random.default_rng(int(seed))
    cx, cy = width * 0.5, height * 0.5
    raw = []
    for i in range(48):
        t = i / 47.0
        ang = 2 * math.pi * t * 1.65
        rad = min(width, height) * (0.14 + 0.18 * math.sin(3.0 * ang) + float(rng.normal(0.0, 0.015)))
        raw.append([cx + rad * math.cos(ang), cy + rad * math.sin(ang), clamp(0.65 + 0.25 * math.sin(ang * 2), 0.3, 1.1)])
    strokes = [{"stage": 4, "width": 2.2, "color": (32, 34, 42, 235), "media": "verithin_hard", "points": centripetal_catmull_rom(raw, 4)}]
    return compile_plan_compat(width=width, height=height, strokes=strokes, metadata={"school": "daily_practice_curriculum", "drill": "blind_contour", "continuous_strokes": 1})


def pressure_loop_exercise(width: int = 384, height: int = 256, *, loops: int = 5) -> dict[str, Any]:
    n_loops = int(clamp(loops, 2, 10))
    pts: list[list[float]] = []
    steps = n_loops * 18
    for i in range(steps + 1):
        u = i / steps
        ang = u * n_loops * 2 * math.pi
        x = 36.0 + u * (width - 72.0) + 18.0 * math.cos(ang)
        y = height * 0.5 + (height * 0.28) * math.sin(ang)
        pts.append([x, y, clamp(0.35 + 0.85 * max(0.0, math.cos(ang)), 0.20, 1.35)])
    strokes = [{"stage": 4, "width": 4.2, "color": (28, 52, 82, 240), "media": "watercolor_pencil", "points": pts}]
    return compile_plan_compat(width=width, height=height, strokes=strokes, metadata={"school": "daily_practice_curriculum", "drill": "pressure_loop", "loops": n_loops})


def minimalist_line_budget(points_groups: Sequence[Sequence[Sequence[float]]], *, budget: int = 10, width: int = 384, height: int = 384) -> dict[str, Any]:
    cap = int(clamp(budget, 4, 12))
    strokes = [{"stage": 4, "width": 2.4, "color": (26, 26, 30, 240), "media": "graphite_2b", "points": [list(p) for p in grp]} for grp in list(points_groups)[:cap] if len(grp) >= 2]
    return compile_plan_compat(width=width, height=height, strokes=strokes, metadata={"school": "daily_practice_curriculum", "drill": "minimalist_line_budget", "budget": cap, "used": len(strokes)})


def complementary_swatch_palette(base_rgb: Sequence[int], steps: int = 5) -> dict[str, Any]:
    r, g, b = (int(clamp(c, 0, 255)) for c in base_rgb[:3])
    comp = (255 - r, 255 - g, 255 - b)
    n = int(clamp(steps, 3, 7))
    swatches: list[list[int]] = []
    for i in range(n):
        t = i / max(n - 1, 1)
        dip = 1.0 - 0.55 * (1.0 - abs(2.0 * t - 1.0))
        swatches.append([int(clamp(((1 - t) * r + t * comp[0]) * dip, 18, 245)), int(clamp(((1 - t) * g + t * comp[1]) * dip, 18, 245)), int(clamp(((1 - t) * b + t * comp[2]) * dip, 18, 245))])
    return {"base_rgb": [r, g, b], "complement_rgb": list(comp), "natural_dark_midpoint": swatches[n // 2], "swatches": swatches}


class CurriculumTracker:
    def __init__(self, completed_days: Sequence[int] = ()) -> None:
        self.completed_days: set[int] = {int(d) for d in completed_days if 1 <= int(d) <= 365}

    def mark_complete(self, day: int) -> dict[str, Any]:
        info = get_daily_exercise(day)
        self.completed_days.add(int(day))
        return info

    def summary(self) -> dict[str, Any]:
        by_pillar = {p: 0 for p in PILLARS}
        for d in self.completed_days:
            by_pillar[get_daily_exercise(d)["pillar"]] += 1
        return {
            "completed_count": len(self.completed_days),
            "remaining_count": 365 - len(self.completed_days),
            "completion_pct": round(100.0 * len(self.completed_days) / 365.0, 2),
            "by_pillar": by_pillar,
            "completed_days": sorted(self.completed_days),
        }

    def save(self, path: Path, approve_write: bool) -> dict[str, Any]:
        return safe_write_json(path, self.summary(), approve_write=approve_write)

    @classmethod
    def load(cls, path: Path) -> "CurriculumTracker":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data.get("completed_days", ()))
