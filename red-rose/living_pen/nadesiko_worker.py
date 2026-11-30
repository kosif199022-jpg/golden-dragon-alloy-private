"""Bounded Nadesiko turtle-style spiral worker with explicit Python fallback."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

from .description_plan import compile_plan
from .language_workers import _environment

VERSION = "3.8.12"
HERE = Path(__file__).resolve().parent
PROFILE = HERE / "runtime_profiles" / "nadesiko"
SOURCE = HERE / "workers" / "spiral.nako3"


def _reference(steps):
    return [[.5 + (.05 + .4*i/(steps-1))*math.cos(math.pi*i/4),
             .5 + (.05 + .4*i/(steps-1))*math.sin(math.pi*i/4)]
            for i in range(steps)]


def _native(steps, runtime_dir):
    node = shutil.which("node")
    if not node:
        raise FileNotFoundError("node")
    node = str(Path(node).resolve())
    package = (Path(runtime_dir).resolve() / "node_modules" / "nadesiko3")
    metadata = json.loads((package / "package.json").read_text(encoding="utf-8"))
    if (not isinstance(metadata,dict) or metadata.get("name") != "nadesiko3"
            or metadata.get("version") != VERSION):
        raise ValueError("unqualified Nadesiko version")
    entry = package / "src" / "cnako3.mjs"
    if not entry.is_file():
        raise FileNotFoundError(str(entry))
    template = SOURCE.read_text(encoding="utf-8")
    if template.count("__STEPS__") != 1:
        raise ValueError("invalid bundled native source")
    with tempfile.TemporaryDirectory() as cwd:
        script = Path(cwd) / "spiral.nako3"
        script.write_text(template.replace("__STEPS__", str(steps)), encoding="utf-8")
        kwargs = dict(cwd=cwd, env=_environment(), timeout=20,
                      capture_output=True, text=True, encoding="utf-8", check=True)
        version = subprocess.run([node, str(entry), "--version"], **kwargs).stdout.strip()
        if version != "v" + VERSION:
            raise ValueError("native version mismatch")
        raw = subprocess.run([node, str(entry), str(script)], **kwargs).stdout
    if len(raw) > 16384:
        raise ValueError("native output exceeds limits")
    return json.loads(raw), version


def _validate(points, steps):
    expected = _reference(steps)
    if not isinstance(points, list) or len(points) != steps:
        raise ValueError("invalid point count")
    for actual, target in zip(points, expected):
        if (not isinstance(actual, list) or len(actual) != 2 or
            any(type(x) not in (int, float) or not math.isfinite(x)
                or not 0 <= x <= 1 or abs(x-y) > 1e-10
                for x,y in zip(actual,target))):
            raise ValueError("native geometry validation failed")
    return [[round(x, 12) for x in pair] for pair in points]


def plan(steps=24, size=512, worker="auto", runtime_dir=PROFILE):
    if type(steps) is not int or not 8 <= steps <= 64:
        raise ValueError("steps must be 8..64")
    if type(size) is not int or not 32 <= size <= 1024:
        raise ValueError("size must be 32..1024")
    if worker not in ("auto", "nadesiko", "python"):
        raise ValueError("unknown spiral worker")
    failures = []
    actual, version = "python", None
    points = _validate(_reference(steps), steps)
    if worker != "python":
        try:
            native, version = _native(steps, runtime_dir)
            points = _validate(native, steps)
            actual = "nadesiko"
        except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
            version = None
            failures.append({"worker":"nadesiko", "reason":type(exc).__name__})
    spec = compile_plan(size, size, {}, [
        dict(points=points, width=3, rgb=[133,32,62], duration=2)])
    receipt = dict(requested=worker, executed=actual, version=version,
                   fallback=bool(failures), failures=failures, points=steps,
                   geometry_sha256=hashlib.sha256(
                       json.dumps(points,separators=(",",":")).encode()).hexdigest())
    return spec, receipt


def handle(args):
    if not args.approve_write:
        print(json.dumps({"ok":False,"error":"--approve-write required"}))
        return 3
    try:
        from .render import render_spec, png_bytes
        out = Path(args.out)
        if out.suffix.lower() != ".png" or out.exists():
            raise ValueError("new PNG output required")
        spec, receipt = plan(args.steps,args.size,args.worker,args.runtime_dir)
        data = png_bytes(render_spec(spec))
        with out.open("xb") as f:
            f.write(data)
        print(json.dumps(dict(ok=True,output=str(out),
                              sha256=hashlib.sha256(data).hexdigest(),**receipt)))
        return 0
    except (OSError,ValueError,ImportError,TypeError) as exc:
        print(json.dumps({"ok":False,"error":str(exc)}))
        return 1


def register(actions):
    p = actions.add_parser("language-spiral",help="Nadesiko native procedural spiral")
    p.add_argument("--worker",choices=("auto","nadesiko","python"),default="auto")
    p.add_argument("--runtime-dir",type=Path,default=PROFILE,
                   help="trusted isolated npm profile directory")
    p.add_argument("--steps",type=int,default=24)
    p.add_argument("--size",type=int,default=512)
    p.add_argument("--out",required=True)
    p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
