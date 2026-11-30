"""Five-Books Master Pipeline (V76 Deep Integration Engine).

Connects ALL FIVE books into a single end-to-end deterministic CPU pipeline
aligned with ``red-rose/living_pen/PRIMARY_DRAWING_METHOD.md`` (stages 1..5):
1. Book 4 (Lorna Scobie): Extracts 5-color swatch palette + monochrome wash tier.
2. Book 1 (Lee Hammond): Quantizes reference to 5-Box Value Map (edges, not outlines).
3. Book 2 (Sketching in Manga): Generates Circle-and-X + Seeking Lines + Speed Lines.
4. Book 5 (Gottfried Bammes): Validates Contrapposto & Shoulder-Girdle biomechanics.
5. Book 3 (Christopher Hart): Validates 180-degree camera & black-mass readability.

Outputs both a 5-stage progressive replay contact sheet (Stages 1..5) and a
complete JSON diagnostic report.
"""

from __future__ import annotations

from typing import Any

from PIL import Image

from .cartoon_cinematography_school import CameraDirector
from .core_compat import render_plan_cpu
from .daily_practice_curriculum import extract_palette_swatches, monochrome_block_tone
from .life_anatomy_school import contrapposto_rig
from .manga_planning_school import circle_and_x_head
from .shading_media_school import FiveElementsShader, value_map_from_image


class FiveBooksMasterPipeline:
    """Unified multi-stage Living Pen V76 synthesizer & reference analyzer."""

    @staticmethod
    def analyze_reference_image(image: Image.Image) -> dict[str, Any]:
        """Run Hammond 5-Box Value Map + Scobie Palette Swatches + Hart Readability check."""
        val_img, val_report = value_map_from_image(image, apply_tortillion=True)
        palette = extract_palette_swatches(image, count=5)
        mono_img = monochrome_block_tone(image, base_hue_rgb=palette["swatches_rgb"][1] if len(palette["swatches_rgb"]) > 1 else (46, 92, 134))
        balance = CameraDirector.check_black_mass_balance(val_img)
        return {
            "value_map_image": val_img,
            "monochrome_wash_image": mono_img,
            "report": {
                "hammond_value_map": val_report,
                "scobie_palette": palette,
                "hart_black_mass_balance": balance,
            },
        }

    @staticmethod
    def render_five_stage_progression(
        *,
        emotion: str = "determination",
        jaw_type: str = "home_base",
        tile_size: int = 256,
    ) -> tuple[Image.Image, dict[str, Any]]:
        """Render a 5-panel progressive replay strip (Stages 1 -> 5) matching story-replay."""
        plan = circle_and_x_head(
            width=tile_size,
            height=tile_size,
            yaw_deg=18.0,
            pitch_deg=-5.0,
            jaw_type=jaw_type,
            stylization=1,
            emotion=emotion,
            include_seeking=True,
        )
        strip = Image.new("RGB", (tile_size * 5, tile_size), (248, 246, 240))
        for stage in range(1, 6):
            tile = render_plan_cpu(plan, max_stage=stage, supersample=2)
            strip.paste(tile, ((stage - 1) * tile_size, 0))
        balance = CameraDirector.check_black_mass_balance(strip)
        return strip, {
            "schema": "living-pen/story-v1-progression",
            "stages": [1, 2, 3, 4, 5],
            "emotion": emotion,
            "jaw_type": jaw_type,
            "black_mass_balance": balance,
        }

    @staticmethod
    def run_full_studio_check() -> dict[str, Any]:
        """Verify cross-book synergy across all 5 modules in a single deterministic pass."""
        sphere_img, sphere_rep = FiveElementsShader().render_sphere_study(size=256)
        ref_analysis = FiveBooksMasterPipeline.analyze_reference_image(sphere_img)
        rig_data, _ = contrapposto_rig(support_leg="right", weight_shift=0.82, arm_abduction_deg=65.0)
        shots = CameraDirector.build_shot_sequence((100, 300), (260, 300), tone="drama")
        return {
            "status": "ok",
            "hammond_sphere": sphere_rep,
            "reference_analysis": ref_analysis["report"],
            "bammes_contrapposto_girdle": rig_data["shoulder_girdle"],
            "hart_camera_sequence_valid": shots["rule_180_check"]["valid"],
        }
