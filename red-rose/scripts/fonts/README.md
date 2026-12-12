# Account fonts → usable fonts (dua reels), 2026-12-12

How the @dxhmen header set was rebuilt as installable fonts. Fonts, masks and source videos are
NOT committed (owner rule: no *.ttf/*.otf in repos); only the tools.

1. `tpct.py VIDEO OUT.png` — the header (day, date, Hijri badge) is static while the footage moves:
   20th percentile per pixel over the frames where the header is visible removes the background
   (plain per-pixel min fails when the header fades in/out).
2. Crop each word to a black-on-white mask (V>170, S<70 for white; S>110 for gold/green badges).
3. `build_days_font.py spec.json OUT.ttf` — traces masks at 4x (sharp corners kept as on-curve
   points, curves as implied TrueType off-curves), adds one glyph per word on an OFL base
   (Amiri Bold) and a ligature lookup in `ccmp` **inserted at LookupList index 0** (base fonts such
   as Noto Naskh decompose dotted letters in their own ccmp first, so an appended lookup never
   matches). Typing «السبت» gives the calligraphy; other text shapes byte-identically to the base
   (checked with HarfBuzz).
4. `date_match.py` ranks real serif italics (variable fonts instantiated 400–900) digit by digit
   against the date masks → Spectral Bold Italic 0.943. `build_date_font.py BASE OUT 0.72` adds
   `.sm` glyphs and a `calt` rule: digits after the first «.»/«/» shrink (measured 0.69–0.77), so
   «12.12.2026» lays out like the account with no per-character sizing.
5. `font_lock.py match|mask|qa` — stroke-aware matcher for body text (word-by-word IoU, stroke
   contrast, ink, aspect; falls back to whole-line IoU when word splits disagree) and a pre-render
   gate (coverage, init/medi/fina, mark/mkmk with tashkeel, no presentation forms). The body of
   @dxhmen is Amiri (0.868).
6. Validate every output with OTS (`python3 -m ots FONT /dev/null`) before delivery.

Lessons: white-rose `text.font_match` ranked Mada first on bold Naskh (its stroke metric saturates
at 1.0) — visual board still required. Traced calligraphy likely comes from a commercial font:
fine for the owner's reels, never sell or redistribute.
