# Living Pen Global Bootstrap

The owner requests that Living Pen check and load essential drawing dependencies before execution. Native drawing uses NumPy and Pillow. Every approved drawing action checks their actual imports first. The remaining profiles prepare optional environments; availability does not imply an implemented adapter.

## First startup
Create a dedicated virtual environment once (Python 3.12 is a conservative choice for optional research libraries):
    python -m venv .venv
Activate it: Windows PowerShell .venv\Scripts\Activate.ps1; Unix source .venv/bin/activate.
Run from red-rose:
    python rose.py pen bootstrap
    python rose.py pen bootstrap --profile core --install --approve-install
    python rose.py pen bootstrap --profile motion --install --approve-install
    python rose.py pen bootstrap --profile video
    python rose.py pen bootstrap --profile vector --install --approve-install
    python rose.py pen bootstrap --profile physics --install --approve-install

For automatic missing-core setup before an explicitly approved drawing:
    python rose.py pen --install-missing --approve-install lesson figure --step 6 --out figure.png --approve-write

Normal pen commands check core imports but perform no network access or installation by default. Installer uses only the fixed package allowlist, wheel-only pip installation, a dedicated active venv, a finite timeout, and explicit approval. Existing importable modules are retained; broken modules are reported rather than silently overwritten. Version ranges are compatibility targets for new installations, not a locked or verified environment. Transitive dependencies may change during pip resolution; review the environment before production use. Installation can require internet and compatible wheels. Never run arbitrary downloaded code or modify system packages. Binary tools (FFmpeg, FFprobe, Ruby, C/C++ etc.) are detected by PATH, not automatically downloaded; install from official distributions as required.

Profiles: core (NumPy/Pillow), motion (SciPy/OpenCV plus core), video (motion and FFmpeg/FFprobe), vector (CairoSVG, SVGPathTools, Skia, Shapely plus core), physics (Taichi plus core). Taichi installation is conservatively blocked for Python >=3.13 pending compatibility verification. Optional research profiles do not become mandatory runtime imports. See GLOBAL_LANGUAGE_LEDGER.md for candidate languages and engines not integrated.

## Verification
Source blob 9eb7db1fb290b416d18fb44fe880db1eca848d8b; test blob b187b760bfef97c479b5838e13c24e578900c4d1. Eight focused local tests passed (mocked installer, permission, venv, missing-only, broken dependency, video tool checks and CLI routing). Actual import probes on local Python 3.13.5: core, motion, video ready; vector missing SVGPathTools and Skia; physics missing Taichi. No real network installation performed. Exact-head repository CI and integrated CLI verification pending. Earlier #85/#86 regression failures and #79 release blockers remain. Do not claim successful main promotion or all foreign runtimes loaded.

## Reuse before installation (2026-12-01)
On a verified owner PC, preflight lists an existing dedicated lab virtual environment as a candidate only. Review its provenance and invoke the approved interpreter directly to repeat dependency checks before installing anything; do not assume global Python reflects the lab environment. On Windows, the lab candidate is under the current user's home at `dragon-tools/living-pen-lab/.venv/Scripts/python.exe`. On the owner PC, Python 3.12.10 in the existing lab environment passed imports for NumPy, Pillow, OpenCV, SciPy, Numba, Taichi, Skia, CairoSVG, SVGPathTools and Shapely; Taichi 1.7.4 initialized CPU, Skia created a 16px surface and SVGPathTools computed a 3-4-5 segment length of 5. No new software was installed. Source checkouts of Japanese tools are not a verified executable runtime. No owner-specific private paths or files are committed. This is a dated smoke test, not an end-to-end rendering certification.

## Japanese native profile provisioning (2026-12-01)
Verified owner PC: Nadesiko 3.8.12 from npm registry (upstream kujirahand/nadesiko3), isolated install with --ignore-scripts and lockfile. Its native spiral generated 32 points, max absolute coordinate error 7.7161e-15. Tonyu2 official compiler checkout at 37555ff3a076b125168f454a8ecd35b944b683ac, npm ci --ignore-scripts, generated 24 validated native motion samples. Some Tonyu dependencies are deprecated; keep this experimental runtime isolated, do not expose it as a network service or execute untrusted scripts. C and C++ through Zig 0.17.1 both compiled freestanding WebAssembly and returned 25 using Node; native Windows C build timed out. This is not general native Windows C/C++ qualification. Previously verified Python, Ruby, JavaScript, TypeScript (Node type stripping, not full type checking), Go, Java and Zig.
On a verified owner host, device-preflight discovers the two installed profile candidates under `~/dragon-tools/living-pen-lab/runtime-profiles/`, honoring explicit overrides. Run the fixed native worker tests and validate output before using them. For a workforce benchmark, supply the effective profile directories to `pen workforce-dragon --nadesiko-dir ... --tonyu-dir ... --out NEW.mp4 --preview --go-physics --approve-write` after approval. No new adapter qualification is inferred from discovery. No complete render or all-language certification in this batch.
