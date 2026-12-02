"""Living Pen ink scenes cut and lettered in the measured dua-reel style.

shots: list of dict(image, start, end, text) in song seconds. Each shot is painted by
``ink_wash.InkScene`` (coloured ink: lines drawn, colour washes in fast so the white
line stays readable), the line is rebuilt with real fonts, the header lockup rides on
top of everything, shots are joined with zoom-blur whips, the film opens from black
and dips to black before the last shot. Writes only with approval, new file only.
"""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from .dua_reel_style import H, OPEN_BLACK, W, WHIP, DuaStyle, ease, whip
from .ink_wash import InkScene

DRAW = (0.0, 0.30)
WASH = (0.0, 0.24)
BLOOM = (0.10, 0.45)
TEXT_START = 8          # frames into a shot when the line starts to appear


def _phase(q, span):
    a, b = span
    return ease((q - a) / (b - a))


def _band(h=H, w=W, y=955, sigma=170, strength=.32):
    yy = np.arange(h, dtype=np.float32)[:, None, None]
    return 1 - strength * np.exp(-((yy - y) / sigma) ** 2)


def shot_frames(style, shot, n, fps, seed):
    from PIL import Image
    with Image.open(shot["image"]) as im:
        rgb = np.asarray(im.convert("RGB"))
    scene = InkScene(rgb, W, H, seed=seed, style="color")
    band = _band()
    for i in range(n):
        q = i / max(1, n - 1)
        scene.draw_until(_phase(q, DRAW))
        # shots open on colour already half in (no blank paper flash between shots)
        img = scene.compose(.5 + .5 * _phase(q, WASH), .3 + .7 * _phase(q, BLOOM))
        f = scene.frame(img, 1.0 + .06 * ease(q), (0.0, -.1 * ease(q))) * band
        yield style.shot_text(f, shot.get("text", ""), i, n, TEXT_START)


def render(job, output, approved=False):
    if not approved:
        raise PermissionError("--approve-write required")
    out = Path(output).absolute()
    if out.exists() or out.suffix.lower() != ".mp4" or not out.parent.is_dir():
        raise ValueError("unused .mp4 destination required")
    fps = int(job.get("fps", 30))
    shots = job["shots"]
    t0 = float(shots[0]["start"])
    bounds = [round((s["start"] - t0) * fps) for s in shots] + [round((shots[-1]["end"] - t0) * fps)]
    lengths = [b - a for a, b in zip(bounds, bounds[1:])]
    if any(n < 2 * WHIP + 12 for n in lengths):
        raise ValueError("shot too short for whip and text")
    total = bounds[-1]
    style = DuaStyle(job["fonts"], job["month"], job["day_ar"], job["weekday"], job["date"], job.get("handle", "@elkosif"))
    dip_before_last = bool(job.get("dip_before_last", True)) and len(shots) > 1
    with tempfile.TemporaryDirectory(prefix="dua-ink-", dir=out.parent) as td:
        silent = Path(td) / "v.mp4"
        proc = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
                                 "-video_size", f"{W}x{H}", "-framerate", str(fps), "-i", "pipe:0", "-c:v", "libx264",
                                 "-profile:v", "high", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                                 "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(silent)],
                                stdin=subprocess.PIPE)
        frame_no = 0
        try:
            for k, (shot, n) in enumerate(zip(shots, lengths)):
                frames = shot_frames(style, shot, n, fps, 7 + k)
                last = k == len(shots) - 1
                dip_out = dip_before_last and k == len(shots) - 2
                dip_in = dip_before_last and last
                for i, f in enumerate(frames):
                    if k == 0 and i < OPEN_BLACK:
                        f = f * ease((i + 1) / OPEN_BLACK)                   # open from black
                    elif k > 0 and i < WHIP:
                        f = f * ease((i + 1) / WHIP) if dip_in else whip(f, f, WHIP + i, 2 * WHIP)
                    if not last and i >= n - WHIP:
                        j = i - (n - WHIP)
                        f = f * (1 - ease((j + 1) / WHIP)) if dip_out else whip(f, f, j, 2 * WHIP)
                    f = style.header_on(f, frame_no)
                    proc.stdin.write(np.rint(f).clip(0, 255).astype(np.uint8).tobytes())
                    frame_no += 1
            proc.stdin.close()
            if proc.wait(timeout=3600):
                raise ValueError("encoder failed")
        finally:
            if proc.poll() is None:
                proc.kill(); proc.wait()
        target = Path(td) / out.name
        secs = total / fps
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-i", str(silent), "-ss", f"{t0:.3f}", "-t", f"{secs:.3f}",
                        "-i", str(job["audio"]), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", f"afade=t=in:d=0.15,afade=t=out:st={secs - .6:.3f}:d=0.6", "-c:a", "aac", "-b:a", "320k",
                        "-movflags", "+faststart", str(target)], check=True, timeout=600)
        meta = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                                                   "-show_entries", "stream=nb_read_frames,width,height", "-of", "json",
                                                   str(target)], timeout=600))["streams"][0]
        if (int(meta["nb_read_frames"]), meta["width"], meta["height"]) != (total, W, H):
            raise ValueError(f"video QA mismatch {meta}")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(target), "-f", "null", "-"], check=True, timeout=900)
        with out.open("xb") as dst, target.open("rb") as src:
            shutil.copyfileobj(src, dst)
    return dict(ok=True, output=str(out), frames=total, seconds=round(total / fps, 3), shot_frames=lengths)
