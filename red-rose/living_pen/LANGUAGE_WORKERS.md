# Native language workforce — first implementation

This is a narrow implementation of the Japanese workforce constitution, not completion of the worldwide roster. `language-pattern` delegates a bounded radial ornament geometry job to installed Ruby or Node.js using fixed source and JSON stdin, validates against the Python reference and compiles accepted points with the existing native qalam plan. Explicit `auto` tries Ruby, then JavaScript, then Python; a requested unavailable worker falls back to Python with an explicit receipt. No arbitrary code, package installation or external service is invoked. Runtime versions are recorded, not pinned or qualified for production. Only trusted installed runtimes on PATH are supported; subprocess isolation is not an OS security sandbox.

From red-rose:

```sh
python rose.py pen language-pattern --worker ruby --petals 8 --out ruby.png --approve-write
python rose.py pen language-pattern --worker javascript --petals 8 --out js.png --approve-write
python -m unittest test_pen_language_workers -v
```

Receipts identify the actual worker, version, geometry and output hashes and failures. Keep this CLI-only pilot out of the capability registry until exact-head tests and qualification. Ruby and JavaScript native tests skip when unavailable; Python fallback tests always run. Next: approved pinned setup profiles, Nadesiko/Tonyu/SATySFi native probes, differentiated geometry and motion jobs, full registry reconciliation and visual A/B benchmarks. Existing Magic Ink, V69 protections and scene renderers remain unchanged. No production quality or language-wide coverage claim.

## Windows qualification checkpoint (2026-11-30)
Initial exact-head Windows run failed native Ruby once, then the same runtime succeeded on retry. Cold-start latency is suspected, not proven. Each subprocess has a bounded 20-second timeout (previously 5). Both native-runtime tests now require actual PNG export and a no-fallback receipt. Local modified-source run: six tests passed; Ruby 3.4.12, Node 26.13.0 and Python exported identical nonblank 512x512 PNGs; independent pixel comparison passed. Fresh exact-commit CI and visual review remain required. This remains a narrow geometry pilot, not a certified global workforce.
