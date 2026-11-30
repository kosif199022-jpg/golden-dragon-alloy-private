# Nadesiko native specialist — spiral pilot
This worker runs original Japanese Nadesiko source, not a translated Python script. It returns bounded spiral points; Living Pen validates against its reference geometry and renders with its existing pen. The runtime profile pins nadesiko3 3.8.12 and transitive npm dependencies; Node >=22 and the project's existing Python core dependencies are required. Upstream: https://github.com/kujirahand/nadesiko3 (MIT); official package: https://www.npmjs.com/package/nadesiko3. No runtime is installed automatically by a drawing request. Use a trusted local profile only; the subprocess is not an OS security sandbox.

From red-rose, with explicit permission to provision the profile:

    npm ci --prefix living_pen/runtime_profiles/nadesiko --ignore-scripts --no-audit --no-fund
    python rose.py pen language-spiral --worker nadesiko --out spiral.png --approve-write
    python -m unittest -v test_pen_nadesiko_worker

An alternate isolated profile can be selected with --runtime-dir. Native runtime absence/version mismatch produces a Python fallback receipt (not native success). Input is only a bounded integer, not caller code; native output is validated, the output path cannot be overwritten, and rendering is explicitly approved. This is a procedural geometry pilot only, not general Japanese language execution, full turtle graphics, motion, or final production certification. Cloud setup must provision Node >=22 and the pinned profile before running native jobs.

Windows qualification 2026-11-30: isolated nadesiko3 3.8.12 installed with lifecycle scripts disabled; 5 Nadesiko tests + 6 earlier worker tests passed, native and Python PNG pixels matched, CLI exported native 24-point spiral without fallback. The CI scene matrix provisions the locked npm profile and requires the native test on Windows and Linux. Exact-commit CI and independent visual review remain pending.
