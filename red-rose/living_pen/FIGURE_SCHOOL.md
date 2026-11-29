# Living Pen Academy: figure construction

Original geometry exercises, not copies of art-course pages. Three topics, six cumulative stages each (18 stages).
- figure: standing front view with a stylized 7.5-head proportion, torso, arms, legs and construction guides. Not a universal anatomical ratio or pose rig.
- hand: palm construction, digit axes, joint guides, open-hand silhouette and creases. One illustrative pose, not a medical or anatomical accuracy benchmark.
- two-point: horizon, two vanishing points, projected line intersections, box edges, hatching. Straight segments are separate strokes to avoid rounding perspective corners.

Uses existing normalized teacher geometry, Catmull-Rom Stroke, Qalam and CPU renderer, no external runtime. Read-only plan construction; PNG write only through existing explicit approval gate.

```sh
python rose.py pen lesson figure --step 6 --out figure.png --approve-write
python rose.py pen lesson hand --step 6 --out hand.png --approve-write
python rose.py pen lesson two-point --step 6 --out perspective.png --approve-write
python -m unittest test_pen_figure_school -v
```

Local 8/8 focused tests passed, all 18 stage specs compiled, final images rendered and inspected. Exact tested source blob edf00afec571dcaf3ac2bb7a216103a3cde45e95, tests 27c00dd7ab82835fa59c325a4b686f1a8507015c. Existing dependencies checked by Git blob identity. Perspective intersections meet determinant absolute tolerance 1e-10; figure ratio is a chosen stylized template. Full CLI and repository regression on final head remain pending. This does not train a neural model or implement autonomous anatomy inference.
