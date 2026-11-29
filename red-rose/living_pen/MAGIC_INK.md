# Magic Ink / الحبر السحري — Living Pen V6

Owner decision: call the reference-guided storybook painting and soft articulated movement style "الحبر السحري" (Magic Ink). The drawing path is the existing primary Living Pen workflow: five coarse-to-fine passes, saved ordered marks, exact replay, visual inspection. Do not substitute generated images.

## Executable motion planning
```sh
python rose.py pen magic-ink side-step --seconds 5 --fps 24 --out dance.json --approve-write
python rose.py pen magic-ink stretch --out stretch.json --approve-write
python -m unittest test_magic_ink -v
```
Seven clips: idle, sway, side-step, arm-flow, stretch, squat, side-bend. Each produces explicit XYZ joints, left/right ground-contact flags, lean, and cloth/braid secondary offsets. The two-bone solver preserves lengths in XYZ, with projected knee depth; it rejects unreachable targets. Motion coordinates are illustrative rig units, not a fitted human skeleton. The secondary-motion solver is an exact critically damped scalar response for piecewise-constant targets (no numerical Euler stability restriction within the validated input range; target sampling is first-order hold approximation in time, not a cloth PDE). Tests check all 840 default pose frames, bone lengths, contact continuity, endpoints, deterministic output and explicit write/overwrite protection. The source draws on original V4/V5 experiments: Ruby choreography, C++ triangle deformation and springs, Python rendering; VEX, SeExpr, Taichi and HyperFun are research inspirations only. V6 native portable planner uses Python/NumPy, not these external runtimes.

## What is not implemented
JSON pose plans are not finished videos. General character skinning, automatic rig calibration, facial articulation, full turns, collision, music synchronization and physically simulated cloth remain future work. V5 local character-specific renderer was a separate experiment; its private texture and mark plan are not committed. No visual quality or studio-level claims from numeric tests. Catalogue status stays untested until a V6 rendered sample is reviewed. Preserve all prior approvals and mandatory dua runtime/font gates.

## Japanese art extensions
See `GLOBAL_LANGUAGE_LEDGER.md`. `pen japan-art` renders a native vector/stitch ornament with a bounded visual motion phase. This is a sample of shape-linked decoration, not a general clothing animation engine.
