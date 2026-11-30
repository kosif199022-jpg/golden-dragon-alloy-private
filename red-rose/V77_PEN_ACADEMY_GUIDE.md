# Living Pen Academy: lesson 01 (2026-11-28)
A first original parametric eye lesson using the native qalam renderer, no external models or assets. This is not a trained artist, anatomy certification, or Stage 2 media simulation. Educational progression: upper lid → lower lid → iris → pupil and concentric hatching → lid fold → lashes. Normalized eye width, sine arcs and circles; gaze offset bounded to ±0.08 of eye width. 512px canvas; 15 strokes at step 6, explicit timing, pressure and angle.

From red-rose:
```
python rose.py pen lesson eye --step 2 --out eye-outline.png --approve-write
python rose.py pen lesson eye --step 6 --gaze 0.05 --out eye.png --approve-write
python -X utf8 -W error::ResourceWarning -m unittest test_pen_academy_eye test_living_pen_v74 -v
```
No overwrite. Use a fresh output path. Tests cover stroke ordering, sampled containment, timing, bounds, deterministic PNG and visible non-background marks. Exact-head CI, owner visual review, real anatomy reference fitting, profile view and blinking remain pending. Local container cannot resolve GitHub hostname; no exact-checkout local execution claimed. Existing V69/V76 integration blockers are unchanged.

Curriculum roadmap: frontal eye → varied gaze and proportions → eyelid occlusion/blinking → profile/perspective → nose/mouth/ears → face proportions → head rotation/expression → anatomy and figure → colour/light/materials → inverse painting and mesh binding. Each lesson needs provenance, independent implementation, measurable checks, sample and owner review. Books and courses remain reference candidates until actually reviewed under their licenses; no copied content, no automatic training/promotion.
