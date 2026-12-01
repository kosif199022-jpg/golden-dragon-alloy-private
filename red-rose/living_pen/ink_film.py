"""Ink film: a beat-timed sequence of Chinese-ink scenes painted by Living Pen.

Each scene lasts a whole number of beats. Inside a scene the brush draws the
lines, the wash spreads, the crimson accent blooms, the camera pushes in slowly,
and a few ink petals drift. Scenes are joined by an ink-blot transition: the
blot floods the end of one scene and recedes over the blank paper of the next,
landing on the downbeat. Audio is the owner's track, cut to the chosen window.

Writes only with explicit approval to a new file. Original implementation.
"""
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from .ink_wash import INK, ACCENT, InkScene, ease, ink_wipe_mask
from .story_painter import apply_mark

# phases inside one scene, as fractions of its duration
DRAW = (0.00, 0.42)
WASH = (0.22, 0.70)
BLOOM = (0.52, 0.82)
WIPE_FRAMES = 9          # ink flood at the end of a scene (and recede at the start of the next)


def _phase(q, span):
    a, b = span
    return ease((q - a) / (b - a))


def _petals(seed, n=14):
    rng = np.random.default_rng(seed)
    return rng.random((n, 5))  # x, y, speed, size, colour pick


def render_scene_frames(scene, frames, fps, seed=0, first=False, last=False):
    """Yield uint8 frames for one scene (camera, petals, wipes)."""
    petals = _petals(seed)
    pan = ((seed % 3) - 1) * .25, -.15
    for i in range(frames):
        q = i / max(1, frames - 1)
        scene.draw_until(_phase(q, DRAW))
        img = scene.compose(_phase(q, WASH), _phase(q, BLOOM))
        zoom = 1.0 + .07 * ease(q)
        f = scene.frame(img, zoom, (pan[0] * ease(q), pan[1] * ease(q)))
        h, w = f.shape[:2]
        # drifting petals: ink and crimson, slow diagonal fall with sway (secondary action)
        t = i / fps
        for x, y, v, s, c in petals:
            px = (x * w + 40 * math.sin(t * 1.3 + y * 9) + t * 22) % w
            py = (y * h + t * (40 + 60 * v)) % h
            col = ACCENT if c < .35 else INK
            r = 2.2 + 3.5 * s
            ang = t * 2 + x * 6
            apply_mark(f, (px, py, r * math.cos(ang), r * math.sin(ang) * .5, r * .9, .55, *map(float, col)))
        # ink transitions on the beat
        blot = None
        if last and i >= frames - WIPE_FRAMES:
            blot = ink_wipe_mask(h, w, (i - (frames - WIPE_FRAMES) + 1) / WIPE_FRAMES, seed=seed + 11)
        if first and i < WIPE_FRAMES:
            blot = 1 - ink_wipe_mask(h, w, (i + 1) / WIPE_FRAMES, seed=seed + 5, origin=(.5, .45))
        if blot is not None:
            f = f * (1 - blot[..., None]) + INK * blot[..., None]
        yield np.rint(f).clip(0, 255).astype(np.uint8)


def render(plan, output, approved=False):
    """plan: dict(images=[...], audio=..., start=sec, beat=sec, beats_per_scene=int,
    width, height, fps, crf). Returns a QA receipt."""
    if not approved:
        raise PermissionError("--approve-write required")
    out = Path(output).absolute()
    if out.exists() or out.suffix.lower() != ".mp4" or not out.parent.is_dir():
        raise ValueError("unused .mp4 destination required")
    if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
        raise ImportError("ffmpeg and ffprobe required")
    from PIL import Image
    images = [Path(p) for p in plan["images"]]
    if not 1 <= len(images) <= 64 or not all(p.is_file() for p in images):
        raise ValueError("1..64 local images required")
    w, h, fps = int(plan.get("width", 1080)), int(plan.get("height", 1920)), int(plan.get("fps", 30))
    beat, per = float(plan["beat"]), int(plan.get("beats_per_scene", 4))
    if not (.2 <= beat <= 3 and 1 <= per <= 16 and fps in (24, 25, 30)):
        raise ValueError("invalid timing")
    # whole-frame scene lengths that stay locked to the beat grid (no drift)
    bounds = [round(k * per * beat * fps) for k in range(len(images) + 1)]
    lengths = [b - a for a, b in zip(bounds, bounds[1:])]
    total = bounds[-1]
    seconds = total / fps
    with tempfile.TemporaryDirectory(prefix="ink-film-", dir=out.parent) as td:
        silent = Path(td) / "video.mp4"
        cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
               "-video_size", f"{w}x{h}", "-framerate", str(fps), "-i", "pipe:0",
               "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", str(int(plan.get("crf", 17))),
               "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               str(silent)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        coverage = []
        try:
            for k, (img_path, n) in enumerate(zip(images, lengths)):
                with Image.open(img_path) as im:
                    rgb = np.asarray(im.convert("RGB"))
                scene = InkScene(rgb, w, h, seed=7 + k, style=plan.get("style", "mono"))
                for frame in render_scene_frames(scene, n, fps, seed=k, first=k > 0, last=k < len(images) - 1):
                    proc.stdin.write(frame.tobytes())
                coverage.append(dict(scene=img_path.name, frames=n, marks=scene.total_marks, **scene.coverage()))
            proc.stdin.close()
            if proc.wait(timeout=3600):
                raise ValueError("encoder failed")
        finally:
            if proc.poll() is None:
                proc.kill(); proc.wait()
        target = Path(td) / out.name
        audio = plan.get("audio")
        if audio:
            start = float(plan.get("start", 0))
            fade = min(1.0, seconds / 6)
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(silent), "-ss", f"{start:.3f}",
                            "-t", f"{seconds:.3f}", "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                            "-af", f"afade=t=in:d={fade*.5:.2f},afade=t=out:st={seconds-fade:.3f}:d={fade:.2f}",
                            "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", str(target)],
                           check=True, timeout=600)
        else:
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(silent), "-c", "copy",
                            "-movflags", "+faststart", str(target)], check=True, timeout=600)
        meta = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                                                   "stream=codec_type,nb_read_frames,width,height,duration",
                                                   "-of", "json", str(target)], timeout=600))["streams"]
        v = [s for s in meta if s["codec_type"] == "video"][0]
        if (int(v["nb_read_frames"]), v["width"], v["height"]) != (total, w, h):
            raise ValueError(f"video QA mismatch: {v} expected {(total, w, h)}")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(target), "-f", "null", "-"],
                       check=True, timeout=900)
        with out.open("xb") as dst, target.open("rb") as src:
            shutil.copyfileobj(src, dst)
    return dict(ok=True, output=str(out), width=w, height=h, fps=fps, frames=total, seconds=round(seconds, 3),
                audio=bool(audio), audio_streams=sum(s["codec_type"] == "audio" for s in meta),
                scene_frames=lengths, coverage=coverage)
