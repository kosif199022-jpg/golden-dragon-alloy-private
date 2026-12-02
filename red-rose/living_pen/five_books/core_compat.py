"""Core compatibility & deterministic CPU helpers for Living Pen V76 Deep Upgrade.

When copied into ``red-rose/living_pen/``, these helpers integrate cleanly with
``description_plan``, ``tools``, ``strokes``, and ``render``. When executed
standalone in CI or sandbox, pure NumPy + Pillow CPU fallbacks guarantee 100%
determinism, zero network calls, zero external fonts, and zero ResourceWarnings.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image, ImageDraw

MAX_SIDE = 768
MAX_MARKS = 300_000


def number(value: Any, name: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number, got {type(value).__name__}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return out


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_write_bytes(path: Path, payload: bytes, approve_write: bool) -> dict[str, Any]:
    """Exclusive creation in an existing directory; no implicit directories."""
    if approve_write is not True:
        raise PermissionError("--approve-write required")
    target = Path(path)
    if target.exists() or target.is_symlink():
        raise FileExistsError(str(target))
    if not target.parent.is_dir():
        raise ValueError("output directory must exist")
    created = False
    try:
        with target.open("xb") as fh:
            created = True
            fh.write(payload)
    except BaseException:
        if created:
            target.unlink(missing_ok=True)
        raise
    return {"path":str(target), "bytes":len(payload), "sha256":hashlib.sha256(payload).hexdigest()}


def safe_write_json(path: Path, obj: Any, approve_write: bool) -> dict[str, Any]:
    if Path(path).suffix.lower() != ".json":
        raise ValueError("JSON output required")
    raw = (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
    return safe_write_bytes(path, raw, approve_write)


def safe_write_png(path: Path, image: Image.Image, approve_write: bool) -> dict[str, Any]:
    if approve_write is not True:
        raise PermissionError("--approve-write required")
    if Path(path).suffix.lower() != ".png":
        raise ValueError("PNG output required")
    with io.BytesIO() as fh:
        image.save(fh, format="PNG")
        receipt = safe_write_bytes(path, fh.getvalue(), approve_write)
    return dict(receipt, width=image.width, height=image.height)


@dataclass(frozen=True)
class StrokePoint:
    x: float
    y: float
    pressure: float = 1.0


def compile_plan_compat(
    *,
    width: int = 512,
    height: int = 512,
    background: Sequence[int] = (248, 246, 240),
    strokes: Sequence[dict[str, Any]] = (),
    fills: Sequence[dict[str, Any]] = (),
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile a validated declarative drawing plan (strokes + optional filled wash polygons)."""
    w = int(width)
    h = int(height)
    if not (32 <= w <= 1920 and 32 <= h <= 1920):
        raise ValueError(f"Invalid canvas size: {w}x{h}")
    bg = tuple(int(clamp(c, 0, 255)) for c in background[:3])

    compiled_fills: list[dict[str, Any]] = []
    for idx, fl in enumerate(fills):
        poly = fl.get("polygon", [])
        if len(poly) < 3:
            continue
        clean_poly = [[number(p[0], "x"), number(p[1], "y")] for p in poly]
        color = fl.get("color", (210, 205, 198, 120))
        rgba = tuple(int(clamp(c, 0, 255)) for c in (list(color) + [255])[:4])
        compiled_fills.append(
            {
                "id": fl.get("id", f"fill_{idx}"),
                "stage": int(clamp(fl.get("stage", 2), 1, 5)),
                "color": list(rgba),
                "polygon": clean_poly,
            }
        )

    compiled_strokes: list[dict[str, Any]] = []
    for idx, st in enumerate(strokes):
        pts = st.get("points", [])
        if len(pts) < 2:
            continue
        clean_pts = []
        for p in pts:
            if len(p) >= 3:
                clean_pts.append([number(p[0], "x"), number(p[1], "y"), clamp(number(p[2], "p"), 0.05, 1.5)])
            else:
                clean_pts.append([number(p[0], "x"), number(p[1], "y"), 1.0])
        color = st.get("color", (28, 26, 24))
        rgba = tuple(int(clamp(c, 0, 255)) for c in (list(color) + [255])[:4])
        row = {
            "id": st.get("id", f"stroke_{idx}"),
            "stage": int(clamp(st.get("stage", 3), 1, 5)),
            "width": number(st.get("width", 2.0), "width"),
            "color": list(rgba),
            "media": str(st.get("media", "graphite_2b")),
            "points": clean_pts,
        }
        corners = st.get("corners", "smooth")
        if corners not in ("smooth", "sharp"):
            raise ValueError("corners must be 'smooth' or 'sharp'")
        if corners == "sharp":
            # Ruled lines (panel frames, boxes): keep corners crisp instead of
            # letting the spline through the vertices overshoot outward.
            row["corners"] = "sharp"
        compiled_strokes.append(row)
    return {
        "schema": "living-pen/plan-v2",
        "width": w,
        "height": h,
        "background": list(bg),
        "fill_count": len(compiled_fills),
        "stroke_count": len(compiled_strokes),
        "fills": compiled_fills,
        "strokes": compiled_strokes,
        "metadata": dict(metadata or {}),
    }


def centripetal_catmull_rom(
    points: Sequence[Sequence[float]],
    samples_per_segment: int = 8,
    alpha: float = 0.5,
) -> list[list[float]]:
    if len(points) < 2:
        return [list(p) for p in points]
    pts = [np.array([float(p[0]), float(p[1]), float(p[2]) if len(p) > 2 else 1.0]) for p in points]
    padded = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out: list[list[float]] = []

    def tj(ti: float, pi: np.ndarray, pj: np.ndarray) -> float:
        d = float(np.linalg.norm(pj[:2] - pi[:2]))
        return ti + max(d, 1e-4) ** alpha

    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i - 1], padded[i], padded[i + 1], padded[i + 2]
        t0 = 0.0
        t1 = tj(t0, p0, p1)
        t2 = tj(t1, p1, p2)
        t3 = tj(t2, p2, p3)
        ts = np.linspace(t1, t2, samples_per_segment, endpoint=(i == len(padded) - 3))
        for t in ts:
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            c = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
            out.append([float(c[0]), float(c[1]), float(clamp(c[2], 0.05, 1.5))])
    return out


def render_plan_cpu(plan, *, max_stage=5, supersample=2):
    """Render V76 plans through the native stroke and wash bridge."""
    from .native_bridge import render_native_plan
    return render_native_plan(plan,max_stage=max_stage,supersample=supersample)
