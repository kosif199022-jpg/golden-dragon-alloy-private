"""Channel scene: native language lessons drive one animated Living Pen ink shot.

Each of the nine native lessons in ``language_lab`` emits a verified animation
curve (C, C++, Rust, TypeScript, JavaScript, Ruby, Go, Java, Python). This module
is the missing consumer: it maps every curve to one Disney-principle channel of a
small ink creature and renders the shot with the existing swept soft-nib brush
(``story_painter.apply_mark``), then encodes and decodes the MP4 through FFmpeg.

Original implementation. No network, paid service or generated imagery.
Honest scope: a stylised single-character study, not a general character rig.
The hop height is the renderer's own parabola; the deformation, timing, overlap,
blink, wind, splash, tail and camera come from the native channel curves.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from .language_lab import LESSONS, PARITY_TOL, parity_error, run_lesson, sample_channel
from .story_painter import apply_mark

SCHEMA = "living-pen.channel-scene.v1"
DESIGN_W, DESIGN_H = 360, 640
SIZES = {"preview": 1, "hd": 2, "final": 3}  # final = 1080x1920 (owner export standard)
INK = (38, 28, 34)
PAPER = (244, 236, 220)
ROSE = (190, 54, 70)
SCARF = (46, 92, 140)
WATER = (92, 140, 176)
HOPS = 3

# channel -> (lesson, start fraction, end fraction): where the curve plays in the shot.
CHANNEL_MAP = {
    "body.squash_stretch": ("squash", 0.0, 1.0),
    "hair.overlap": ("overlap", 0.0, 1.0),
    "body.anticipation": ("anticipate", 0.0, 1.0),
    "timing.slow_in_out": ("ease", 0.0, 1.0),
    "rod.follow_through": ("cast", 0.15, 0.85),
    "face.blink": ("blink", 0.30, 0.50),
    "cloth.wind": ("gust", 0.0, 1.0),
    "water.splash": ("splash", 0.66, 1.0),
    "camera.emphasis": ("camera", 0.55, 0.95),
}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_receipt(receipt, lesson):
    """Accept a saved lesson receipt only if its hash and native/reference parity hold."""
    if not isinstance(receipt, dict) or receipt.get("schema") != "living-pen.native-lesson.v1":
        raise ValueError("not a native lesson receipt")
    if receipt.get("lesson") != lesson or receipt.get("fallback") is not False or receipt.get("native_execution") is not True:
        raise ValueError("receipt is not a native run of " + lesson)
    values = receipt.get("values")
    if not isinstance(values, list) or not 16 <= len(values) <= 720 or not all(
            isinstance(v, (int, float)) and math.isfinite(v) for v in values):
        raise ValueError("invalid receipt values")
    if _sha(json.dumps(values, separators=(",", ":")).encode()) != receipt.get("curve_sha256"):
        raise ValueError("receipt curve hash mismatch: " + lesson)
    if parity_error(lesson, values) > PARITY_TOL:
        raise ValueError("receipt curve disagrees with reference: " + lesson)
    return receipt


def collect_channels(frames, receipts_dir=None, run_missing=True, allow_missing=False):
    """Return {channel: receipt} plus a list of channels that could not be produced."""
    channels, missing = {}, []
    for channel, (lesson, _, _) in CHANNEL_MAP.items():
        receipt = None
        if receipts_dir is not None:
            path = Path(receipts_dir) / f"{lesson}.json"
            if path.is_file():
                if path.stat().st_size > 2_000_000:
                    raise ValueError("receipt too large")
                receipt = verify_receipt(json.loads(path.read_text(encoding="utf-8")), lesson)
        if receipt is None and run_missing:
            try:
                receipt = run_lesson(lesson, frames)
            except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
                if not allow_missing:
                    raise RuntimeError(f"{lesson} ({LESSONS[lesson][0]}) unavailable: {exc}") from exc
        if receipt is None:
            missing.append(channel)
        else:
            channels[channel] = receipt
    if not channels:
        raise RuntimeError("no native channel available")
    return channels, missing


class ChannelScene:
    def __init__(self, channels, frames=96, fps=24, size="preview", seed=11):
        if type(frames) is not int or not 24 <= frames <= 720:
            raise ValueError("frames must be 24..720")
        if fps not in (24, 25, 30):
            raise ValueError("fps must be 24, 25 or 30")
        if size not in SIZES:
            raise ValueError("size must be one of " + ", ".join(SIZES))
        if not frames >= fps:
            raise ValueError("shot must last at least one second")
        self.channels = dict(channels)
        self.n, self.fps, self.s = frames, fps, SIZES[size]
        self.w, self.h = DESIGN_W * self.s, DESIGN_H * self.s
        rng = np.random.default_rng(seed)
        grain = rng.normal(0, 3.2, (self.h // 4 + 1, self.w // 4 + 1)).repeat(4, 0).repeat(4, 1)[:self.h, :self.w]
        self.paper = np.clip(np.asarray(PAPER, np.float32) + grain[..., None], 0, 255).astype(np.float32)
        self.ground = 470.0
        self.ground_line = [(x, self.ground + 2.2 * math.sin(x * .045) + 1.2 * math.sin(x * .13)) for x in range(-200, 760, 6)]
        self.droplets = rng.uniform(-1, 1, (7, 2))

    # -- channel access -------------------------------------------------
    def value(self, channel, frame, muted=()):
        if channel in muted or channel not in self.channels:
            return 0.0
        _, a, b = CHANNEL_MAP[channel]
        start, end = round(a * (self.n - 1)), round(b * (self.n - 1))
        return sample_channel(self.channels[channel], frame, start, end)

    # -- drawing helpers (design space -> pixels) -------------------------
    def _stroke(self, canvas, pts, radius, color, opacity=.9, view=None):
        cx, cy, zoom = view
        pts = [((x - cx) * zoom + DESIGN_W / 2, (y - cy) * zoom + DESIGN_H * .55) for x, y in pts]
        r = max(.5, min(32, radius * zoom * self.s))
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            seg = math.hypot(x1 - x0, y1 - y0) * self.s
            steps = max(1, math.ceil(seg / max(.8, r * .7)))
            for k in range(steps):
                t = (k + .5) / steps
                x = (x0 + (x1 - x0) * t) * self.s
                y = (y0 + (y1 - y0) * t) * self.s
                if 0 <= x < self.w and 0 <= y < self.h:
                    dx = (x1 - x0) * self.s / steps * .5
                    dy = (y1 - y0) * self.s / steps * .5
                    apply_mark(canvas, (x, y, max(-64, min(64, dx)), max(-64, min(64, dy)), r, opacity, *color))

    def _fill_ellipse(self, canvas, cx, cy, rx, ry, color, alpha, view):
        vx, vy, zoom = view
        px = ((cx - vx) * zoom + DESIGN_W / 2) * self.s
        py = ((cy - vy) * zoom + DESIGN_H * .55) * self.s
        ax, ay = rx * zoom * self.s, ry * zoom * self.s
        x0, x1 = max(0, int(px - ax - 2)), min(self.w, int(px + ax + 3))
        y0, y1 = max(0, int(py - ay - 2)), min(self.h, int(py + ay + 3))
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.sqrt(((xx - px) / max(ax, 1e-3)) ** 2 + ((yy - py) / max(ay, 1e-3)) ** 2)
        a = np.clip((1 - d) * min(ax, ay) * .9, 0, 1)[..., None] * alpha
        dst = canvas[y0:y1, x0:x1]
        dst += (np.asarray(color, np.float32) - dst) * a

    @staticmethod
    def _ellipse_pts(cx, cy, rx, ry, n=40, a0=0, a1=2 * math.pi):
        return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

    # -- one frame ------------------------------------------------------
    def pose(self, frame, muted=()):
        q = frame / (self.n - 1)
        v = lambda c: self.value(c, frame, muted)
        travel = v("body.anticipation")                 # Rust: pull back, then dash
        x = 115 + 165 * travel
        phase = math.fmod(q * HOPS, 1.0)
        hop = 1 - (2 * phase - 1) ** 2                  # renderer parabola, same 3-hop clock as the C curve
        sq = v("body.squash_stretch")                   # C: stretch in flight, squash at contact
        sy = 1 + .30 * sq
        sx = 1 / sy                                     # area preserved: sx * sy = 1
        rx, ry = 34 * sx, 38 * sy
        cy = self.ground - ry - 70 * hop
        return dict(q=q, x=x, cy=cy, rx=rx, ry=ry, hop=hop, sq=sq,
                    hair=v("hair.overlap"), tail=v("rod.follow_through"), blink=v("face.blink"),
                    wind=v("cloth.wind"), splash=v("water.splash"),
                    cam=v("timing.slow_in_out"), zoom=1 + .16 * v("camera.emphasis"))

    def render(self, frame, muted=()):
        if type(frame) is not int or not 0 <= frame < self.n:
            raise ValueError("frame outside shot")
        p = self.pose(frame, muted)
        # TypeScript slow-in/out camera pan, half-tracking the character; base zoom frames the action
        view = (100 + 80 * p["cam"] + .5 * p["x"], 405, 1.7 * p["zoom"])
        c = self.paper.copy()
        # ground and distant hills (static set, moves only with the camera)
        self._stroke(c, [(x * .6 + 40, 360 + 28 * math.sin(x * .02)) for x in range(-250, 900, 20)], 1.1, (170, 160, 150), .45, view)
        self._stroke(c, self.ground_line, 1.6, INK, .85, view)
        # puddle + splash (Java parabola)
        self._fill_ellipse(c, 300, self.ground + 4, 46, 6, WATER, .55, view)
        if p["splash"] > 1e-3:
            for i, (dx, dy) in enumerate(self.droplets):
                h = p["splash"] * (26 + 14 * dy)
                px = 300 + dx * 42 * (.4 + p["splash"])
                self._fill_ellipse(c, px, self.ground - h, 3.2, 4.2, WATER, .9, view)
        # contact shadow shrinks with hop height
        self._fill_ellipse(c, p["x"], self.ground + 3, 36 * (1 - .45 * p["hop"]), 5, (120, 108, 100), .35, view)
        bx, by, rx, ry = p["x"], p["cy"], p["rx"], p["ry"]
        # tail swings on an arc (JavaScript follow-through)
        ta = math.pi * .95 - .9 * p["tail"]
        tail = [(bx - rx * .9 + k * 9 * math.cos(ta - k * .25), by + ry * .35 - k * 9 * math.sin(ta - k * .25)) for k in range(5)]
        self._stroke(c, tail, 2.6, INK, .9, view)
        # scarf flutters in the gust (Go)
        scarf = []
        for k in range(9):
            s = k / 8
            scarf.append((bx - rx * .2 - 46 * s, by - ry * .05 + 10 * s + 16 * s * p["wind"] * math.sin(6 * s - 9 * p["q"])))
        self._stroke(c, scarf, 4.2, SCARF, .92, view)
        # body: ink wash fill + swept outline
        self._fill_ellipse(c, bx, by, rx, ry, ROSE, .88, view)
        self._stroke(c, self._ellipse_pts(bx, by, rx, ry), 2.1, INK, .95, view)
        # hair tuft lags behind the head (C++ damped spring overlap)
        top = (bx, by - ry)
        for k, spread in enumerate((-.35, 0, .35)):
            ang = -math.pi / 2 + spread + .95 * p["hair"]
            tip = (top[0] + 20 * math.cos(ang), top[1] + 20 * math.sin(ang))
            mid = (top[0] + 11 * math.cos(ang - .25), top[1] + 11 * math.sin(ang - .25))
            self._stroke(c, [top, mid, tip], 1.6, INK, .9, view)
        # eyes with eyelid closing (Ruby blink)
        for ex in (bx + rx * .15, bx + rx * .55):
            ey = by - ry * .2
            open_r = 6.5 * max(.08, 1 - p["blink"])
            self._fill_ellipse(c, ex, ey, 5.2, open_r, (252, 248, 240), 1, view)
            if p["blink"] < .85:
                self._fill_ellipse(c, ex + 1.4, ey + .6, 2.4, 2.6 * max(.15, 1 - p["blink"]), INK, 1, view)
            self._stroke(c, [(ex - 5.5, ey - open_r), (ex + 5.5, ey - open_r)], 1.1, INK, .9, view)
        return np.rint(c).clip(0, 255).astype(np.uint8)

    def ablation(self, samples=12):
        """Mean absolute pixel change when each channel is muted, over evenly spaced frames."""
        idx = sorted({round(i * (self.n - 1) / (samples - 1)) for i in range(samples)})
        base = {}
        out = {}
        for ch in CHANNEL_MAP:
            if ch not in self.channels:
                continue
            # also test the frame where this channel peaks, so short actions (a blink) are not missed
            peak = max(range(self.n), key=lambda f: abs(self.value(ch, f)))
            diffs = []
            for i in sorted(set(idx) | {peak}):
                if i not in base:
                    base[i] = self.render(i).astype(np.int16)
                diffs.append(float(np.abs(base[i] - self.render(i, muted=(ch,)).astype(np.int16)).mean()))
            out[ch] = round(max(diffs), 4)
        return out


def export(scene, output, approved=False, crf=17, ablation=True):
    if not approved:
        raise PermissionError("--approve-write required")
    out = Path(output).absolute()
    if out.exists() or out.is_symlink() or not out.parent.is_dir() or out.suffix.lower() not in (".mp4", ".png"):
        raise ValueError("unused .mp4 or .png destination required")
    effects = scene.ablation() if ablation else {}
    inert = [ch for ch, d in effects.items() if d < .02]
    if inert:
        raise ValueError("channel has no visible effect: " + ", ".join(inert))
    with tempfile.TemporaryDirectory(prefix="living-pen-chan-", dir=out.parent) as td:
        target = Path(td) / out.name
        if out.suffix.lower() == ".png":
            from PIL import Image
            Image.fromarray(scene.render(scene.n // 2)).save(target)
            frames_ok = 1
        else:
            if not all(shutil.which(x) for x in ("ffmpeg", "ffprobe")):
                raise ImportError("ffmpeg and ffprobe required")
            cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pixel_format", "rgb24",
                   "-video_size", f"{scene.w}x{scene.h}", "-framerate", str(scene.fps), "-i", "pipe:0",
                   "-c:v", "libx264", "-profile:v", "high", "-preset", "slow", "-crf", str(int(crf)),
                   "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                   "-movflags", "+faststart", str(target)]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            try:
                for i in range(scene.n):
                    proc.stdin.write(scene.render(i).tobytes())
                proc.stdin.close()
                if proc.wait(timeout=600):
                    raise ValueError("encoder failed")
            finally:
                if proc.poll() is None:
                    proc.kill(); proc.wait()
            meta = json.loads(subprocess.check_output(
                ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                 "stream=nb_read_frames,width,height,codec_name,pix_fmt", "-of", "json", str(target)], timeout=120))["streams"][0]
            frames_ok = int(meta["nb_read_frames"])
            if (frames_ok, meta["width"], meta["height"]) != (scene.n, scene.w, scene.h):
                raise ValueError("video QA mismatch")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(target), "-f", "null", "-"],
                           check=True, timeout=300)
        with out.open("xb") as dst, target.open("rb") as src:
            shutil.copyfileobj(src, dst)
    data = out.read_bytes()
    return dict(ok=True, schema=SCHEMA, output=str(out), sha256=_sha(data), width=scene.w, height=scene.h,
                fps=scene.fps, frames=frames_ok, seconds=round(scene.n / scene.fps, 3),
                channels={ch: dict(lesson=r["lesson"], language=r["language"], principle=r.get("principle"),
                                   curve_sha256=r["curve_sha256"], parity=r.get("parity_max_abs_error"))
                          for ch, r in scene.channels.items()},
                ablation_max_mean_abs_px=effects,
                scope="stylised single-character study; hop height is a renderer parabola")


def _handle(args):
    try:
        if not args.approve_write:
            raise PermissionError("--approve-write required")
        channels, missing = collect_channels(args.frames, args.receipts, True, args.allow_missing)
        scene = ChannelScene(channels, args.frames, args.fps, args.size, args.seed)
        result = export(scene, args.out, True, args.crf, not args.no_ablation)
        result["missing_channels"] = missing
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except PermissionError as e:
        print(json.dumps(dict(ok=False, error=str(e)))); return 3
    except (ValueError, TypeError, OSError, ImportError, RuntimeError, subprocess.SubprocessError) as e:
        print(json.dumps(dict(ok=False, error=str(e)))); return 1


def _add_args(p):
    p.add_argument("--out", required=True)
    p.add_argument("--frames", type=int, default=96)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--size", choices=list(SIZES), default="preview")
    p.add_argument("--seed", type=int, default=11)
    p.add_argument("--crf", type=int, default=17, choices=range(10, 29), metavar="10..28")
    p.add_argument("--receipts", type=Path, help="folder of saved <lesson>.json receipts (verified)")
    p.add_argument("--allow-missing", action="store_true", help="render without channels whose runtime is absent (reported)")
    p.add_argument("--no-ablation", action="store_true")
    p.add_argument("--approve-write", action="store_true")


def register(actions):
    p = actions.add_parser("channel-scene", help="nine native language lessons drive one animated ink shot")
    _add_args(p)
    p.set_defaults(ext_func=_handle)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    _add_args(ap)
    raise SystemExit(_handle(ap.parse_args()))
