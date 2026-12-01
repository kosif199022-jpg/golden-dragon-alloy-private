# Disney study — first verified batch (2026-12-01)

Source: owner-supplied Frank Thomas and Ollie Johnston, The Illusion of Life: Disney Animation, 546-page PDF. SHA256: 35f004626f759b9d676937ceea5517b35cb23c9919ad4da4b8f5e3bcc52a429d. Local full-file text-layer inventory: 199862 regex word tokens, 495 pages with extracted words, 51 without. OCR errors are possible; this is not evidence of semantic reading of every word or illustration. No book text or images committed.

Physical PDF chapter starts (not printed numbering):
12 Art Form; 28 Early Days; 46 Principles; 70 Discovery; 92 Cartoon Comes of Age; 118 Appeal and Dynamics; 140 Hyperion; 158 Burbank; 184 Procedures; 242 Screen; 284 Sounds; 302 Follow-up; 318 Live Action; 366 Story; 392 Character Development; 440 Expressions and Dialogue; 472 Acting and Emotions; 508 Other Types and Future. Back matter separately requires review.

Chapter 3 pages 46–68 were selectively studied, including bouncing-ball diagrams on page 50. Twelve original mathematical exercises implement narrow measurable proxies for the twelve principles, not complete artistic mastery. Each first attempt fails, a third candidate passes, and two additional scale conditions pass (some metrics are scale invariant). 36 attempts, 24 scale checks. Four unit-test methods passed locally; 72 teacher frame plans compiled; CLI approved exclusive-write check passed. A separate Pillow/FFmpeg comparison rendered 72 frames, 3 seconds, 720x480; decode passed. First attempt projected area deviation 22%, corrected deviation ~2.22e-16; endpoint contact error 8.58 px to 0 px. This is not a native-rendered movie. ZIP and per-page index remain local conversation artifacts.

## Commands
```
python rose.py pen disney-study report --out report.json --approve-write
python rose.py pen disney-study ball --frame 20 --out ball.json --approve-write
python rose.py pen teacher ball.json --out ball.png --approve-write
python -m unittest test_disney_study -v
```

## Study protocol
Review source text and diagrams, state the lesson objective in original notes, set meaningful constraints, implement a drawing, record failed attempts and correction, test unseen poses/characters, require visual review, then integrate the capability into the scene runtime. A passing proxy cannot substitute for artistic assessment. Never record unreviewed pages as mastered. No actual autonomous learning, model weight training, 107-engine production or Disney-quality claim. Full repository CI and main integration remain pending.
