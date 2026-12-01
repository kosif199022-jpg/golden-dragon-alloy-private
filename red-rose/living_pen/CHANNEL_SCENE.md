# Channel Scene — nine native languages animate one ink shot (2026-12-01)

Until now the language academy produced verified curves (`pen language-lesson`) that no renderer consumed. `pen channel-scene` is that consumer: every lesson drives one Disney-principle channel of a small ink creature, drawn with the existing soft swept nib (`story_painter.apply_mark`) and encoded/decoded through FFmpeg.

```bash
python rose.py pen channel-scene --out shot.png --approve-write                     # middle frame, 360x640
python rose.py pen channel-scene --size final --fps 30 --frames 120 --out shot.mp4 --approve-write   # 1080x1920
python rose.py pen channel-scene --receipts receipts/ --out shot.mp4 --approve-write  # reuse saved <lesson>.json receipts
python -m unittest test_pen_channel_scene test_language_lab -v
```

| Channel | Lesson | Native runtime | Disney principle | What it moves |
|---|---|---|---|---|
| body.squash_stretch | squash | C (gcc) | squash and stretch | body scale, area preserved (sx·sy = 1) |
| hair.overlap | overlap | C++ (g++) | follow through / overlapping action | hair tuft lag, damped spring (ζ = 0.18) |
| body.anticipation | anticipate | Rust (rustc) | anticipation | pull back, then dash forward and settle |
| timing.slow_in_out | ease | TypeScript (bun) | slow in and slow out | camera pan (quintic smoothstep) |
| rod.follow_through | cast | JavaScript (node) | arcs | tail swing |
| face.blink | blink | Ruby | secondary action | eyelids |
| cloth.wind | gust | Go | secondary action | scarf flutter |
| water.splash | splash | Java | arcs | puddle droplets |
| camera.emphasis | camera | Python | staging | zoom push-in |

## Gates (all enforced in code)
- **Native or nothing:** a lesson whose runtime is missing fails the render; `--allow-missing` renders without it and lists it in `missing_channels`. Never a silent Python fallback.
- **Parity:** every native curve must match an independent Python reference within 1e-6, else the lesson fails. Saved receipts are re-hashed and re-checked before use.
- **Ablation:** before writing, each channel is muted and the shot re-rendered (12 even frames + that channel's peak frame). A channel with mean pixel change < 0.02 blocks export, so no channel is decorative.
- **Write gate:** `--approve-write`, new file only, temp dir then copy. MP4: H.264 High, CRF 17 preset slow, BT.709 tags, `+faststart`, ffprobe frame/size check and full decode.

## Evidence (this container: Linux, Python 3.13.18, NumPy 2.5.3, FFmpeg system build)
- All 9 lessons ran natively; parity errors ≤ 5e-10.
- 1080x1920, 30 fps, 120 frames (4 s), full decode passed, 31 s wall time. Ablation max mean |Δpx|: squash 6.26, overlap 0.61, anticipation 16.17, slow-in/out 24.93, tail 0.66, blink 0.36, wind 0.44, splash 0.41, camera 10.03.
- 10-frame contact sheet inspected by eye: squash at contact, stretch in flight, pull-back before the dash, blink mid-shot, droplets at the end.
- The fix found during this work: the ablation gate first blocked export because the blink lasts ~2 frames and fell between samples; the gate now also tests each channel at its peak frame.

## Limits (honest)
Stylised single-character study, not a general character rig. Hop height is the renderer's own parabola on the same 3-hop clock as the C curve. No audio, no lip sync. Small channels (blink, splash) are small by design; their effect is measured, not judged for taste. Owner review of the clip is still required before it counts as visually approved.
