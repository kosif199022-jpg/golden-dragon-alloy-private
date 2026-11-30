---
name: magic-pen
description: Rebuild supplied video or audio into a coherent animated reel using Red Rose, Living Pen, Magic Ink, available ChatGPT visual tools, and verified media processing. Use for القلم السحري, إعادة إخراج الفيديو, موشن جرافيك للشخصيات, or lip-sync animation.
---

# Magic Pen — القلم السحري

A production workflow, not a new standalone rendering engine. Default target: about 30 seconds, respecting requested duration and aspect ratio. Preserve all existing Red Rose approval, privacy, source rights, and quality gates.

1. Inspect the actual source with ffprobe or equivalent. Identify duration, audio streams, shot boundaries and dialogue. If the source is unavailable, request it rather than inventing it.
2. Extract original audio losslessly where feasible. Transcribe only for animation alignment or on request; flag uncertain words. Display captions only when requested and with owner-approved exact words.
3. Establish character sheets, palette, proportions, background layers, shot list and frame-exact timeline. Run Red Rose start, brief, styles menu and direct where available. Follow the storyboard approval gate.
4. Prefer native Living Pen for reference-guided drawing and Magic Ink for pose plans. Read living_pen/PRIMARY_DRAWING_METHOD.md, living_pen/MAGIC_INK.md and living_pen/BOOTSTRAP.md. Discover and verify operations before invoking them. Use available ChatGPT visual generation for approved independent assets, not as a substitute for requested native reference painting.
5. Animate each shot; align approximate or measured visemes with dialogue and track gestures, blinks and secondary motion. Report alignment accuracy honestly. Never present pose plans as rendered clips.
6. Assemble rendered shots using verified Red Rose montage or FFmpeg. Keep a shot manifest with frame counts, cuts and audio offsets. Export H.264 MP4, yuv420p, AAC; disclose any source audio re-encoding. No paid service or private upload without authorization.
7. Verify decode, duration, frame count, audio presence, synchronization, character continuity and representative frames. Run rose.py verify and check where available. Deliver actual output and material limitations, including which engines actually ran.

If the runtime is unavailable, use feasible available media tools and name the fallback. Do not claim native execution or installed capability without evidence.
