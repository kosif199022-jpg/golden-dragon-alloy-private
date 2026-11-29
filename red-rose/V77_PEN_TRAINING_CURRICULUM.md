# Academy expanded curriculum — 2026-11-28
Owner supplied seven drawing education approaches from Golden Dragon v3.5.9. Treat this list as curriculum input, not as verified source content or code. The five original schools remain active.

| Approach | Native checkpoint | Further work |
|---|---|---|
| Basic forms and Loomis-inspired construction | Existing schematic facial lessons; new box exercise | Sphere/cylinder, head rotation, proportion and anatomy with reviewed sources |
| Observational drawing, inversion and negative spaces | Local upside-down tracing exercise | Negative-space masks, shape comparison, observation without tracing |
| Drawabox-style line and perspective practice | Original straight-line and parallel projection box exercises | Vanishing points, ellipse and perspective evaluation; not a reproduction of the course |
| Gesture | Invented action line and limb chains | Pose variation, timed exercises, anatomical constraints |
| Master studies | Existing trace and reference palette/proportion primitives | Authorized or public-domain images; composition, value and stroke analysis; no unauthorized source redistribution |
| Drawing from life | Local reference and landmark ruler | Camera capture with permission, perspective/lighting, repeatable reference checks |
| Atelier/Bargue-style measured drawing | Pairwise pixel distances and angles from supplied landmarks | Sight-size/comparative measurements, value studies and independent QA |

Do not present the right-hemisphere explanation as established neuroscience; use the actual observational exercises. Basic forms are broader than Loomis's head construction method. No book/course text or images imported. These are original exercise prototypes; not validated artistic or learning performance.

Commands: python rose.py pen exercise box --out box.png --approve-write (also gesture and line-control).
Focused tests: python -m unittest test_pen_training_school test_pen_schools test_pen_academy_coordinator -v.
Regression on e80b9d9 ran 1738 tests, errors=2, skipped=5; both errors caused by NumPy scalar trace duration rejected by strict teacher compiler. Fixed conversion to Python float at 3e6ab83; retest not yet confirmed. Do not weaken validation or test thresholds. Exact new-head CI and visual owner review pending.
