# Primary Living Pen drawing method — 2026-11-29

Owner decision: preserve the proven painting method as the default workflow for reference-guided illustration, not a one-off script. Use native pen paths, not generated image substitutes. Existing qalam, academy, trace, teacher, motion, japan, media and attached-motion methods remain available for their respective tasks.

## Reusable workflow
1. Inspect authorized reference, aspect ratio, composition and style. Semantic analysis and decisions are currently made by the directing agent, not inferred by the brush engine.
2. Choose canvas, seed, and local output; start on blank RGB paper.
3. Underpainting (radius 18, stride 13, threshold 0), large forms (9,7,14), midtones (4,3,12), edges (2,2,10), fine details (1,1,9). Orient swept soft marks perpendicular to local luminance gradients; use local blurred colors, then unblurred colors for the finest pass. Finest dabs are near pixel size. This is reference reconstruction, not full semantic painting.
4. Measure cumulative mark counts and mean absolute RGB error (0..255) per pass; save versioned mark plan only with explicit local write approval.
5. Replay from blank without source, verify pixel SHA-256 and compare independently with the initial rendering. Preserve exact ordering and stage boundaries. Inspect faces, hands, edges and composition visually; MAE alone is not artistic quality.
6. For timelapse use story_commands.frames(plan, count=120), cumulative brush replay, equal time per pass. Encode through approved video workflow; FFprobe and full decode plus visual QA. This is drawing reveal, not character animation.
7. Record non-sensitive verified evidence; owner review before promotion. No automatic code changes. Preserve dua source/typography gates and all earlier approval rules.

## CLI
    python rose.py pen draw reference.png --out drawing.png --approve-write
    python rose.py pen story-plan reference.png --out strokes.json --approve-write
    python rose.py pen story-replay strokes.json --stage 5 --out replay.png --approve-write
    python -m unittest test_story_painter test_story_workflow test_story_commands -v

Stages 0..5; 0 is blank. Plan schema living-pen/story-v1; <=768 px per axis, <=300000 marks, <=40 MB serialized, finite validated fields. Source images and derived plans can contain private information; keep local, do not commit. No network, GPU or paid API. No overwrite. Existing legacy story command preserved. The new draw command checks exact independent replay before export.

## Evidence and limitations
18 focused tests passed locally (8 painter, 8 workflow, 2 commands). Tested blob hashes: story_painter a7d75f55d0e6a6ebb9319e160701bff40032cbc5; story_workflow c44f963d08ddd8577424c1417c8baa4d06705c33; story_commands c646cbb4589c86aa10e33436c731cab3da09ba4e; tests a43738a40dfe91ee8c6b895999c4018e92e97675 and ad07f097292f21777f1b93183ebb7a4a39143896. Command registration tested with argparse, full rose.py integration and repository CI pending.
Local reference sample 360x640: 39,382 marks; stage counts 0/1400/2296/5865/13348/39382; MAE 90.3337/17.1677/11.8471/7.8207/5.7854/3.0891. Replay matches previous output pixel for pixel, digest cc80359879fe0283bed7544a5a8c5dac851fa51f087d5696dca2484ca05678bd. 120-frame 5s clip at 24fps, 720x1280 upscaled, FFprobe and full decode passed; contact sheet inspected. No user reference or derived mark plan committed.
Next: independent structured scene construction, semantic layers, long curved pressure strokes, and attached animation. These remain experimental or unimplemented, not promised by this method. No universal style coverage or studio-quality claim. This branch is a candidate, not main.
