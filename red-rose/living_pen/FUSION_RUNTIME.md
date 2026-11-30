# Living Pen Fusion — native integration checkpoint
Base: red-rose-pen-video-repaint, 58ab3dd346b082d77f15524e2e23669a2363d342. Experimental, not a stable release.

## Unified executable route
From red-rose, in a dedicated Python venv:
```bash
python rose.py pen bootstrap --profile repaint
python rose.py pen fusion scene living_pen/sample_fusion_scene.json --out new-scene.mp4 --approve-write
python -m unittest test_pen_fusion_runtime test_magic_ink test_japanese_art test_pen_bootstrap test_video_repaint test_story_workflow -v
```
Modes: reference-image, reference-video, stroke, media, japan-art, motion-plan, scene.
The existing CLI commands remain available, including Academy, Japanese notation, story-plan/replay. Explicit registry adapter pen.fusion accepts mode/source/output with existing write approval. No private media, external model or runtime calls. The scene mode uses Magic Ink articulated joints and analytic spring, Japanese art motif, positive bilinear attachment cage, seeded rain, procedural guide raster, existing Numba swept-nib five-pass painting, FFmpeg encode and exact count/full-decode QA. Guide is a simplified 2D mannequin, not semantic text-to-animation or a full character model.

## Evidence (Windows local, pre-commit source)
39 focused tests passed, no skips after installing Numba 0.68.1 and llvmlite 0.50.0 in existing isolated lab (Python 3.12.10). Includes deterministic repaint, six-frame audio mux fixture, 12-frame procedural scene fixture. Sample CLI: 72 frames, 360x640, 24fps, 3s, 1,650,729 marks, pre-encode mean absolute error 1.5492/255 relative to procedural guide, no audio. FFprobe and full decode passed; middle frame visually inspected: flat stylized mannequin, not studio-quality character. No comparison to Disney quality.

Baseline/overlapping full regression run (not exact final head): 1835 tests, 15 failures, 1 error, 3 skips. Registry count and generated catalogue drift, routing freeze hash, release independence/portable audit, performance budgets and cross-shell cleanup. Do not change frozen hashes or counts just to make tests pass. Reconcile release gates and V69 dua source/approval protections (#76), incompatible art schema (#78), and stacked PRs #79/#85-88. Re-run clean exact-head full suite before promotion.

## Source-to-native map
Python/Pillow/NumPy/OpenCV/Numba/FFmpeg: executed in this pipeline. SATySFi-inspired adaptive curves, Pa++ern-inspired arc-length stitches, Viscuit-inspired bounded local deformation: existing original Japanese art code reused, not the original language interpreters. Taichi/SeExpr-inspired spring/parametric logic: native CPU analogue, no GPU runtime in this path. AnimeEffects-inspired attachment principle: existing cage warp; no imported source. HSP/Kuin/Nadesiko/Dolittle and all other named technologies remain classified in GLOBAL_LANGUAGE_LEDGER.md. Ruby Chick V6 in red-rose-outputs remains separate; port its palm contact, walking and scene validation in a later reviewed native batch, not an external mandatory runtime. C++/Rust/GLSL/WGSL/VRM/Blender/OpenToonz and other research runtimes are not executed here. General temporal tracking, semantic face/cloth rig, independent two-character scene production, real-song QA for generated scenes, GPU parity and all-languages integration remain incomplete.

## Release decision
No main merge; no full release certification. Keep the sample video local and the reproducible JSON in version control. Historic manifests/freeze remain intact pending approved regeneration on fully reconciled branch.
