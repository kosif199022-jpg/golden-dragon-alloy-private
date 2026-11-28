# Living Pen Academy — unified drawing schools and teacher/student protocol
2026-11-28. Owner requested all schools developed together, including drawing from a description through a mathematical/physical teacher and a pen student. This is a design contract and staged implementation, not proof of an operating multi-agent system.

## One shared scene/stroke representation
1. Construction: lessons as landmarks, primitives, ordered curves and tool moves.
2. Measurement: normalized page coordinates (origin upper left), local object anchors, distances and angles; optional reference image landmarks with uncertainty, camera/perspective and scale. Never invent measured values without an image.
3. Reference synthesis: authorized images, provenance/license, measurements and abstract style statistics; no automatic copying of recognizable character parts or private sources. Original silhouettes, facial structure, costume and palette; similarity review. Changing colors alone does not establish originality.
4. Description/imagination: teacher translates requested scene into constraints and explicitly labeled design estimates; student requests missing geometry, resolves constraints and compiles native strokes. All four methods can supply the same scene plan, not independent engines.

## Teacher / student / examiner
Teacher: ask and answer a bounded checklist: canvas/aspect, camera, subject pose, silhouette, feature landmarks, relative distances, occlusion, material, palette, key/fill/rim light, depth, shadow and highlights. Separate measured, inferred and chosen values; attach confidence and source. For no reference, values are creative choices, not facts.
Student: validate coordinates, order and tool parameters; compile plans into native pen strokes; render with no external generator. Reject inconsistent or out-of-bounds constraints rather than silently clamping.
Examiner: compare rendered landmarks to plan, check proportion, contour, palette and lighting, report errors and request revisions within a fixed iteration budget. Do not mark subjective success without visual review. Preserve approved knowledge and measurements with source and version; no autonomous code edits, external model calls or memory upload without authorization.

Example (illustrative, not measured): bag on 1080x1920 canvas; upper left (0.58,0.48), width .16 of canvas, height .13; upper edge y=.48, lower edge y=.61. Define handle anchors relative to bag, curved outline, material leather, base sRGB #87543C, warm highlight #B77B57 and shadow #482C24. Teacher must specify light direction and occlusion, not a huge per-pixel list. Use region/curve/material descriptions; renderer computes pixels. True 3D effects require implemented surface geometry, lighting and material models, not just color lists.
Coordinate convention: x_px=x*(width-1), y_px=y*(height-1); distance in pixels uses both axis scales, normalized page values are not isotropic. Geometry may be described relative to named anchors and then resolved to a global canvas; no cycles or missing anchors.

## First checkpoint
Original normalized/anchor-relative stroke compiler in description_plan.py; output is native V74 qalam spec. It supports explicit points, pressure, RGB, nib width/angle, sequential timing and bounds. It does NOT parse prose, infer anatomy, search internet images, learn automatically, implement 3D illumination or dispatch actual model agents. Next: connect teacher schema to existing lesson generator, add measurement extraction with authorized reference assets, shape constraints and material/lighting stages. Continue eyes, nose, mouth, ears and whole face as one curriculum with every school represented in each lesson. Full CI and owner visual review required before release.
