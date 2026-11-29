# Japanese-inspired Living Pen notation

Original data-only adapter, not a runtime or syntax-compatible implementation of any external language.

Sources studied: Dolittle (https://dolittle.eplang.jp/), Nadesiko (https://nadesi.com/), Produire (https://produ.irelang.jp/blog/2021/02/2907/), XTetra/DNCL (https://t-daimon.jp/XTetra/), Pictogramming (https://pictogramming.org/), Tonyu (https://www.tonyu.jp/). Tonyu character lifecycle is a future research direction, not an implemented feature.

The adapter normalizes Japanese, Arabic and English commands and expands bounded nested repetitions into the existing motion planner. No external execution, eval or paid API. Each move inherits the existing planner's segment-based geometry, bounds and timing; this is not yet fluid brush simulation or animated character rendering.

Example from red-rose:
```sh
python rose.py pen japan living_pen/sample_japanese_rosette.json --out rosette.png --approve-write
python -m unittest test_pen_japanese_school -v
```

Local focused checks: eight adapter cases passed; 232 normalized commands, 96 native strokes; two local renders produced identical PNG bytes (SHA256 2f0f8cab5c068189ba3c1826de0efa6462cda18db0eb8b0aacba81f17a7cb2af). Full CI and exact CLI integration verification still pending. No third-party source code copied.
