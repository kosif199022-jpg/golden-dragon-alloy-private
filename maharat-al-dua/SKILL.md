---
name: maharat-al-dua
description: مهارة الدعاء - Rebuild any uploaded Arabic dua or azkar reel 1:1 at 1080x1920 with an automatic engine (scripts/dua.py) - every text, calligraphy, medallion, ornament and handle is measured, matched to a real font from the owner's 1,076-font library by IoU/SSIM or vectorised from a scale-aligned temporal matte, tracked frame by frame (scale, rotation, position, opacity) and redrawn crisp; shots, cuts, dips, dissolves and camera motion are measured and replayed; only the background clips change (fresh, unused, clean clips from the owner's dua library), the handle becomes @elkosif and the original audio is stream-copied. Every element must pass a white/black background test with zero stray pixels. Use whenever the user asks for مهارة الدعاء، ريل دعاء، دعاء، أذكار، تصميم ديني، دعاء يوم الجمعة، دعاء للأم، قلّد ريل الدعاء، غيّر فيديوهات الخلفية، dua reel, or uploads an Arabic dua/Islamic video.
---
# مهارة الدعاء (Maharat Al-Dua) v2 - the automatic rebuild engine

One command line, `scripts/dua.py`, rebuilds a dua reel. Nothing in it is tuned to one video: no hand-placed
coordinates and no per-video thresholds. Everything is measured from the source.

```
python3 -I -X utf8 scripts/dua.py analyze  SRC.mp4 WORK                  # shots, transitions, elements, tracks, mattes
#   -> read WORK/review/detect_sheet.jpg, fill text/role in WORK/elements.json   (the only manual step)
python3 -I -X utf8 scripts/dua.py build    WORK --fonts FONTS_ROOT           # font match / vector, sprites, white-black test
python3 -I -X utf8 scripts/dua.py clips-scan  CATALOG.json LIB_DIR [...]     # once per library (cached)
python3 -I -X utf8 scripts/dua.py clips-pick  CATALOG.json WORK [--prefer quran,incense] [--seed N]
python3 -I -X utf8 scripts/dua.py clips-sheet WORK                           # look at it: no text, logos, watermarks
python3 -I -X utf8 scripts/dua.py render   WORK OUT.mp4 [--limit 60 for a preview]
python3 -I -X utf8 scripts/dua.py qa       WORK OUT.mp4                      # every line must be ✅
python3 -I -X utf8 ../red-rose/scripts/dua_outro.py append --video OUT.mp4 --out FINAL.mp4 \
        --fonts-dir FONTS_ROOT --avatar <owner's private avatar png>         # RD_RULES §13.6 outro
python3 -I -X utf8 scripts/dua.py clips-commit WORK                          # after delivery: mark clips used
python3 -I -X utf8 scripts/dua.py bench    BENCH_DIR --fonts FONTS_ROOT      # regression benchmark (synthetic)
```

Needs: Python 3.10+, numpy, opencv-python, Pillow built with libraqm (Arabic shaping), fontTools, ffmpeg/ffprobe.
`FONTS_ROOT` = the unpacked `fonts-library-v1` (contains `library_index.json`, `files/`, `_extracted/`). The
index copy in `references/fonts_library_index.json` is used when the root has none. Fonts are never committed.

## How it works (what each stage measures)

1. **Shots and transitions** (`dua_engine/shots.py`): per-frame signals (luma, colour histogram distance, edge
   energy). Classifies `cut`, `dip_black`, `dip_white` (with the measured gain curve), `dissolve` (mix curve) and
   `fx` (blur curve). Camera motion inside each shot = masked ECC on the footage with the text masked out:
   `[scale, rotation, tx, ty]` per frame.
2. **Elements** (`analyze.py`): HUD elements (present across shots) from low temporal spread; per-shot lines from
   stable ink plus a vivid-colour term. Each one gets a reference frame and a crop on `review/detect_sheet.jpg`.
3. **Tracking** (`track.py`): ECC with the element mask, similarity motion (s, rot, tx, ty) per frame, a
   constant-velocity prediction, re-acquisition by template search, robust mask re-weighting. Opacity per frame:
   for outlined text from the inner/outer contrast (blur-aware), for unoutlined text from the ring mode. Fades,
   zooms, slides and pops are therefore reproduced from the measurement, not approximated.
4. **Scale-aligned temporal matting** (`matting.py`): all usable frames are warped to a 2x grid at the reference
   pose. Tier A = opaque frames near the reference scale, tier B = motion frames. The footage moves behind the
   text while the text stays put, so the per-pixel median and spread separate ink from background. That is
   what removes the white petal above the hamza and the gold specks around «يارب».
   - **Structural clean**: palette from core pixels only; fill = the brightest cluster with a real share.
   - **Outline**: detected per piece on a ring 2-3 px out; wall = the outline, and a flood fill from the border
     finds what is enclosed.
   - **What gets cut**: pieces not walled by the element's own outline; thin slivers hugging the outline from
     outside; background blobs glued through an outline gap and deeper than any real stroke.
   - **Unoutlined elements** (gold word): kept to the tracking prior and their own hue family.
   - **Shadow and fill**: the shadow is fitted parametrically (offset + blur + strength); the fill is flat or a
     linear gradient.
5. **Route per element** (`build.py`):
   - **font**: `fontmatch.py` shapes the exact text (RAQM, RTL) in every library font whose cmap covers it.
     - Coarse IoU at 64 px, then size/position refinement with soft IoU + SSIM; letter-spacing search for Latin.
     - Accepted when IoU >= 0.90, or >= 0.75 with a margin >= 0.15 over the next font.
     - The outline width is fitted to the extracted outer silhouette, so the text is re-typeset at any resolution.
   - **vector**: custom calligraphy, medallions, ornaments (موجة القلب) and text no font reaches. Steps: coverage
     → 4x contour → arc-length smoothing → Catmull-Rom Béziers. The SVG is saved; rendering uses 4x
     supersampling with area downsampling, so the output is sharper than an upscaled 720p crop.
   - **handle**: matched like text, then `@elkosif` is set in the same font, size, outline and colour, centred
     where the old handle was.
6. **White/black test**: every sprite is drawn on pure white and pure black (`review/white_black/<id>.png`) and
   checked for stray components. Any stray piece fails the build.
7. **Clips** (`clips.py`):
   - The library's own `_analysis.json` `text_share` (≤ 0.004) is the authority. The frame scanner (every 0.5 s
     over the whole clip) vetoes big captions, and is the only judge for libraries without a measurement.
   - `clips-pick` excludes everything in `references/dua_used_clips.json`, needs enough length for the shot,
     shuffles, randomises the trim and can prefer themes.
8. **Render** (`render.py`):
   - Clips are decoded with an ffmpeg Lanczos cover-crop to 1080x1920, and the measured camera curve is applied.
   - Transitions are replayed with their measured curves, and each sprite is drawn through its own track.
   - Encode: x264 CRF 16 slow, yuv420p, BT.709 tagged; audio `-c:a copy`; same frame count as the source.

## The reader step (Claude)

After `analyze`, open `WORK/review/detect_sheet.jpg` and edit `WORK/elements.json`:
- For each element, set `role`: `text`, `handle`, `ornament` or `drop`. A false detection is `drop`.
- `text`: write it exactly as in the source, tashkeel included.
- Spelling: clear spelling mistakes are fixed (RD_RULES §13) and listed in `fixes` as `"قبل ← بعد"`. Report
  them in the delivery.
- Ornaments and medallions keep `text` empty: they take the vector route.
- `route`: `auto`, or force it with `font` or `vector`.

## QA gates (nothing is delivered with a ❌)

`qa` writes `WORK/qa.json`, `review/side_by_side.jpg` (source | new at the middle of every shot) and
`review/crops300/`. It checks:
- 1080x1920; fps equals the source; full decode with 0 errors; frame count equals the source; AAC present.
- **Audio**: decoded PCM MD5 equal to the source.
- First frame not black.
- **Per element**: 0 stray pieces on white and on black, and silhouette IoU against the extracted original:
  ≥ 0.95 for vector; ≥ 0.90 for font (0.75 when the font won by a clear margin).

Look at `side_by_side.jpg` and the 300% crops yourself before delivering. Then come the §13 outro, the video page
(`tools/video-page/video_page.py build` / `hub-add` / `check`) and `clips-commit`.

## Benchmark (synthetic, `dua.py bench`, seed 7)

The benchmark source is 720x1280, 30 fps, 3 shots: a cut at 60 and a dip to black at 120 with a push-in. Its
traps:
- a screen-fixed white petal behind «اللَّهُمَّ»;
- moving gold specks around an unoutlined gold «يارب»;
- a sliding line, a zoom-in/out with a fade, a handle and a heart-wave ornament.

Last run:

| element | route | ground-truth font rank | font IoU | white/black stray | scale err max | opacity err |
|---|---|---|---|---|---|---|
| HUD «السبت» | font | 1 | 0.973 | 0 | 0.03 % | 0.03 |
| «اللَّهُمَّ في يوم السبت» (petal) | font | 1 | 0.917 | 0 | 0.81 % | 0.006 |
| gold «يارب» (specks, no outline) | font | 1 | 0.970 | 0 | 0.56 % | 0.06 |
| «غير أقدارنا إلى أجملها» | font | 1 | 0.822 | 0 | 0.05 % | 0.03 |
| handle → @elkosif | font | 1 | 0.944 | 0 | 0.07 % | 0.03 |
| heart wave ornament | vector | - | - | 0 | 0.01 % | 0.03 |

Transitions found: cut@60 and dip_black@121. End to end (pick → render → qa): all 18 QA lines ✅, with an
identical audio PCM MD5 and 180/180 frames.

## Gotchas

- Run `bench` after any change to `dua_engine/`. Every ground-truth font must stay at rank 1 and every stray count
  at 0.
- The source must be the original reel file. A screen recording adds UI and re-scales the text, and the matte
  then also captures the UI.
- An element visible in only 1-2 frames over a static background has no temporal evidence. The engine then uses
  the tracking prior; check its white/black PNG by eye.
- Fonts not in the library, such as hand-drawn calligraphy, take the vector route automatically. That is correct;
  do not force a "close" font. If neither route reaches the QA threshold, say so and ask (RD_RULES §13).
- The outro needs the owner's avatar (private, kept outside Git). `dua_outro.py verify` compares packet bytes:
  - ffmpeg's concat re-sends the (identical) SPS/PPS in-band at keyframes, so that one check can read ❌ while
    the decoded frames are identical.
  - Confirm with `ffmpeg -i OUT -map 0:v -f md5 -` against the first N frames of FINAL.
- Rights: the clips come from the owner's private library. Public posting is the owner's decision.
- `scripts/legacy/` holds the old Saturday-only scripts for reference. Do not use them.

## Delivery (Egyptian Arabic)

The delivery message includes:
- the video on its download page;
- the specs: 1080x1920, fps, frame count, untouched AAC;
- per element: font name or "vector";
- the spelling fixes (قبل ← بعد);
- the clips used;
- a one-line rights note;
- one copyable `text` block with the caption and hashtags.
