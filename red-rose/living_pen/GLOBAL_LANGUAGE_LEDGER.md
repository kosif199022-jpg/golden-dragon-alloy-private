# Magic Ink global language and technique ledger — 2026-11-29

Owner instruction: consider every named drawing/animation language from the discussion. This is a deduplicated inventory of the names available in the conversation, including uncertain research leads; it is not a claim that every language runtime was integrated. Native Red Rose remains independently runnable.

## Evidence levels
- Executed: Python/NumPy/Pillow/OpenCV (local drawing, replay and motion experiments); Ruby (V5 choreography and prior rose paths); C++ (V5 inverse triangle maps and spring calculations). Ruby/C++ V5 is local prototype, not an imported dependency of V6/V7.
- Native inspired implementation: SATySFi (adaptive cubic paths), Pa++ern (arc-distance stitch dashes), Viscuit (smooth localized rotation, not fuzzy rewriting interpreter), Dolittle/Nadesiko/Produire/PEN-DNCL/Pictogramming (previous bounded multilingual turtle notation); Taichi (CPU pigment diffusion and scalar springs, not Taichi kernels); VEX/SeExpr (parameterized motion, no foreign runtime); Meander (attached stroke prototype, not Disney implementation). These are independent implementations of general algorithms, not ports.
- Candidates below: potential use, not tested or imported.

| Languages or techniques | Potential contribution / boundary |
|---|---|
| SATySFi, OCaml, METAFONT, MetaPost, Asymptote, Typst/CeTZ | Curves, vector paths, pressure/nib geometry, precision layouts. Only SATySFi-inspired cubic primitive added here. |
| Pa++ern, CFDG/Context Free, EisenScript, Curv, HyperFun, Penrose, CindyScript | Repeating stitches, geometric patterns, organic implicit shapes, constraint composition; only stitch primitive implemented here. |
| Viscuit, Tonyu, HSP/OpenHSP, Kuin, Nadesiko, Dolittle, Produire, PEN/DNCL, Pictogramming | Local visual rules, event updates, graphics loops and turtle commands; prior bounded notation and new local rotation, no full game runtime. |
| Ruby, C, C++, Rust, Python, Nim, Odin, Zig, Java, C#, Kotlin, JavaScript, Lua, Haxe, Fennel, Janet, MoonScript, Vala, Modula-3, Forth, Factor, Raku, CoffeeScript, LiveScript | Engine and orchestration options; only executed languages above verified for project prototypes, others not required. |
| GLSL, HLSL, WGSL, Slang, OSL, UUSL, LuisaCompute DSL | GPU lighting, materials, differentiable shading; pending. |
| VEX, SeExpr, Taichi, Julia, Halide, Futhark, PolyMage, Neon DSL | Procedural motion, simulation, numeric/image optimization; native CPU analogues only where described. |
| Wa, Wenyan, Ezhil, Scala/Kojo, Saesark, Yaksok, Hong-ik, ChavaScript, PascalABC.NET, Kumir, UnigineScript | Localized programming, geometry or runtime leads; individual suitability/provenance requires verification, no implementation claim. |
| J, APL, Dyalog APL, BQN, Uiua, Racket, Clojure | Array graphics, patterns, functional composition; research only. |
| L+C, cpfg, lpfg, XL, Punctual, Design By Numbers, VL, BASIC-256, Lua/PICO-8/TIC-80, Logo/turtleSpaces, lambda-2D | Botanical growth, live visual expressions, procedural art and educational drawing; research only. |
| Siv3D, DXRuby, Ruby2D, Pyxel, Skia, Processing, OPENRNDR, Paper.js, Rough.js, Perfect Freehand, Atrament, DiffVG, libmypaint, OpenToonz, Blender Grease Pencil, Godot, Spine, Houdini, LuisaRender, Anti-Grain Geometry, NodeBox, Pencil Code, Vuo, Cables, Tooll3, Fugu, Fresco, Sketching, ExtOpenSCAD, GroIMP, AnimCJK, Shan Shui, Computer Grass, LineDraw, FishDraw, AR Language | Engines/libraries/environments/projects, not independent language claims; potential geometry, painting, animation and rendering. Some obscure project names require source validation. |
| Pymo, libfive, Spiro, Geogram, CGAL, Geometry Central, OpenCascade, Gaffer, Enoki, Dr.Jit, NVIDIA Warp, Genesis, PhysX, Bullet, Excalidraw, tldraw | Supporting libraries/tools; geometry, motion, rendering and physics; not integrated. |
| JoSTC, LayerInbetween, SketchiMo, Meander | Research methods; stroke correspondence, inbetweening, pose editing, attached marks. Only existing native simple attached-motion prototype, no research code copied. |

## New V7 code and receipts
- living_pen/japanese_art.py (blob 2fe48bb911f6fe90a5f026f85b882d0bc23efac1): adaptive cubic subdivision, stitch dashes by cumulative distance, local smooth weighted rotation. Six-petal sample uses 54 native pen strokes. Rendering through existing compile_plan/render_spec, not new raster generation.
- test_japanese_art.py (blob 0489bf8758acb554d7fd7933ddedb4afc074a1d2): seven focused tests passed locally against matching source. Native 512x512 sample inspected; phase 0 and .5 differ; no private reference required.
- CLI: python rose.py pen japan-art --phase 0.5 --out ornament.png --approve-write
- Test: python -m unittest test_japanese_art -v
- User-facing output: ornament PNG; no overwrite. No machine embroidery format, general garment rig, Viscuit interpreter, or advanced character motion implied. Integrated CLI/full CI remain pending until verified. Maintain dua/runtime gates and prior approvals.

## Next practical priority
Use rest-space per-stroke coordinates and a validated skinning mesh to move embroidery, outline and paint together. Test attachment invariance under deformation, occlusion and foot contacts. Then benchmark real Taichi, Slang and LuisaCompute only if dependencies and licensing are confirmed. No external runtime required for this batch.
