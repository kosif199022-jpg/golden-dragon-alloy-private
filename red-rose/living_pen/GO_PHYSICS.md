# Go physics specialist — experimental v2

The worker is original Red Rose source, using only Go's standard library (https://go.dev/). It emits 120 samples at 24 Hz, each containing 48 stable particle slots, cape spring angle, and light energy. The Python boundary compares all fields against an independent reference with 1e-9 tolerance. An approved invocation compiles a fixed bundled Go source in a temporary directory; no user code, downloaded modules, network, or global installation is required. It uses the trusted installed Go compiler, local toolchain, disabled proxy and checksum lookup, and isolated build cache. This is not an OS sandbox.

Existing workforce behavior is unchanged unless --go-physics is requested. That flag requires actual Go execution; it never silently substitutes Python. The Blender scene consumes the native sample positions and radius, adds Nadesiko spiral offsets, uses the damped cape motion and light envelope, and enables procedural bump shading. This is a bounded simulation, not general collision detection, cloth mesh simulation, GPU shader qualification or studio-quality animation.

Requirements: Go on PATH, plus the existing Python, Ruby, Node/Nadesiko/Tonyu, Blender and FFmpeg dependencies. CI pins Go 1.24.6 for Linux/Windows testing. Other runtime versions need their own measured test receipt.

From red-rose:
    python -m unittest -v test_pen_go_physics
    python rose.py pen workforce-dragon --nadesiko-dir TRUSTED_PROFILE --tonyu-dir TRUSTED_COMPILER --go-physics --out NEW.mp4 --preview --paint --approve-write

The previous no-Go command remains supported. No new capability registry entry or worldwide workforce certification is claimed. Claude Cloud setup needs an approved Go toolchain for this optional worker; no Claude Cloud execution is established by CI.
