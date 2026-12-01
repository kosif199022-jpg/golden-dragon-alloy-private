# dua_fast.py: fast compose pieces for dua reels

**Measured on:** dua-job7b (a 1092-frame, 1080×1920 reel with 24 text layers and 11 shots), on the same 4-core machine before and after.

| Stage | Before | After |
|---|---|---|
| Compose and encode (x264 CRF 16, preset slow) | 515.5 s | 146.8 s |
| Compare sheet | 119.3 s | 8.4 s |
| ECC camera, text tracks, font match, line masks | 300 s | 0 s (read from the cache) |

The output pixels match the old full-frame code within 1 level. This was checked on 8 frames with the same layers and the same grade parameters.

## Where the time went (cProfile of one 77-frame shot, old code: 85.9 s)
- **66 %** was `put()`. Every one of the 24 text layers is a full 1080×1920 float image. Each visible layer was warped, blurred and alpha-blended over the whole frame, every frame, even though a line covers about 5 % of the frame.
- **The camera warp (Lanczos4)**, the Lab grade and the clip/astype calls took most of the rest.
- **Workers were per shot, with 3 processes.** The 159-frame shot finished last on its own.
- **Grade parameters were stored rounded to 0.1**, which gives up to ±4–8 levels of difference. The new cache stores full precision.

After the change, one shot takes 17.9 s. What remains is the camera warp (about 33 ms per frame) and x264 slow (about 16 fps on 4 cores), which is now the floor.

## API
```python
import sys; sys.path.insert(0, 'red-rose/scripts'); import dua_fast as DF
lay = DF.Layer.from_png('L_line3.png' [, xcut, side])   # bbox crop, premultiplied, float32, built once
DF.put(img, lay, centre, s, dx, dy, op, blur)           # same maths as the full-frame put, done only in the box
for fr in DF.clip_frames(path, start_s, n, 1080, 1920): ...   # one ffmpeg decode, fps=30, Lanczos cover-scale, streamed
DF.source_frames(path, [idx...], W=None, H=None)        # many frames in one decode (for compare sheets and stats)
enc = DF.Encoder(out, 1080, 1920, 30); enc.write(u8); enc.close()   # raw BGR to x264 stdin (CRF 16 slow, BT.709)
grade = DF.LabGrade.from_json(p)    # {"clip_mean","gain","shift"}: an exact 256-entry Lab LUT
img = DF.cam_warp(fr, cur, prev, W, H)   # [scale, deg, dx, dy] with sub-frame motion blur (Lanczos4)
DF.run_parallel(fn, jobs, weights)   # longest job first, over every core (DF.nproc())
with DF.timed('compose', log): ...   # wall clock per stage
DF.cached('cam.json', fn, ...)       # json cache for font-match tables, vectors, ECC tracks and text tracks
```

## Rules for the next reels
1. **Cache every measurement in `work/`:** cam.json, ttrack_*.json, tracks_final.json, the match tables, vec_*.json and the full-precision grade. Re-renders and corrections then never run ECC or font matching again.
2. **Build each text layer once**, as an RGBA PNG at final scale, then use `Layer.from_png`.
3. **Pipe frames:** never write PNG frames to disk. Decode each clip once, and pipe to x264 stdin.
4. **Encode one segment per shot**, keyint=60 and min-keyint=1, and join them with concat `-c copy`. Mux the source audio with stream copy.
5. **Compare sheets** use `source_frames` with all the frame indices in one call. Calling ffmpeg once per frame cost 119 s.

The build example is `/home/user/dua-job7b/build/compose7b.py`, `compare7b.py` and `run_new.sh`.

## dua_outro.py changes in the same pass (output pixels identical; checked by decoding the old and new outros)
- **Ring geometry** is cached per scale.
- **The foreground** is premultiplied, downsampled and blended only inside its alpha bbox (PIL `getbbox`, aligned to SS).
- **Timing:** append on dua-job6 went from 14.0 s to 12.9 s. The rest is x264 slow, which shares the 4 cores, so it cannot be cut without changing the encode.
- **Join fix:** if the reel's audio ends before its video (HE-AACv2 at 44.1 kHz ends about 38 ms early), the outro's audio now starts on the reel's last audio tick.
  - Inside the outro file, the video starts at `lead` ticks.
  - The concat list joins the outro at the reel's audio end.
  - `verify` now expects the signed offset.
  - Result: `join_av_drift` gives audio gap 0 ms and drift 0 ms, where before the gap was 38 ms.
