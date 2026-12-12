# Dua reels, voices and lyric motion: the playbook (what we learned, 2026-11-23)

Read this first when the owner asks for: ريل دعاء، دعاء يوم …، دعاء ليلة الجمعة، دعاء الصباح، زي حساب
oaun / dxhmen، حلل حساب دعاء، أصوات الدعاء، مكتبة الأصوات، مقاطع بنترست للدعاء، موشن جرافيك لأغنية / كلمات أغنية.

Everything here was measured on real accounts, not guessed. Numbers: `agent/dua_style/presets.json`.

## 0. Owner standing rules for every dua reel (mandatory, override anything below)

These come from the owner and apply to **every** dua reel made with Red Rose, from any Claude account or place,
automatically and without asking him. Latest wins: rules of 2026-11-29 replace anything older that conflicts.

### 0.1 Text is REBUILT, never lifted (2026-11-29)
- Every on-screen text element (day name, Gregorian date, Hijri day and month lockup, any Latin line, every dua line,
  the handle) is re-typeset crisp and matched to the source exactly: shape, size, weight, colour, outline, shadow, gradient.
- First choice: find the font in the owner's font library (release `fonts-library-v1`, asset `fonts-library-v1.zip`,
  `library_index.json` inside) by pixel match: method in `agent/mimic/README.md`.
- No library font matches (e.g. a decorative calligraphic lockup): redraw it as clean vectors with the Living Pen and
  Magic Ink (red-rose-outputs `draw-with-code/living-pen/modules/toolkit`: Potrace/VTracer + Bezier fit, HarfBuzz text;
  `living-pen/fusion` BrushDNA `magic_ink`).
- **Copying text pixels from source frames is forbidden.** Arabic is shaped before drawing. Fonts are never committed.

### 0.2 Footage from the library, life of the scenes from the source (2026-11-29)
- Footage: the approved dua library only (release `dua-library-v1`, `dua-library-v1.zip`, SHA-256 `81077bdb…b09b41`;
  verify after download), one clip per line chosen by the meaning of the line. The clips do **not** need to show the
  same places as the source.
- What must match the source exactly: the transitions between scenes (type, duration, cut frame), the camera motion
  inside each scene (zoom, spin, slide, shake…) and how text appears and disappears, frame by frame.
- Text positions are the source's positions, measured and scaled to the output size.
- Skip clips with burned-in text (`_analysis.json` `text_share > 0.004`) and scan every chosen clip over its whole
  length for text, logos and watermarks (the analysis misses some).

### 0.3 Handle (2026-11-29)
- Any other account's handle is replaced with the owner's handle **`@elkosif`**, in the same font, size, colour and place
  as the source's handle. Automatically, never ask.

### 0.4 Very high quality (2026-11-29)
- 1080x1920 at the source fps; clips scaled with Lanczos from their native size; x264 CRF 16 or better, `-preset slow`,
  `yuv420p`; audio AAC stream-copied from the source (MD5 identical).

### 0.6 "Follow me on TikTok" outro (2026-12-01)
- Every dua reel ends with a ~3 s professional motion-graphics outro: the owner's avatar in a rotating TikTok
  cyan/pink ring, "Mahmoud Elkosif", `@elkosif`, a code-drawn TikTok note, the CTA «تابعني على تيك توك», and a
  «متابعة» button that gets tapped and turns into «تمت المتابعة». Calm and premium, background = the reel's last
  frame blurred, hold ≥0.8 s, inside TikTok's safe area. Automatic, never ask.
- Tool: `python3 red-rose/scripts/dua_outro.py append --video <reel.mp4> --out <reel_outro.mp4>`, then
  `dua_outro.py verify`. It joins with concat copy, so the reel's video and audio packets stay byte-identical.
  Usage: `red-rose/scripts/dua_outro.md`.
- The avatar (`elkosif_avatar.png`, rr-lib/brand) is the owner's private photo: keep it local or in private repos only.
- Update the follower count (`COUNTER` in the script) when it changes.

### 0.7 Source reel from a link: fetch it, never ask for an upload first (2026-12-02)
- When the owner sends a TikTok / Instagram / other link as the source reel, fetch it yourself. The cloud container
  cannot reach TikTok or Instagram (the proxy refuses `vt.tiktok.com` with 403, and yt-dlp is not allowed to run
  locally), so the download runs in the Higgsfield sandbox and the file comes back through Higgsfield storage. Free, no credits.
- Tool: `red-rose/scripts/dua_fetch.py` (usage in its docstring):
  1. `dua_fetch.py cmd URL [URL ...]` → run the printed line with `mcp__Higgsfield__sandbox_exec`
     (yt-dlp[default,curl-cffi] into `/home/user/pylib`, `--impersonate chrome`). Each video prints one
     `DUA_FETCH {...}` line: id, account, caption, date, size, fps, MD5, SHA-256.
  2. `mcp__Higgsfield__media_upload` (filename `<id>.mp4`) → `dua_fetch.py put --file dua_src/<id>.mp4 --url '<upload_url>'`
     → run the printed PUT in the sandbox (expect `200`; one PUT per URL, 400/412 = ask for a new URL)
     → `mcp__Higgsfield__media_confirm type=video`.
  3. `dua_fetch.py pull --cdn <url> --meta 'DUA_FETCH {...}' --out <job>/src` → the file is curled from
     `d2ol7oe51mr4n9.cloudfront.net`, MD5 + SHA-256 must equal the sandbox copy, and `<id>.source.json` records
     the account (for the @elkosif swap, 0.3), the caption, the date and the rights line.
  4. `dua_fetch.py sheet <id>.mp4` and look at it before planning.
- Ask the owner for an upload only if this route fails (yt-dlp error, private video, sandbox down): say which step failed.
- Two links in a row with no other words: fetch both and ask which one is the source (or whether both are wanted).
- The fetched reel is a style source. Its own clips and frames are not reused (0.1, 0.2); keep its audio only as the
  rules above say, with the rights note.

### 0.8 Header fonts: the @dxhmen set, installable (owner rule 2026-12-12)
- The owner adopted the @dxhmen header type for all reels. Fonts (private repo only): `red-rose/assets/fonts/kosif-dua/`
  - `KosifDuaDays-Regular.ttf`: weekday + Hijri month + «جمعة مباركة» calligraphy traced from the account (on Amiri Bold).
    Type the plain word (السبت، الأحد، الاثنين، الثلاثاء، الأربعاء، الخميس، يوم الجمعة، رجب، جمادى الآخرة، جمادى الثاني،
    جمعة مباركة) and the calligraphy appears. Header only: inside a sentence those words turn into calligraphy too.
  - `KosifDuaDate-BoldItalic.ttf` (Spectral Bold Italic, match 0.943): type `12.12.2026`; the day stays big, the rest
    shrinks by 0.72 automatically (`calt`). Day digits `#FBEB00`, rest white (measured).
  - Dua line: **Amiri Bold** (measured match 0.868), white, soft shadow.
- One command for the whole header: `python3 red-rose/scripts/dua_header.py --date YYYY-MM-DD --out header.png`
  (weekday, date, Umm al-Qura Hijri day and month, Latin month line; `--hijri-offset`, `--sep . --sep2 /`, `--no-latin`).
  Overlay it as a still layer; positions are the account's (day right edge x=985, top y=340).
- This replaces M-J64B's «Noto Naskh + stroke» default. «Same font as the source reel» (`font_mode` or an explicit
  request) still wins for that reel: then match with `scripts/fonts/font_lock.py match` and gate with `font_lock.py qa`.
- Months not traced yet (محرم … شعبان، رمضان …) fall back to Amiri Bold in the badge colour: trace them from the account
  with `scripts/fonts/` (README) when a reel needs them.

### 0.9 Text size floor for phone reading (owner rule 2026-12-12)
- «ضع شرط تناسب حجم خط لكي لا يكون صغير»: text size is set against the 1080x1920 frame, not copied blindly from
  the source's proportions (the source is often too small). Measured on the ink box, enforced by a gate that stops
  the render:
  - dua line: one font size for every line, chosen so the **longest line fills 90 % of the width**; median ink height
    **6 % to 9.5 % of the frame height** (115-180 px); no line wider than 95 %.
  - weekday header ≥ 8.5 % of H; subtitle / title calligraphy ≥ 9 %; date digits ≥ 2.5 %; any small label ≥ 1.2 %.
  - if a block cannot grow without hitting a neighbour, widen it into the free space first, and move the dua line
    down rather than shrink it.
- Reference implementation: `SIZE_RULE`, `line_layers()` and `size_gate()` in the J67 compose script
  (`scripts/dua_size_rule.py` holds the same numbers for reuse). Print the measured report with the delivery.

### 0.10 Post-render timeline QA: the reel must match its plan (2026-12-12)
- Learned from two owner-supplied QA examples (Stormbound Director QA, StarParcel V5): check the rendered file
  against the plan, not against memory. Rebuilt for dua reels as `scripts/dua_timeline_qa.py` (no code copied).
- The compose script writes `plan.json` (fps, frames, size, planned plain `cuts`, planned `dips` to black with
  `dip_half`, `fade_in`, the dua-line `segments`, and honest `executed` / `reused` lists). Then, before delivery:
  `python3 red-rose/scripts/dua_timeline_qa.py check --video <body.mp4> --final <final.mp4> --source-audio <src.mp4>
  --plan plan.json --sheet review.jpg --out timeline_qa.json` must exit 0:
  - full decode with `-xerror`, exact frame count / size / fps, cadence error 0 ms (every pts = n/fps);
  - every planned cut and dip is found at its frame; no unplanned cut or jump cut; **no white flash and no blur
    dip** (enforces owner rule M-NO-BLUR automatically); no frozen frames where the picture should move;
  - A/V edges ≤ 50 ms on the body (≤ 100 ms on the final: outro audio tail); audio packets identical to the source.
- Look at `review.jpg` (each cut, each dip bottom and both sides, first frames of every line; real frame numbers
  stamped) — the report always says `visual_review_required: true`: numbers do not judge spelling, taste or placement.
- In the delivery, say what was executed and what was reused (clips re-encoded, audio stream-copied), as the report
  lists them; never call reused material new.

### 0.11 Quran reel with per-word gold, and the Monday hamza fix (2026-12-12)
- Verse text from `api.alquran.cloud/v1/ayah/S:A/quran-simple`, split at spaces only; waqf marks glued to the previous word.
- One Amiri Bold size: the widest row fills 90 % width (0.9); a row too wide splits at a meaning break into two rows.
- Each word turns gold `[242,199,73]` over 0.2 s at its faster-whisper start time and stays gold. Word column ranges come
  from pen advances, then every inner boundary is snapped to the centre of the nearest blank-column run, so harakat stay
  with their word (a small sukun can look white at preview scale: check at 500 %).
- `dua_header.py` now erases the hamza + fatha the traced Monday glyph carries («الأثنين» → «الاثنين»); `--keep-hamza` keeps it.
- Worked example: `examples/q2_quran_word_gold/` (Maryam 63-64 over Quba footage, 60 fps, timeline QA exit 0).

### 0.5 Still binding (2026-11-27)
- Hijri and Gregorian date checked (Umm al-Qura). Spelling mistakes in the source are CORRECTED automatically while the text is rebuilt (owner rule 2026-12-01, replaces "report, don't change"): clear spelling/grammar only (hamzas, taa marbuta, tanween, missing or swapped letters), never the wording; the corrected word keeps the source lettering (splice the reel's own traced glyphs, else the closest library font for the whole line); list every fix before → after with SRC|NEW 300% crops.
- Text must be CLEAR and readable on a phone (owner rule 2026-12-01): same look/colour/position/motion as the source, but clean vector edges, no broken/merged letters, dots and harakat placed cleanly, enough contrast (strengthen the source's own shadow/outline or softly darken behind the text on bright footage), no tiny lines. Build it with Living Pen (`living-pen/modules/toolkit`: smoothing, HarfBuzz shaping, Clipper outlines; `living-pen/fusion` `magic_ink`). Check every line at 100% and 300%.
- Dip-to-black transitions between shots are copied from the source as they are (owner confirmed).
- No black first frame; no filter over footage unless the source has it.
- Use every Red Rose, Golden Dragon and Living Pen capability that applies.
- Not final until checked: side-by-side frames at the same times, 300% crops proving the text is rebuilt and sharp,
  full decode and frame count, audio MD5, `rose.py verify`, and a rights note (library is private, creators unknown:
  the owner decides before public or commercial use).

## V69 runtime enforcement

Before rendering use python rose.py dua-gate check JOB.json and the renderer-specific binding in V69_RUNTIME_GUIDE.md. Missing hashes, unauthorized roots, missing trims or captions not bound to word timestamps stop the named renderer. VN analysis is read-only and general montage continues to reject dua. Old example jobs are not automatically approved. Preserve all manual style, rights and delivery checks above.

## 1. What is ready to use

| Need | Where |
|---|---|
| Two measured dua styles (layout, cuts, camera, transitions, loudness, hashtags, post times) | `agent/dua_style/presets.json`, `references/STYLE_OAUN.md`, `references/STYLE_DXHMEN.md` |
| Dua texts by day and occasion (112 themes) | `rose.py duas day friday`, `rose.py duas show ramadan` |
| The dua reel maker | `rose.py dua-reel plan.json out.mp4 --approve-write` |
| 602 Pinterest clips, @oaun.11 look (roses, Quran, incense, candles) | `rose.py library fetch pins --approve-write`; links in `agent/pins_catalog.csv` |
| 152 Pinterest clips, @dxhmen look (sunset sea, mabkhara, Haramain, camels, flowers) | `rose.py library fetch dxh_pins --approve-write`; git branch `media/dxhmen-pins` |
| 2,126 dua voices sorted by day and occasion (@dxhmen + @oaun.11) | `rose.py library fetch dua_audio --approve-write`; git branch `media/dua-audio`; `agent/dua_audio/dua_audio_catalog.csv` |
| Collect the voices of any other dua account by day | `agent/dua_audio/dua_audio.py list HANDLE` then `fetch_audio.py` in the sandbox |
| Measure any account's reels (shots, camera move, transitions, loudness, words) | `agent/reel_analyzer/analyze.py` |
| Lyric motion for a song (scene per line, word reveals, petals) | `agent/lyric_motion/` |
| A song redone with «الراجل والست» (Grok cartoon couple, original audio untouched) | `agent/couple_motion/README.md` |
| Seeing Instagram / TikTok / Pinterest from the cloud | `references/SOCIAL_FETCH.md`, `rose.py social …` (paid, `--approve-spend`) |
| One source reel from a link, into the session | `scripts/dua_fetch.py` (rule 0.7; free, Higgsfield sandbox) |

## 2. Make a dua reel (the order that works)

1. **Day and occasion.** Friday night (Thursday evening) is the strongest slot: #دعاء_ليلة_الجمعة had
   the best median views (700 k on @dxhmen). Check the real Hijri date (Umm al-Qura) for the header.
2. **Pick the style.**
   - *oaun* (lively): about 7 shots of 3 s, a gentle push-in on every shot, spin, zoom, light-leak or whip
     transitions of 0.36 s, Hijri block top left and the day name top right.
   - *dxhmen* (calm): about 6 shots of 5 s, the camera still (66 %) or a slow zoom-out (19 %), mostly plain cuts
     (79 %) with a flash or blur-move only on the strongest line, a gold calligraphy title top centre.
3. **Text.** `rose.py duas day <day>`: about 9 lines of 2 to 6 words, opening «اللهم في يوم/ليلة/صباح …».
   Never copy their exact texts.
4. **Voice.** The owner's own recording, or a generated voice after his yes. The voice starts on frame 1,
   at about 1.5 to 1.65 words a second. The voice library is for studying tone and pace, **not for publishing**.
5. **Timing.** Whisper word times on the voice; each cut lands **0.12 s before** its line starts (oaun:
   67 % of cuts within 0.4 s of a line).
6. **Footage.** One clip per line or per two lines from the mandatory owner dua collection above. Match the chosen source grade and verify the whole selected interval for logos and burnt-in text. No other library without explicit owner approval.
7. **Make it:** `rose.py dua-reel plan.json out.mp4 --approve-write`, then loudness -14 LUFS, AAC, no black
   first frame.
8. **Publish pack:** caption «دعاء يوم <اليوم>» + one dua line + 🌷🌹🌺🌸🤲, five hashtags (the list for the
   style in presets.json), posted 18:00-20:00 UTC (evening in Europe/North Africa, where @dxhmen's
   audience is: France 663 of 757, Algeria 54, Morocco 28).

## 3. Analyse a new account (any platform)

1. List all posts: `rose.py social` or ScrapeCreators `/v3/tiktok/profile/videos` (1 credit per 10) or
   `/v2/instagram/user/posts` (1 per 12). Keep caption, hashtags, region, post time, views, music.
2. Pick the 60 most viewed plus the 60 latest; run `agent/reel_analyzer/analyze.py` in the Higgsfield
   sandbox (XL for Whisper `small`; `base` on 1 CPU). 85 to 114 reels give stable medians.
3. Make a contact sheet of one frame per shot (`label_sheets.py`) and look at it: write the footage themes.
4. Search Pinterest for each theme (`/v1/pinterest/search`, 2 pages = 16 to 20 video pins), download the
   HLS links with ffmpeg `-c copy` in the sandbox, dedupe by md5, write a catalogue CSV with the pin links.
5. Write a style card like `STYLE_DXHMEN.md` and add the numbers to `presets.json`.

## 4. Store big media on GitHub (what worked)

Media goes on its own orphan branch of the private repo (`media/<name>`), never on main: files under
100 MB each, one commit per folder, then push (the proxy's push negotiation warning is harmless). Fetch one
branch alone: `git clone --single-branch -b media/<name> <repo>`. Keep a CDN copy too and register it in
`media_library_v35.py` `KNOWN` with a catalogue CSV, so `rose.py library fetch` works anywhere.

## 5. Song lyric motion

See `agent/lyric_motion/README.md`. Short version: lyrics from the reference's burnt-in captions (Whisper
garbles singing), one Pinterest scene per line chosen by meaning, Aref Ruqaa words that rise in with a blur
and glow gold while sung, falling petals with bursts on strong lines, cinema bars on the chorus, transitions
0.12 s before each line, -14 LUFS.

## 6. Mistakes not to repeat

- A clip chosen from its first frame ended on a **bakery logo**: scan every chosen clip over its full length.
- Shop branding hides on **ribbons, boxes and bags** (a rose bouquet carried «TOGETHER A.R» on its ribbon):
  look at the bottom third of every bouquet/gift clip at full size before using it.
- The first frame must show the picture: no opening fade from black (owner rule 3). Measure it: mean luma of
  frame 0 well above 0.
- A reel «زي المقطع ده» from a dua account: read the exact text from the burnt-in captions (fix their spelling:
  «اجعل» not «أجعل»), take the word times from Whisper on the voice, check the Hijri date in their header.
- Higgsfield sandbox background jobs stop after **15 minutes** (exit 124): make every job resumable and
  restart it; check `nproc`: a replaced sandbox can fall back to **1 CPU** (move heavy work to `size: xl`,
  which needs no other background job running).
- `pkill -f <pattern>` matched the shell that ran it; kill by PID from `ps -eo pid,args` + awk.
- A signed upload URL takes **one** PUT; a 400 or 412 means ask for a new URL.
- Plain yt-dlp fails on TikTok: `yt-dlp[default,curl-cffi]` and `--impersonate chrome`.
- Re-encoding Pinterest clips to 720p did not make them smaller: keep the originals.
- Downloaded reels of other accounts: keep numbers, frames, transcripts; delete the videos.

## V47 — Learning from the owner's VN prayer projects
Use `python rose.py vn-dua-analyze <folder-or-vn-file> --sha256` before selecting an owner reference style. This reads ZIP metadata or known JSON/plist, skips media extraction, counts field candidates and reports explicitly labelled time units. It does not infer unlabelled timing units, store prayer text, confirm final visual quality or change a rendering preset.
Next gate: map real project track schema, identify captions and shots, verify timing on an exported reference video, compare Sunday/Monday/Wednesday separately, then add evidence-backed style entries to presets.json. Preserve the owner's supplied exact words. Do not replace existing measured account styles with unsupported claims.
