# Global Living Pen fusion — 2026-11-29

Integration candidate, based on red-rose-pen-academy-eye (1564f3b). Original code, not copied third-party libraries.

## Implemented in this candidate (tests authored, exact-head CI not yet verified)
- Native pressure/tilt-controlled pigment stamps, deterministic seeded grain, simplified load depletion, conservative bounded no-flux pigment diffusion; six approximate presets: ink, watercolor, graphite, charcoal, oil, bristle. These are not calibrated material simulations.
- Local mixed-media PNG renderer, retaining original Stroke geometry and write approval; sample JSON.
- Reconciled owner V75 numerics and tests, V76 style advice and tests; both pen and pen-math routes retained.
- Academy and existing Stage 1 inherited.

## Research provenance / pending integration
- https://github.com/mypaint/libmypaint — dynamics reference.
- https://github.com/enpts/sho and https://github.com/kai-denrei/fude-calligraphy — brush and ink behavior references; licenses not yet cleared for copying.
- https://github.com/jong1-choi/WaterColorSimulation — layered liquid/pigment/paper model reference; full capillary and KM solver not implemented here.
- https://github.com/capyatelier/capycanvas — multi-medium reference, not embedded.
- https://github.com/KanjiVG/kanjivg and https://github.com/chanind/hanzi-writer — stroke ordering and semantic paths; data not imported.
- https://github.com/GreycLab/gmic and https://github.com/opentoonz/opentoonz — later image processing and animation references.
- https://github.com/abdulmanan69/qalam-studio — later editable calligraphy reference.
- Localized languages remain design references for a multilingual DSL, not additional runtimes.
- No verified open North Korean drawing engine identified.

## Reproduce from red-rose directory
```sh
python -m unittest test_pen_global_media test_pen_numerics_v75 test_styles_v70 test_living_pen_v74 -v
python rose.py pen media living_pen/sample_global_media.json --out media-preview.png --approve-write
python rose.py pen-math selftest --pretty
python -X utf8 -W error::ResourceWarning -m unittest discover -v
```

## Release blockers
PR #75 and #76 conflict with older integration base; V75/V76 code reconciled here but not every conflicting branch commit or V69 runtime protection. PR #78 has a failed regression run and incompatible Stroke types. Its art/rig features must be adapted rather than replacing the native stroke schema. Full branch reconciliation, focused/full CI, sample inspection and owner visual acceptance pending. No force-push, no deleted refs, no imported private assets. Main remains unchanged until gates are met.
