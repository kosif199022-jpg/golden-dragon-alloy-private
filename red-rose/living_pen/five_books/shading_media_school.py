"""Shading, Surface Textures & Reference Value School V76 (Book 1: Lee Hammond).

V76 Deep Additions on top of V75:
- ``value_map_from_image``: Quantizes ANY real reference PNG into Lee Hammond's
  exact 5-Box Value Scale (#1..#5) + extracts tone-against-tone soft edges
  (zero harsh outlines) ready to feed ``story_painter.py`` and ``video_repaint.py``.
- ``PuzzlePieceTrainer``: Implements Lee Hammond's 7x10 numbered puzzle-box
  deconstructor (p. 8-9) with optional upside-down inversion to bypass symbolic
  memory and train abstract shape observation.
- ``SurfaceTextureShader``: Deterministic CPU shaders for directional fur/hair,
  smooth glass/metal specular-rim reflections, and Bristol vs. Velour paper tooth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np
from PIL import Image, ImageDraw

from .core_compat import clamp, compile_plan_compat, number

TOPICS = (
    "five-elements-sphere",
    "value-scale-5box",
    "graphing-grid",
    "nose-3sphere",
    "lips-m",
    "eye-catchlight",
    "hair-band",
    "surface-metal-glass",
    "surface-fur",
)

VALUE_SCALE_5BOX: dict[int, dict[str, Any]] = {
    1: {"name": "black", "luma": 18, "element": "cast_shadow_core"},
    2: {"name": "dark_gray", "luma": 64, "element": "shadow_edge"},
    3: {"name": "medium_gray", "luma": 128, "element": "halftone"},
    4: {"name": "light_gray", "luma": 192, "element": "reflected_light"},
    5: {"name": "white", "luma": 246, "element": "full_light"},
}


@dataclass(frozen=True)
class MediaProfile:
    name: str
    base_opacity: float
    hardness: float
    blend_radius: int
    lift_strength: float
    grain_sensitivity: float
    burnish_cap: float
    wet_spread: float
    default_rgb: tuple[int, int, int]


MEDIA_PROFILES: dict[str, MediaProfile] = {
    "graphite_2b": MediaProfile("graphite_2b", 0.65, 0.45, 2, 0.0, 0.35, 0.90, 0.0, (48, 48, 52)),
    "ebony_pencil": MediaProfile("ebony_pencil", 0.94, 0.18, 3, 0.0, 0.25, 0.98, 0.0, (16, 16, 18)),
    "tortillion_blender": MediaProfile("tortillion_blender", 0.40, 0.10, 5, 0.0, 0.15, 0.85, 0.0, (90, 90, 94)),
    "kneaded_eraser": MediaProfile("kneaded_eraser", 0.0, 0.15, 3, 0.72, 0.10, 0.0, 0.0, (248, 246, 240)),
    "prismacolor_wax": MediaProfile("prismacolor_wax", 0.82, 0.22, 2, 0.0, 0.20, 0.96, 0.0, (142, 42, 52)),
    "verithin_hard": MediaProfile("verithin_hard", 0.78, 0.88, 0, 0.0, 0.65, 0.70, 0.0, (42, 40, 44)),
    "col_erase_clay": MediaProfile("col_erase_clay", 0.55, 0.60, 2, 0.15, 0.45, 0.72, 0.0, (68, 92, 134)),
    "watercolor_pencil": MediaProfile("watercolor_pencil", 0.72, 0.52, 4, 0.0, 0.30, 0.82, 0.65, (44, 96, 132)),
}


def get_media_profile(name: str) -> MediaProfile:
    if name not in MEDIA_PROFILES:
        raise ValueError(f"Unknown media profile {name!r}; expected one of {tuple(MEDIA_PROFILES)}")
    return MEDIA_PROFILES[name]


def _box_blur_2d(arr: np.ndarray, radius: int) -> np.ndarray:
    r = int(radius)
    if r <= 0:
        return arr.copy()
    pad_x = np.pad(arr, ((0, 0), (r, r)), mode="edge")
    csum_x = np.cumsum(pad_x, axis=1, dtype=np.float64)
    csum_x = np.pad(csum_x, ((0, 0), (1, 0)), mode="constant")
    blur_x = (csum_x[:, 2 * r + 1 :] - csum_x[:, : -2 * r - 1]) / (2 * r + 1)

    pad_y = np.pad(blur_x, ((r, r), (0, 0)), mode="edge")
    csum_y = np.cumsum(pad_y, axis=0, dtype=np.float64)
    csum_y = np.pad(csum_y, ((1, 0), (0, 0)), mode="constant")
    blur_y = (csum_y[2 * r + 1 :, :] - csum_y[: -2 * r - 1, :]) / (2 * r + 1)
    return blur_y.astype(np.float32)


class FiveElementsShader:
    """Renders Lee Hammond's Five Elements of Shading with 'edges, not outlines'."""

    def __init__(
        self,
        light_dir: Sequence[float] = (-0.55, -0.60, 0.58),
        paper_tone: float = 246.0,
        ambient_bounce: float = 0.22,
    ) -> None:
        v = np.array([number(c, "light") for c in light_dir[:3]], dtype=np.float64)
        norm = float(np.linalg.norm(v))
        if norm < 1e-6:
            raise ValueError("light_dir must be non-zero")
        self.light_dir = v / norm
        self.paper_tone = clamp(paper_tone, 180.0, 255.0)
        self.ambient_bounce = clamp(ambient_bounce, 0.05, 0.45)

    def render_sphere_study(
        self,
        size: int = 384,
        *,
        media: str = "graphite_2b",
        apply_tortillion: bool = True,
        lift_highlight: bool = True,
        paper_grain: float = 0.04,
        paper_type: str = "bristol_smooth",
    ) -> tuple[Image.Image, dict[str, Any]]:
        n = int(clamp(size, 128, 768))
        profile = get_media_profile(media)
        tooth_mult = 1.0 if paper_type == "bristol_smooth" else 2.2

        yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
        cx, cy = n * 0.48, n * 0.46
        rad = n * 0.27
        dx = (xx - cx) / rad
        dy = (yy - cy) / rad
        r2 = dx * dx + dy * dy

        bg_grad = 228.0 - 42.0 * (1.0 - xx / max(n - 1, 1))
        img_luma = bg_grad.copy()

        cs_cx = cx - self.light_dir[0] * rad * 0.95
        cs_cy = cy + rad * 0.96
        cs_dist = ((xx - cs_cx) / (rad * 1.18)) ** 2 + ((yy - cs_cy) / (rad * 0.28)) ** 2
        cast_mask = np.clip(1.0 - cs_dist, 0.0, 1.0) ** 1.35
        img_luma = img_luma * (1.0 - 0.88 * cast_mask) + 18.0 * (0.88 * cast_mask)

        nz = np.sqrt(np.maximum(0.0, 1.0 - r2))
        ndotl = dx * self.light_dir[0] + dy * self.light_dir[1] + nz * self.light_dir[2]
        diffuse = np.clip(ndotl, 0.0, 1.0)
        terminator_band = np.exp(-((ndotl + 0.18) / 0.26) ** 2)

        bounce_dir = np.array([0.25, 0.85, 0.45])
        bounce_dir /= np.linalg.norm(bounce_dir)
        ndotb = np.clip(dx * bounce_dir[0] + dy * bounce_dir[1] + nz * bounce_dir[2], 0.0, 1.0)
        reflected = self.ambient_bounce * ndotb * np.clip(-ndotl + 0.35, 0.0, 1.0) * (1.0 - 0.55 * terminator_band)

        half_v = self.light_dir + np.array([0.0, 0.0, 1.0])
        half_v /= np.linalg.norm(half_v)
        spec = np.clip(dx * half_v[0] + dy * half_v[1] + nz * half_v[2], 0.0, 1.0) ** 26

        sphere_val = (
            0.16
            + 0.72 * (diffuse ** 0.82)
            - 0.14 * terminator_band
            + reflected
            + (0.28 * spec if lift_highlight else 0.0)
        )
        sphere_luma = np.clip(sphere_val, 0.07, 1.0) * self.paper_tone

        edge_alpha = np.clip((1.0 - np.sqrt(np.maximum(r2, 0.0))) * rad * 0.75, 0.0, 1.0)
        img_luma = img_luma * (1.0 - edge_alpha) + sphere_luma * edge_alpha

        if paper_grain > 0.0:
            rng = np.random.default_rng(7501)
            tooth = rng.normal(0.0, 255.0 * paper_grain * profile.grain_sensitivity * tooth_mult, size=(n, n))
            img_luma = np.clip(img_luma + tooth, 12.0, 252.0)

        if apply_tortillion and profile.blend_radius > 0:
            blended = _box_blur_2d(img_luma.astype(np.float32), max(1, profile.blend_radius // 2))
            img_luma = 0.65 * img_luma + 0.35 * blended

        t = np.clip(img_luma / 255.0, 0.0, 1.0)
        dark_rgb = np.array(profile.default_rgb, dtype=np.float64)
        paper_rgb = np.array([248.0, 246.0, 240.0], dtype=np.float64)
        rgb = dark_rgb[None, None, :] * (1.0 - t[:, :, None]) + paper_rgb[None, None, :] * t[:, :, None]
        out_img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")

        report = {
            "method": "Lee Hammond Five Elements of Shading (Edges, Not Outlines)",
            "media": profile.name,
            "paper_type": paper_type,
            "tortillion_pass": apply_tortillion,
            "kneaded_eraser_lift": lift_highlight,
            "value_range": {"min_luma": round(float(img_luma.min()), 2), "max_luma": round(float(img_luma.max()), 2)},
            "elements": ["full_light", "halftone", "shadow_edge", "reflected_light", "cast_shadow"],
        }
        return out_img, report


def value_map_from_image(
    image: Image.Image,
    *,
    apply_tortillion: bool = True,
) -> tuple[Image.Image, dict[str, Any]]:
    """Quantize ANY reference image into Lee Hammond's 5-Box Value Scale (#1..#5).

    Produces a tone-against-tone value study with distribution statistics for
    direct integration with ``living_pen.story_painter`` and ``video_repaint``.
    """
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if apply_tortillion:
        gray = _box_blur_2d(gray, 1)

    # Map continuous luma [0..255] -> 5 discrete Hammond value boxes (#1..#5)
    bins = np.array([68.0, 114.0, 164.0, 216.0], dtype=np.float32)
    box_idx = np.digitize(gray, bins) + 1  # values 1..5
    lut = np.array([0, 18, 64, 128, 192, 246], dtype=np.uint8)
    quantized = lut[box_idx]

    # Soft tone-against-tone edge blend (no harsh outline)
    if apply_tortillion:
        soft = _box_blur_2d(quantized.astype(np.float32), 1)
        out_arr = np.clip(0.72 * quantized + 0.28 * soft, 0, 255).astype(np.uint8)
    else:
        out_arr = quantized

    # Warm paper graphite tint
    t = out_arr.astype(np.float32) / 255.0
    rgb = np.stack([22 + 226 * t, 22 + 224 * t, 24 + 216 * t], axis=-1).astype(np.uint8)
    hist = {f"box_{k}": round(float((box_idx == k).mean()), 4) for k in range(1, 6)}
    return Image.fromarray(rgb, mode="RGB"), {
        "method": "Hammond 5-Box Reference Value Map",
        "size": [image.width, image.height],
        "value_distribution": hist,
        "has_full_value_range": (hist["box_1"] > 0.01 and hist["box_5"] > 0.01),
    }


class PuzzlePieceTrainer:
    """Lee Hammond's numbered puzzle-box deconstructor (pp. 8-9) to bypass symbolic memory."""

    @staticmethod
    def build_puzzle_sheet(
        image: Image.Image,
        *,
        cols: int = 10,
        rows: int = 7,
        upside_down: bool = True,
        scramble: bool = False,
        seed: int = 7601,
    ) -> tuple[Image.Image, dict[str, Any]]:
        c = int(clamp(cols, 3, 12))
        r = int(clamp(rows, 3, 10))
        src = image.convert("RGB")
        if upside_down:
            src = src.rotate(180)
        cw = max(16, src.width // c)
        ch = max(16, src.height // r)
        src = src.resize((cw * c, ch * r), Image.Resampling.LANCZOS)

        tiles = []
        for ry in range(r):
            for cx in range(c):
                tiles.append((ry * c + cx + 1, src.crop((cx * cw, ry * ch, (cx + 1) * cw, (ry + 1) * ch))))

        order = list(range(len(tiles)))
        if scramble:
            rng = np.random.default_rng(int(seed))
            rng.shuffle(order)

        out = Image.new("RGB", (cw * c, ch * r), (248, 246, 240))
        draw = ImageDraw.Draw(out)
        mapping = []
        for slot, idx in enumerate(order):
            orig_num, tile = tiles[idx]
            dx = (slot % c) * cw
            dy = (slot // c) * ch
            out.paste(tile, (dx, dy))
            draw.rectangle([(dx, dy), (dx + cw - 1, dy + ch - 1)], outline=(110, 130, 160), width=1)
            mapping.append({"slot": slot + 1, "original_box": orig_num})

        return out, {
            "method": "Hammond Puzzle-Piece Theory",
            "grid": [c, r],
            "total_boxes": c * r,
            "upside_down": upside_down,
            "scrambled": scramble,
            "mapping_sample": mapping[:10],
        }


class SurfaceTextureShader:
    """Procedural CPU surface studies from Hammond: reflective metal/glass & directional fur."""

    @staticmethod
    def render_reflective_cylinder(size: int = 320, *, material: str = "metal") -> tuple[Image.Image, dict[str, Any]]:
        n = int(clamp(size, 128, 768))
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float64)
        cx = n * 0.5
        half_w = n * 0.24
        u = (xx - cx) / half_w
        inside = (np.abs(u) <= 1.0) & (yy >= n * 0.14) & (yy <= n * 0.86)

        bg = np.full((n, n), 232.0, dtype=np.float64)
        # Sharp alternating high-contrast vertical reflections characteristic of chrome/glass
        if material == "metal":
            band = 0.5 + 0.48 * np.cos(u * math.pi * 2.8 + 0.4)
            highlight = np.exp(-((u + 0.35) / 0.08) ** 2) * 1.0
            dark_stripe = np.exp(-((u - 0.22) / 0.11) ** 2) * 0.92
            val = np.clip(0.35 + 0.45 * band + 0.65 * highlight - 0.62 * dark_stripe, 0.06, 1.0) * 248.0
        else:  # glass: transparent center, crisp dark + bright rim refractions
            rim = np.abs(u) ** 3.2
            spec = np.exp(-((u + 0.62) / 0.06) ** 2)
            val = np.clip(0.86 - 0.68 * rim + 0.30 * spec, 0.08, 1.0) * 248.0

        luma = np.where(inside, val, bg)
        arr = np.clip(luma, 10, 250).astype(np.uint8)
        rgb = np.stack([arr, arr, np.clip(arr.astype(np.int32) + 4, 0, 255).astype(np.uint8)], axis=-1)
        return Image.fromarray(rgb, mode="RGB"), {"material": material, "contrast_ratio": round(float(val[inside].max() / max(val[inside].min(), 1.0)), 2)}


def graphing_grid_plan(
    width: int = 512,
    height: int = 512,
    *,
    cell_px: int = 64,
    subdivide_focal: bool = True,
    upside_down: bool = False,
) -> dict[str, Any]:
    cell = int(clamp(cell_px, 16, 256))
    strokes: list[dict[str, Any]] = []
    guide_color = (120, 148, 184, 150)
    sub_color = (160, 182, 206, 110)

    for x in range(cell, width, cell):
        strokes.append({"stage": 1, "width": 1.2, "color": guide_color, "media": "col_erase_clay", "points": [[x, 0, 0.8], [x, height, 0.8]]})
    for y in range(cell, height, cell):
        strokes.append({"stage": 1, "width": 1.2, "color": guide_color, "media": "col_erase_clay", "points": [[0, y, 0.8], [width, y, 0.8]]})

    if subdivide_focal and cell >= 32:
        half = cell // 2
        fx0, fx1 = width // 4, (3 * width) // 4
        fy0, fy1 = height // 4, (3 * height) // 4
        for x in range(fx0 + half, fx1, cell):
            strokes.append({"stage": 2, "width": 0.8, "color": sub_color, "media": "col_erase_clay", "points": [[x, fy0, 0.6], [x, fy1, 0.6]]})
        for y in range(fy0 + half, fy1, cell):
            strokes.append({"stage": 2, "width": 0.8, "color": sub_color, "media": "col_erase_clay", "points": [[fx0, y, 0.6], [fx1, y, 0.6]]})

    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "shading_media_school", "topic": "graphing-grid", "cell_px": cell, "upside_down": upside_down},
    )


def hammond_feature_plan(topic: str, width: int = 512, height: int = 512) -> dict[str, Any]:
    cx, cy = width * 0.5, height * 0.5
    strokes: list[dict[str, Any]] = []

    def circle_pts(x0: float, y0: float, r: float, n: int = 24) -> list[list[float]]:
        return [[x0 + r * math.cos(2 * math.pi * i / n), y0 + r * math.sin(2 * math.pi * i / n), 0.7] for i in range(n + 1)]

    if topic == "nose-3sphere":
        r_main = width * 0.11
        r_side = r_main * 0.62
        strokes.append({"stage": 1, "width": 1.4, "color": (125, 145, 175, 150), "media": "col_erase_clay", "points": circle_pts(cx, cy, r_main)})
        strokes.append({"stage": 1, "width": 1.3, "color": (125, 145, 175, 150), "media": "col_erase_clay", "points": circle_pts(cx - r_main * 1.15, cy + r_main * 0.25, r_side)})
        strokes.append({"stage": 1, "width": 1.3, "color": (125, 145, 175, 150), "media": "col_erase_clay", "points": circle_pts(cx + r_main * 1.15, cy + r_main * 0.25, r_side)})
        strokes.append({"stage": 4, "width": 4.2, "color": (28, 28, 30, 220), "media": "ebony_pencil", "points": [[cx - r_main * 0.95, cy + r_main * 0.65, 0.9], [cx - r_main * 0.42, cy + r_main * 0.55, 1.0]]})
        strokes.append({"stage": 4, "width": 4.2, "color": (28, 28, 30, 220), "media": "ebony_pencil", "points": [[cx + r_main * 0.42, cy + r_main * 0.55, 1.0], [cx + r_main * 0.95, cy + r_main * 0.65, 0.9]]})
    elif topic == "lips-m":
        span = width * 0.30
        strokes.append({"stage": 2, "width": 2.2, "color": (82, 74, 76, 185), "media": "graphite_2b", "points": [
            [cx - span, cy, 0.6], [cx - span * 0.35, cy - span * 0.22, 0.9],
            [cx, cy - span * 0.12, 0.85], [cx + span * 0.35, cy - span * 0.22, 0.9], [cx + span, cy, 0.6],
        ]})
        strokes.append({"stage": 4, "width": 3.4, "color": (26, 24, 26, 235), "media": "ebony_pencil", "points": [
            [cx - span * 1.04, cy + 4, 0.8], [cx - span * 0.4, cy + 8, 1.0],
            [cx, cy + 12, 1.1], [cx + span * 0.4, cy + 8, 1.0], [cx + span * 1.04, cy + 4, 0.8],
        ]})
        strokes.append({"stage": 5, "width": 5.0, "color": (72, 68, 70, 145), "media": "tortillion_blender", "points": [
            [cx - span * 0.48, cy + span * 0.34, 0.7], [cx, cy + span * 0.40, 1.0], [cx + span * 0.48, cy + span * 0.34, 0.7],
        ]})
    elif topic == "eye-catchlight":
        w_eye, h_eye = width * 0.28, height * 0.11
        upper = [[cx - w_eye + 2 * w_eye * (i / 16), cy - h_eye * math.sin(math.pi * i / 16), 0.7 + 0.4 * math.sin(math.pi * i / 16)] for i in range(17)]
        lower = [[cx - w_eye + 2 * w_eye * (i / 16), cy + h_eye * 0.72 * math.sin(math.pi * i / 16), 0.55] for i in range(17)]
        strokes.append({"stage": 3, "width": 3.6, "color": (22, 22, 24, 240), "media": "ebony_pencil", "points": upper})
        strokes.append({"stage": 3, "width": 1.8, "color": (70, 68, 72, 185), "media": "graphite_2b", "points": lower})
        strokes.append({"stage": 4, "width": 2.4, "color": (44, 44, 48, 220), "media": "graphite_2b", "points": circle_pts(cx, cy - 2, h_eye * 0.82)})
        strokes.append({"stage": 4, "width": 4.5, "color": (16, 16, 18, 250), "media": "ebony_pencil", "points": circle_pts(cx, cy - 2, h_eye * 0.36)})
        strokes.append({"stage": 5, "width": 6.0, "color": (248, 246, 242, 255), "media": "kneaded_eraser", "points": [[cx - h_eye * 0.28, cy - h_eye * 0.25, 1.0], [cx - h_eye * 0.16, cy - h_eye * 0.16, 1.0]]})
    elif topic in ("hair-band", "surface-fur"):
        density = 11 if topic == "surface-fur" else 7
        for i in range(-density, density + 1):
            x_base = cx + i * (width * 0.26 / density)
            curve = math.sin(i * 0.32) * (12.0 if topic == "surface-fur" else 18.0)
            strokes.append({"stage": 4, "width": 1.8 if topic == "surface-fur" else 2.4, "color": (32, 30, 34, 215), "media": "graphite_2b", "points": [
                [x_base, height * 0.16, 1.1], [x_base + curve * 0.5, height * 0.32, 0.8], [x_base + curve, height * 0.43, 0.22],
            ]})
            strokes.append({"stage": 4, "width": 1.8 if topic == "surface-fur" else 2.4, "color": (32, 30, 34, 215), "media": "graphite_2b", "points": [
                [x_base + curve, height * 0.56, 0.22], [x_base + curve * 0.7, height * 0.70, 0.9], [x_base + curve * 0.3, height * 0.84, 1.0],
            ]})
    else:
        raise ValueError(f"Unsupported Hammond feature topic {topic!r}")

    return compile_plan_compat(
        width=width,
        height=height,
        strokes=strokes,
        metadata={"school": "shading_media_school", "topic": topic},
    )
