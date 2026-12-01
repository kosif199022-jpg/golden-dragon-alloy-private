# Animation academy — eight supplied reference PDFs

Original engineering exercises, not book reproductions. Pages refer to PDF order in the supplied copies. The book principles and the implementation choices are distinct. The eight PDFs contain 2,254 physical pages in total; only selected sections have been examined in this batch.

| Reference | Inspected source pages | Engineering translation |
|---|---|---|
| Christopher Hart, Drawing on the Funny Side of the Brain | 12–25 | Stable head identity under yaw and adjustable exaggeration |
| Gottfried Bammes, The Complete Guide to Anatomy for Artists & Illustrators | 149–151 (printed 146–148) | Weighted center of mass and 1D support margin |
| Lorna Scobie, 365 Days of Drawing | 2–7 | Original 365-slot practice schedule with five categories and five difficulty tiers |
| Gottfried Bammes, Complete Guide to Life Drawing | 12–23 | Construction, proportions and static balance as checks |
| Sketching Manga-Style Vol.1 | 12–25 | Head construction and consistent landmarks |
| Lee Hammond's Big Book of Drawing | 5–16 | Reference-grid transfer, four form tones plus separate ground shadow in study |
| Frank Thomas and Ollie Johnston, The Illusion of Life | 46–67 | Volume-preserving squash/stretch, eased arcs, anticipation, overshoot, secondary motion |
| TOON Guide | 3–5 | Deterministic part-local texture marks |

## Run
From red-rose:
```
python rose.py pen animation-study --frame 35 --frames 72 --out study.json --approve-write
python rose.py pen teacher study.json --out study.png --approve-write
python -m unittest test_animation_academy -v
```

The first command compiles a normalized teacher plan through the existing description_plan compiler before approved, exclusive file creation. The second is the existing renderer route. Local isolated verification used the existing compiler source: ten numeric unit tests, all 72 teacher frames compiled, CLI subparser and overwrite check. Full checkout/renderer/CI and Windows owner-device tests remain unverified. No new 107-engine native execution or film completion claim.

## Scope limits

The support calculation is a one-dimensional static approximation, not dynamic biomechanics. The head model is sparse orthographic landmarks, not a finished character model or true occlusion mesh. Tone bands are illustrative, not physical global illumination. The 365-slot schedule repeats five exercise families with difficulty labels; it is not 365 independently implemented lessons or automated training. The moving-volume exercise is not a finished cinematic scene. Existing motion_school.py (turtle language) is preserved. Next, connect verified channels to existing rigged scenes and execute native workforce ablation in actual shots before promoting to main.
