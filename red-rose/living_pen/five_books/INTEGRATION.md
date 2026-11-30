# Living Pen V75 + V76 deep fusion (local candidate)

Source: user-supplied V75 and V76 code/notes. Source archive SHA-256:
- V75: c53ae5820757d23204f2b0e3c26e058c77d5563e0021f917b862eca0a2706c79
- V76: 7fe13e0f7c8b2fc66c2e388d19d38995e446c3e6269eb12f1aa7774d24794004

This extends the previous V75 portable snapshot (baseline d803895), NOT the current full Red Rose main. It preserves existing source modules and V75 routes, adds four routes and two native articulated clips, and integrates V76 washes and staged stroke plans through the existing Stroke/apply_mark engine. Polygon fills use CPU masks; analytical shading and reference analysis are not claimed to be brush strokes. The reference-analysis command is explicit, not a modification of the default video repaint path. Original seven clips delegate to native Magic Ink. All 10 school routes are tested with approval and no-overwrite gates. Source tests from both uploads and existing portable tests pass: 52 local tests. The full Red Rose registry and CI remain unverified. The integration patch targets a clean feature branch without V75 already installed and fails if files overlap.

Commands (from the folder containing pen.py):
- `python pen.py pen master-stage --tile-size 220 --out NEW.png --approve-write`
- `python pen.py pen magic-ink-v2 arm-abduction-girdle --seconds 5 --fps 24 --out NEW.mp4 --approve-write`
- `python pen.py pen analyze-ref reference.png --out NEW.png --approve-write`
- `python -W error::ResourceWarning -m unittest discover -v`

Evidence: 5-second 240x320 MP4, 24 fps, 120 frames, 72,888 marks, bone length drift about 4.3e-14 rig units, planted foot speed 0 in this educational sample; independent full decode. Five-stage image 1100x220, diagnostic balance false (strip is an educational layout, not a cinematic composition). No general character animation, complete textbook knowledge, Disney-quality, native language workforce expansion, or Claude Cloud qualification is established by this package.
