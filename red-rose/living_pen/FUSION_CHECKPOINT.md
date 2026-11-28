# Pen + figure + motion checkpoint (2026-11-29)
Source commit for focused tests: 5f2f30104115e7cac2c62c09ec85b9e90b8c0511. Local source blobs matched GitHub: strokes.py 2b81b9ed93cebd787bd02a7f59df85deee4ce355, figure.py 3240a3c3256c8dc2bbaf7fd988a541bd800c25f0.
From red-rose: python -m unittest -v test_pen_fusion
Local focused result: 9 PASS. 121 poses preserve IDs, lengths and pressure; widths remain stable under rigid joint rotation to SVG precision. 10 joints, 17 marks. Rendered 72 distinct PNGs using CairoSVG, then H.264 400x500 24 fps 3 s; ffprobe confirmed 72 frames and full FFmpeg decode passed. Visually inspected a midpoint of the initial render; not an artistic acceptance review. No real stroke reference, full repository suite, Windows test, CLI integration, physical ink, mesh skinning, facial expressions, detailed anatomy or owner sample acceptance. Stage 1 not accepted; figure motion is an experimental preview, not stage 6 completion. The original branches are unchanged. 
Reproduce rendering via living_pen.figure.render_frame(figure(), t, fraction) with t and fraction in [0,1]. 
Art-method source mapping: ../V74_ART_FUSION.md. No external language runtime used.
