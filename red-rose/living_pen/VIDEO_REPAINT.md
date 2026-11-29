# Living Pen — Magic Ink video repaint / إعادة الرسم بالفيديو
Native implementation: `living_pen/video_repaint.py`. Separate from text-to-image, semantic rigging and still-image story plans. Based on the locally demonstrated accelerated five-pass reference brush prototype; no user video or images committed.

## Run (from red-rose)
```bash
python rose.py pen bootstrap --profile repaint
python rose.py pen video-repaint input.mp4 --out new-output.mp4 --approve-write
python -m unittest test_video_repaint -v
```
If dependencies are absent, use an isolated venv and explicitly approve `python rose.py pen bootstrap --profile repaint --install --approve-install`. FFmpeg and FFprobe must already be on PATH. The native capability ID is `pen.video_repaint` with source/output/optional seed and external write approval. No network calls during rendering.

Five coarse-to-fine soft swept-nib passes on a fresh canvas; gradient-directed marks and seeded order shared across frames. Original input supplies geometry, colors, motion and first audio track. Numba accelerates the numerical loop. Audio is muxed separately and padded or trimmed to video duration; no -shortest frame loss. FFprobe counts frames and checks dimensions, FFmpeg decodes entire result before exclusive output creation. Limits: even dimensions, max 1920 per axis and 1.2 million pixels, up to 1800 frames and 60 FPS; intended for constant-rate local video. VFR detection is heuristic; no optical-flow tracking, semantic reconstruction or new motion. Report MAE before compression and actual stroke counts, not a quality certification.

Previous prototype demonstration (not this exact commit): 300 frames, 30fps, 10 seconds, 17,561,994 marks reported; original motion/audio preserved. New focused tests cover approval, no overwrite, CLI registration, deterministic stages and audio mux frame count. Exact-head CI and full regression pending; do not promote main before release gates. 
