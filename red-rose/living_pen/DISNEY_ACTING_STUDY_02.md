# Disney acting study 02 — source-grounded original exercises
Source: supplied The Illusion of Life PDF, 546 pages, SHA256 35f004626f759b9d676937ceea5517b35cb23c9919ad4da4b8f5e3bcc52a429d. Numbers below are physical PDF pages. Selected passages on 24 pages were reviewed for this batch; not complete semantic coverage. No source text or illustrations copied into Git.
- 284–286: emotional music and coordinated animation/beat planning. Implement exact rational beat grid; mood scoring remains artistic.
- 318–320: observe reference action, interpret rather than trace, preserve character-specific proportions. Implement 2D directional retarget; full anatomy/weight still pending.
- 366–367: simple central story, avoid unrelated additions. Story checks proposed, not implemented.
- 392–394: personality determines proportions, stance and reaction. Distinct attitude profiles, not complete characterization.
- 440–446: body/face coherence, clarity, changing eye shape, directed pupil and blink, avoid inbetween jitter. Implement gaze shift and held body attitude, rectangular framing proxy and original portrait teacher plans.
- 472–477: motivated acting, restrained movement when appropriate, expressive held poses and separate story/staging/acting. Implement low-motion pose proxy. No automatic artistic quality judgment.
Local isolated tests: 9/9, 192 teacher plans compiled, 4000 beat timing checks at four tempos within half frame. Five deliberately faulty baselines corrected against explicit numerical thresholds: gaze hold range .11994 to 0; minimum aperture 1 to .03; shoulder channel conflict .24 to 0; head range .31825 to .025; beat drift after 119 intervals 58.197 to .197 frames. These are synthetic fixtures, not measured professional performances.
Independent original schematic Pillow/FFmpeg comparison: 96 frames, 24 fps, 4 seconds, 960x540, full decode pass; not full Living Pen brush rendering. Page ledger and sample media delivered separately, not committed. 107-engine production, review of remaining pages and exact-head CI are not certified.

Run from red-rose:
```
python -m unittest -v test_disney_acting
python rose.py pen disney-acting report --out report.json --approve-write
python rose.py pen disney-acting portrait --frame 40 --frames 96 --out portrait.json --approve-write
python rose.py pen teacher portrait.json --out portrait.png --approve-write
```
