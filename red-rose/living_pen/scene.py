"""Versioned CPU scene evaluator. Rig stroke points use bone-local (u,v) units."""
import hashlib
import json
from pathlib import Path


from .magic_ink import pose


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"expected integer in [{low}, {high}]")
    return value


class LivingPen:
    def __init__(self, scene):
        from .render import rgb
        if scene["version"] != 1 or scene["style"] != "magic_ink":
            raise ValueError("unsupported scene version or style")
        self.width, self.height = (integer(scene[k], 2, 1920) for k in ("width", "height"))
        if self.width * self.height > 1_200_000:
            raise ValueError("scene exceeds pixel budget")
        self.frames = integer(scene["timeline"]["frames"], 1, 1800)
        self.fps = integer(scene["timeline"]["fps"], 1, 60)
        self.seed = integer(scene.get("seed", 0), 0, 2**32 - 1)
        self.background = rgb(scene.get("background", [255, 255, 255]))
        self.layers = scene["layers"]
        if not isinstance(self.layers, list) or len(self.layers) > 64:
            raise ValueError("expected at most 64 layers")
        ids = set()
        for layer in self.layers:
            if layer["kind"] == "reference":
                continue
            if layer["kind"] not in ("rig", "strokes"):
                raise ValueError("unknown layer kind")
            for mark in layer["strokes"]:
                key = mark["id"]
                if not isinstance(key, str) or not key or key in ids or len(ids) >= 256:
                    raise ValueError("expected unique stroke IDs within budget")
                ids.add(key)
        self.painter = None

    def render_frame(self, frame, reference=None):
        import numpy as np
        from .global_media import pigment_field
        from .render import rgb
        from .strokes import Stroke
        integer(frame, 0, self.frames - 1)
        canvas = np.empty((self.height, self.width, 3), dtype=float)
        canvas[:] = self.background
        for layer in self.layers:
            if layer["kind"] == "reference":
                if reference is None:
                    raise ValueError("reference RGB frame required")
                from .video_repaint import VideoPainter
                if reference.shape != (self.height, self.width, 3) or reference.dtype != np.uint8:
                    raise ValueError("expected scene-sized uint8 RGB reference")
                if layer.get("backend", "cpu") == "cpu":
                    from PIL import Image
                    from .story_painter import paint_reference
                    side = max(self.width, self.height)
                    if side > 768:
                        raise ValueError("CPU reference layers support up to 768px")
                    canvas[:] = paint_reference(Image.fromarray(reference), max(32, side), self.seed)[0]
                    continue
                if layer["backend"] != "numba":
                    raise ValueError("unknown reference backend")
                if self.painter is None:
                    self.painter = VideoPainter(self.width, self.height, self.seed)
                canvas[:] = self.painter.paint(reference)[0]
                continue
            joints = None
            if layer["kind"] == "rig":
                joints = pose(layer["clip"], frame / max(1, self.frames - 1))["joints"]
            for mark in layer["strokes"]:
                points = np.asarray(mark["points"], dtype=float)
                if joints is not None:
                    a, b = (np.asarray(joints[k][:2]) for k in mark["bone"])
                    dx, dy = b - a
                    points = layer["origin"] + layer["scale"] * (
                        a + points @ np.array([[dx, dy], [-dy, dx]]))
                brush = mark["brush"]
                stroke = Stroke(points, pressure=brush.get("pressure", 1),
                                tilt=brush.get("tilt", 0), pigment=brush["pigment"])
                digest = hashlib.sha256(mark["id"].encode()).digest()
                seed = self.seed ^ int.from_bytes(digest[:4], "big")
                mass = pigment_field(stroke, self.width, self.height,
                                     brush["medium"], brush["radius"], seed)
                alpha = -np.expm1(-mass[:, :, None])
                canvas += alpha * (np.asarray(rgb(brush["pigment"])) - canvas)
        return np.rint(canvas).astype(np.uint8)


def register(actions):
    command = actions.add_parser("scene", help="render a versioned Magic Ink scene frame")
    command.add_argument("spec", type=Path)
    command.add_argument("--reference", type=Path)
    command.add_argument("--frame", type=int, default=0)
    command.add_argument("--out", required=True, type=Path)
    command.add_argument("--approve-write", action="store_true")
    command.set_defaults(ext_func=run)


def run(args):
    if not args.approve_write:
        return 3
    try:
        from .render import png_bytes
        if args.spec.stat().st_size > 2_000_000 or args.out.suffix.lower() not in (".png", ".mp4"):
            raise ValueError("expected bounded JSON input and PNG or MP4 output")
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        if isinstance(spec, dict) and "timeline" not in spec and "fps" in spec and "frames" in spec:
            if args.reference is not None:
                raise ValueError("procedural scene does not accept a reference image")
            from .unified_scene import LivingPenScene, export
            print(json.dumps(export(LivingPenScene(spec), args.out, True, args.frame)))
            return 0
        scene = LivingPen(spec)
        reference = None
        if args.reference:
            import numpy as np
            from PIL import Image
            with Image.open(args.reference) as image:
                if image.size != (scene.width, scene.height):
                    raise ValueError("reference size must match scene")
                reference = np.asarray(image.convert("RGB"))
        if args.out.suffix.lower() == ".mp4":
            export_video(scene, args.out, reference)
            return 0
        data = png_bytes(scene.render_frame(args.frame, reference))
        with args.out.open("xb") as stream:
            stream.write(data)
    except (ValueError, KeyError, TypeError, OSError, ImportError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    return 0

def export_video(scene, output, reference=None):
    import os
    import subprocess
    import tempfile

    if output.exists() or scene.width % 2 or scene.height % 2:
        raise ValueError("video requires a new output and even dimensions")
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        target = Path(staging) / "frames.mp4"
        command = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                   "-s", f"{scene.width}x{scene.height}", "-r", str(scene.fps),
                   "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(target)]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            try:
                for frame in range(scene.frames):
                    encoder.stdin.write(scene.render_frame(frame, reference).tobytes())
            finally:
                encoder.stdin.close()
            if encoder.wait():
                raise ValueError("video encoding failed")
        decode = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams",
                                 "v:0", "-show_entries", "stream=nb_read_frames",
                                 "-of", "csv=p=0", str(target)], capture_output=True)
        if decode.returncode or decode.stderr or decode.stdout.strip() != str(scene.frames).encode():
            raise ValueError("encoded frame count mismatch")
        os.link(target, output)
