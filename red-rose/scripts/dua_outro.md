# dua_outro.py: the «تابعني على تيك توك» outro for every dua reel

The owner's standing rule: «آخر المقطع يظهر حسابي بموشن جرافيك احترافي واطلب من المشاهدين متابعتي على التيك توك».
This tool adds a 3-second motion-graphics outro (avatar, name, handle, CTA, follow tap) to the end of a dua reel.
It never re-encodes the reel: the reel's video and audio packets are copied byte for byte.

Needs: Python 3 with numpy, scipy, OpenCV and Pillow built with libraqm (for Arabic shaping), plus ffmpeg and ffprobe.

## Usage

```bash
S=red-rose/scripts/dua_outro.py
# 1) once: cut the circular avatar from the profile screenshot (private file, stays in /home/user/rr-lib/brand)
python3 $S avatar            # -> /home/user/rr-lib/brand/elkosif_avatar.png (600x600 RGBA)

# 2) every reel: render a matching outro, join it by stream copy, verify, look at it
python3 $S append --video reel.mp4 --out reel_with_outro.mp4 [--seconds 3.0] [--tap 1.9] [--workdir DIR]
python3 $S verify --video reel.mp4 --out reel_with_outro.mp4      # exit code 0 = passed
python3 $S sheet  --video reel_with_outro.mp4 --out contact.png    # 12 frames: reel last, join, outro

# outro alone (on a dark gradient, or on the blurred last frame of --bg)
python3 $S render --out outro.mp4 [--seconds 3.0] [--fps 30] [--size 1080x1920] [--bg frame.png|video.mp4]
```

Common options are `--avatar`, `--name "Mahmoud Elkosif"`, `--handle @elkosif` and `--fonts-dir` (defaults to the rr-lib font library).
`append` also takes `--level-db`, the outro sound's peak level (default −17 dBFS).

## What `append` does

1. **Probe the reel:** size, fps, pix_fmt, colour tags, video timescale, the x264 settings from the SEI, and the AAC AudioSpecificConfig.
2. **Read the last two frames.** It estimates the reel's last camera move (rotation and scale, using ORB and RANSAC) so the outro whip continues it.
   - For example, a reel that ends mid-spin keeps spinning and eases out into the blur.
3. **Render 90 frames.**
   - The foreground is drawn at 2× and box-downsampled.
   - The background is the reel's last frame: blurred (σ 34), darkened ×0.40, with a vignette, so it keeps the reel's colour mood.
   - The frames are encoded with x264 CRF 16, preset slow, using the reel's pix_fmt, colour tags, keyint and timescale.
   - **The outro's H.264 parameter sets (avcC) must equal the reel's**, or the join is refused. This holds for reels from our x264 pipelines.
4. **Make the audio.**
   - The sound is synthesized with numpy: a soft whoosh, a soft pop when the avatar lands, a faint shimmer, and a click with a two-note chime (E6 then B6) on the tap. No music and nothing downloaded.
   - It is encoded as AAC-LC at the reel's AAC core configuration (for HE-AACv2 44.1 kHz stereo, the core is 22.05 kHz mono).
   - It is placed on the reel's audio timescale so that it starts on the exact tick where the reel's audio ends.
5. **Join** with the concat demuxer, `-c copy -copyts`. The reel's AAC priming edit list is kept.

## Timing (defaults: 3.0 s at the reel's fps; the tap is at 1.9 s)

| s | What happens |
|---|---|
| 0.00–0.40 | Whip: the reel's last move continues, with motion and zoom blur, then resolves into the blurred, darkened last frame (slow push-in after). |
| 0.26–0.9 | The avatar pops in on a spring with overshoot, over a soft shadow. |
| 0.32–0.95 | The ring (cyan #25F4EE ↔ pink #FE2C55 conic gradient with a glow) draws on, then keeps rotating slowly. |
| 0.55–1.25 | «Mahmoud Elkosif» rises letter by letter. |
| 0.78–1.25 | The TikTok-style note pops in: drawn as vectors, a white note with cyan and pink ghosts that settle. «@elkosif» follows letter by letter. |
| 0.95–1.4 | The counter line «متابع 726K» appears. |
| 1.0–1.7 | «تابعني على تيك توك» rises word by word, right to left. Shimmer sweeps at 1.55–2.15 and 2.35–2.95 (the second is softer). |
| 1.2–1.7 | «لو الدعاء لمس قلبك» appears with a drawn white heart (a heartbeat at 1.62 and again on the tap). |
| 1.25–1.7 | The «Follow \| متابعة» pill (#FE2C55) springs in. |
| 1.28–1.82 | The hand arrives. |
| 1.9 | **The tap:** the button presses and rebounds, with a ripple and a heart burst. |
| 1.9–2.2 | The button morphs to grey «✓ تمت المتابعة». The avatar's «+» badge flips to ✓, and the counter rolls 726K → 726.1K → 726.2K → 726.3K. |
| 1.9–2.2 | The hand leaves. |
| ≈2.2–3.0 | **Hold** (≥0.8 s). Only the slow ring rotation, the soft shimmer and the motes move. |

**Safe area (at 1080×1920):** content spans y ≈ 370 (ring top) to 1432 (button bottom), and x ≈ 90–990.

## Fonts (from the rr-lib library)

| Font | Used for |
|---|---|
| Somar Sans ExtraBold | The name and the button text |
| Somar Sans Bold | The handle, the counter and the sub line |
| Lama Sans ExtraBold | The CTA |

All text is shaped with libraqm and set right to left. Arabic words are animated as whole words, never split letters.

## What `verify` checks

- **`audio_packets_md5`, `video_packets_md5`:** the reel's packets are byte-identical at the head of the output.
- **`audio_extradata_kept`:** the reel's AAC config (for example HE-AACv2) is kept.
- **`decode_errors`:** a full decode gives 0 errors. See the known message below.
- **`format_match`:** size, fps, pix_fmt and colour tags match the reel.
- **Durations:**
  - `video_duration`: output = reel + outro frames.
  - `outro_length`: the outro is the requested length.
  - `audio_duration`: the audio ends within 0.1 s of the video.
- **`join_av_drift`:** the outro's video starts exactly at the reel's video end, its audio starts exactly at the reel's audio end, and the A/V offset is unchanged (each within 1 frame).

### Known message

FFmpeg has no HE-AAC encoder, so the outro's AAC frames carry no SBR or PS data. Under the reel's HE-AACv2 config, FFmpeg logs `No quantized data read for sbr_dequant.` once, on the outro's first audio frame. That frame is encoder priming silence.

After that message FFmpeg turns SBR off (a defined recovery in aacsbr.c) and decodes cleanly. `verify` reports this as `sbr_turnoff_messages: 1`; any other message fails the check.

The reel's decoded audio is sample-identical. The outro decodes as band-limited (core 22.05 kHz, up to 11 kHz) and slightly widened stereo, because PS stays applied with its last parameters.

If `fdkaac` is ever installed, a true HE-AACv2 outro segment would remove the message. That path is not implemented.
