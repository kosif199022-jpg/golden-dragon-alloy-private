# Mitch School — painted cartoon characters (Living Pen)

Native implementation of the step-by-step method in Mitch Leeuwe, *Mitch' Drawing Tips vol. 1* (2019).
Only paraphrased principles with page numbers live in the code (`mitch_school.PRINCIPLES`); the book,
its images and text stay private and never enter Git. The demo character (a baby dragon) is original.

## Commands
```bash
python rose.py pen mitch principles                                   # the 11 principles + critic questions
python rose.py pen mitch still   --out dragon.png --approve-write     # final painting + quality + style gate
python rose.py pen mitch process --out steps.png  --approve-write     # all 7 book steps on one sheet
python rose.py pen mitch stage --stage ink --out ink.png --approve-write
python rose.py pen mitch still --expression grumpy --tilt -6 --out g.png --approve-write
python rose.py pen mitch anim --frames 48 --fps 24 --out idle.mp4 --approve-write   # Disney idle loop
```
Stages: `action`, `construction`, `silhouette`, `ink`, `flat`, `values`, `final`.

## How it works
- Volumes are signed distance fields (ellipsoids, round cones), smooth-blended inside a group, hard-unioned
  between groups so overlaps get an ink line.
- Paint = "paint the sphere": wrapped light, cool saturated core shadow, warm terminator band, ground bounce,
  cool rim, specular, ambient occlusion, soft self shadow and a traced cast shadow on the ground.
- Ink = edges of groups and depth jumps; weight grows on the silhouette, the shadow side and the upper eyelid;
  line colour is a darker tone of the local fill (colour the lines).
- Details are hard strokes with the Living Pen nib (`story_painter.apply_mark`) placed on the 3D surface and
  occlusion-tested: catchlights, brows, mouth, teeth, nostrils, blush, belly plates, spots.
- Animation (`idle_pose`): squash and stretch breath, head follow-through, overlapping tail wave, blink,
  wing flap; frames render in parallel.

## Style-match gate
`style_match.py` measures 11 numbers on a finished character on a white page and compares them with the
interquartile band of 10 finished characters from the book (`MITCH_REFERENCE_STATS.json`, numbers only).
Passing means the colour/value/line character matches; it does not judge design appeal. A human look is
still required before calling a drawing done.
