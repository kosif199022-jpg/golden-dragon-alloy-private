# Living Pen Story Illustration — reference reconstruction prototype

Original CPU-only NumPy/Pillow soft brush renderer. Starts with a blank RGB canvas, derives local colors and gradient directions from an authorized local reference, and paints five coarse-to-fine passes. Each mark stores center, direction/half-length, radius, opacity and RGB. Replay requires only marks and canvas dimensions, not the reference. Finest marks approach pixel-sized dabs; this is not semantic anatomy, text-to-scene generation, pressure-driven physical brush simulation, or independently movable character layers.

Usage from red-rose:
    python rose.py pen story reference.png --out painting.png --approve-write
    python -m unittest test_story_painter -v

Local verification: eight focused tests passed, source blob a7d75f55d0e6a6ebb9319e160701bff40032cbc5 and tests blob 9868852f3d8e6df5477534cdbf5404617fed9b4d. Owner-supplied reference at 360x640 reconstructed with 39,382 marks. Mean absolute RGB channel error (0..255) fell from 90.3337 on blank canvas to 3.0891. This measures reference reconstruction only, not artistic quality. Independent replay produced identical pixels; 5-second progressive drawing clip encoded at 720x1280 (upscaled), 24fps, 120 frames, ffprobe and full decode passed. Reference, derived private mark plan and video not committed.

CLI writes only approved new PNG via existing gate. No external runtime or paid API. Final-head integration CI and CLI checks remain pending. Next work: semantic character construction, independently editable layers, long curved pressure strokes, and reference-free scene composition. Do not claim those are implemented.
