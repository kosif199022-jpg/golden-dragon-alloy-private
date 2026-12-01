# Native language academy — 107-engine learning track

This is an additive development track, not a release certificate. The curriculum lists the 107 owner-machine qualification identities. Nine reusable exercises currently have executable adapters (five original + four Disney-principle lessons added 2026-12-01); the other 98 entries are proposed lessons. Each exercise must become a real scene channel with an original runtime, version/source/inputs/output provenance, bounds checks, meaningful ablation and regression tests. Do not claim learning of an entire language from one exercise.

## Run
From red-rose:
```
python -m living_pen.language_lab list
python rose.py pen language-lesson camera --frames 72 --out camera.json --approve-write
python -m unittest test_language_lab -v
```
For Python-only operation no foreign runtime is needed; JavaScript requires Node, Ruby requires Ruby, Go requires Go, Java requires a JDK supporting source-file launch. Missing runtime fails closed. Templates are original, bounded, fixed; no automatic installation, shell evaluation, or overwrite.

| Lesson | Native language | Channel | Exercise |
|---|---|---|---|
| cast | JavaScript | rod.follow_through | sine arc, endpoints zero |
| blink | Ruby | face.blink | Gaussian pulse |
| gust | Go | cloth.wind | windowed oscillator |
| splash | Java | water.splash | parabolic arc |
| camera | Python | camera.emphasis | smooth focus pulse |
| squash | C | body.squash_stretch | squash and stretch over three hops |
| overlap | C++ | hair.overlap | damped spring lag after a step |
| anticipate | Rust | body.anticipation | dip, action, settle |
| ease | TypeScript (bun) | timing.slow_in_out | quintic smoothstep |

C, C++ and Rust lessons compile into a temporary folder with fixed flags and run the binary there. Every lesson (old and new) must match an independent Python reference within 1e-6 (`parity_max_abs_error` in the receipt), otherwise it fails closed. The count token in templates is now replaced as a whole word only (regression fix: a capital N inside NaN/println would have been corrupted).

**Consumer:** `pen channel-scene` renders all nine channels into one animated ink shot. See [CHANNEL_SCENE.md](CHANNEL_SCENE.md).

Use sample_channel(receipt, frame, start, end, amplitude) to map a curve to a shot; its result is zero outside the interval. `pen channel-scene` is the first renderer that consumes it. See language_curriculum_107.json for the remaining exercises and language_lab.py for source references.

## Prior production evidence (local historical checkpoint, 2026-12-01)
A 30-second portrait proof ran at 540x960, 24fps, 720 frames, with full decode passing. 37/107 receipt outputs were used; 12 fresh native jobs had pixel ablation at selected frames. This is distinct from the five reusable lessons in this branch. 70 outputs remained unused, Taichi and Skia fresh runs failed in that Python environment, and final visual QA/1080x1920 production were not completed. The private local scripts, receipts and media have not been copied into Git. No 107/107 production or studio-quality claim.

## Acceptance
Preserve existing gates and prior work; test current HEAD, full regression and actual scenes before promotion. The next engineer should generalize the remaining production scripts into native workers, starting with restoring Taichi/Skia environments, then integrate scene channels into the existing IR. No third-party runtime binary or personal media should be committed.
