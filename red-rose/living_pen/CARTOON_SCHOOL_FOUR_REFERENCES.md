# Cartoon school: four-reference distillation (2026-12-01)

These are original, bounded drawing exercises, not a transcription of the books. Source PDFs and drawings stay outside Git. Page numbers below refer to the supplied PDF page order.

| Source | Observed principle | Original implemented exercise | Limit |
|---|---|---|---|
| Steve Whitaker, Encyclopedia of Cartooning Techniques, pp.15–20,31–32 | modular animal construction; texture marks and brush variation | animal: head/torso geometry, four limbs, short mane marks | stylized construction study; no anatomical lion skeleton |
| Franklin Bishop, Cartoonist's Bible, pp.116–117,176–179 | pose planning and in-between drawings; eye/brow/mouth exaggeration | expression: smooth landmark interpolation among four named expressions | simplified facial geometry; no detailed mouth rig |
| Ryo Hirata, Drawing Manga: People and Poses, pp.8–13,31–34,37,50 | silhouette first, central axis, joint positions, rigid prop and hand contact | grip: two-link analytic IK, fixed segment lengths, shared hand/rod anchor | schematic 2D exercise; no full body mass or collision solver |
| TOON Guide, pp.3–5 | tapered ink and stable per-part variation | ink: deterministic tapered polygon with stroke-specific seed | outlined teacher exercise; polygon fill and full cel finish remain pending |

The equations and dimensions are new implementation choices, not book-supplied formulas. Only the cited sections were used for this batch. No claim that all 502 pages have been distilled or that 107 native engines were exercised in this change.

## Reproduce in red-rose

```
python rose.py pen cartoon-lesson grip --amount 0.5 --out grip-plan.json --approve-write
python rose.py pen teacher grip-plan.json --out grip.png --approve-write
python rose.py pen cartoon-lesson expression --emotion surprise --amount 1 --out face-plan.json --approve-write
python -m unittest test_cartoon_school -v
```

The command compiles the teacher plan before writing it; it refuses overwrite and missing approval. The six standalone geometry tests passed in the ChatGPT execution environment, including limb lengths and exact grip anchoring, deterministic ink and malformed-input rejection. Exact-head full CLI/renderer regression and owner-device visual review remain pending (owner device offline during this batch).

Next: attach these geometry channels to the shared scene IR, add multi-angle volume and true weighted balance, use native workers from the 107-language curriculum for meaningful distinct tasks, then test actual shots and whole-scene ablation. Do not modify main until release gates pass.
