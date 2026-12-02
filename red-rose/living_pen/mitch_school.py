"""Mitch School — painted cartoon character pipeline for the Living Pen.

Original native implementation (numpy + Pillow + scipy) of the working
method taught in Mitch Leeuwe, *Mitch' Drawing Tips, volume 1* (2019).
Only short paraphrases of the principles and page numbers are kept here;
no text, image, character or layout from the book is copied, and the book
file itself never enters Git.  The demo character (a baby dragon) is an
original design.

Pipeline, one stage per book step:
  1. action line           – an S curve that tells the story drives the pose
  2. big shapes            – the character is built from 3D volumes
                             (ellipsoids, round cones) around that line
  3. silhouette check      – the mask must read on its own
  4. ink                   – thick/thin lines: heavier on the silhouette and
                             on the shadow side, thinner inside
  5. flat colors           – shapes coloured separately under the lines,
                             lines coloured as a darker tone of each shape
  6. paint                 – "if you can paint the sphere you can paint the
                             character": every volume is lit like a sphere
                             (light, core shadow, bounce, rim, highlight),
                             plus contact occlusion and a soft cast shadow
  7. details               – eyes, mouth, brows, blush, belly plates, spots

Each volume is a signed distance field, so lighting, occlusion, overlap
lines and the cast shadow all come from real geometry instead of guesses.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# --------------------------------------------------------------------------
# Book principles (paraphrased; page = PDF page of the owner's copy)
# --------------------------------------------------------------------------
PRINCIPLES: tuple[dict[str, Any], ...] = (
    {"id": "MT-01", "page": 4, "topic": "action line",
     "principle": "Decide the story in one short sentence, draw one flowing line that tells it, then hang the shapes on it.",
     "critic": "Does the pose still read if only the action line is shown?",
     "implemented_by": "ActionLine drives spine lean, head tilt and tail sweep"},
    {"id": "MT-02", "page": 4, "topic": "big shapes",
     "principle": "Build around the line with simple 3D volumes; think in volume, use S, C and straight lines.",
     "critic": "Is every part a readable volume before any detail is added?",
     "implemented_by": "Prim ellipsoids and round cones, stage 'construction'"},
    {"id": "MT-03", "page": 4, "topic": "silhouette",
     "principle": "Fill the drawing black; the pose and character must read from the silhouette alone.",
     "critic": "Are the limbs, tail and head separated by negative space?",
     "implemented_by": "stage 'silhouette' and silhouette_report()"},
    {"id": "MT-04", "page": 7, "topic": "expression forces",
     "principle": "Act the expression first; simplify the head to shapes and push/pull them with force arrows; squash and stretch.",
     "critic": "Do brows, mouth and head tilt push in the same direction?",
     "implemented_by": "Pose.expression drives brows, mouth and head tilt"},
    {"id": "MT-05", "page": 10, "topic": "paint the sphere",
     "principle": "Learn to paint one sphere (light, shadow, cast shadow); every surface of a character is a part of that sphere.",
     "critic": "Does each volume show light side, core shadow, bounce light and highlight?",
     "implemented_by": "shade(): wrap light, coloured core shadow, bounce, rim, specular"},
    {"id": "MT-06", "page": 11, "topic": "steps",
     "principle": "Work in steps: sketch, flat colour, basic shading, details, highlights. Values can come first, colour later.",
     "critic": "Can every intermediate stage be shown on its own?",
     "implemented_by": "render_stages() returns every step as its own image"},
    {"id": "MT-07", "page": 12, "topic": "big shapes first",
     "principle": "Paint big shapes first with a soft brush, add details on top with a harder brush.",
     "critic": "Are soft gradients under crisp details, not the other way round?",
     "implemented_by": "soft shading pass, then hard 2D detail strokes"},
    {"id": "MT-08", "page": 16, "topic": "clean ink",
     "principle": "Clean lines come from practice and confident strokes; smoothing helps but over-smoothing makes lines stiff.",
     "critic": "Does the line vary in weight instead of being one mechanical width?",
     "implemented_by": "ink(): width from silhouette and light, coloured per shape"},
    {"id": "MT-09", "page": 17, "topic": "colour shapes and lines",
     "principle": "Colour each shape separately under the lines, then colour the lines themselves; use a dual complementary scheme.",
     "critic": "Are the lines a darker tone of their shape rather than flat black?",
     "implemented_by": "flat stage + line colour = darker tone of local fill; teal backdrop vs warm body"},
    {"id": "MT-10", "page": 19, "topic": "perspective",
     "principle": "Rough sketch first, then horizon and vanishing points, then follow the grid.",
     "critic": "Do the ground ellipse and the cast shadow agree with the camera tilt?",
     "implemented_by": "Camera pitch sets the ground plane; the cast shadow is traced on it"},
    {"id": "MT-11", "page": 23, "topic": "composition",
     "principle": "Compose with big/medium/small shapes, thirds and a guided eye path.",
     "critic": "Does the eye land on the face first?",
     "implemented_by": "framing puts the eyes near the upper third; brightest value at the face"},
)


def principles() -> list[dict[str, Any]]:
    return [dict(p) for p in PRINCIPLES]


# --------------------------------------------------------------------------
# Small math helpers
# --------------------------------------------------------------------------
def _rot(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> np.ndarray:
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return (Rz @ Ry @ Rx).astype(np.float32)


def _norm(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


def _smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _hex(c: str) -> np.ndarray:
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


# --------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------
@dataclass
class Prim:
    name: str
    kind: str                      # 'ell' or 'cone'
    group: str
    color: str
    material: str = "skin"         # skin | eye | gloss | dark
    c: tuple = (0.0, 0.0, 0.0)     # ellipsoid centre
    r: tuple = (1.0, 1.0, 1.0)     # ellipsoid radii
    rot: tuple = (0.0, 0.0, 0.0)   # ellipsoid euler degrees
    a: tuple = (0.0, 0.0, 0.0)     # cone start
    b: tuple = (0.0, 1.0, 0.0)     # cone end
    r1: float = 0.1
    r2: float = 0.05
    gaze: tuple = (0.0, 0.0, 1.0)  # eyes only

    def sdf(self, P: np.ndarray) -> np.ndarray:
        if self.kind == "ell":
            R = _rot(*self.rot)
            q = (P - np.asarray(self.c, np.float32)) @ R        # world -> local
            r = np.asarray(self.r, np.float32)
            k0 = np.linalg.norm(q / r, axis=-1)
            k1 = np.linalg.norm(q / (r * r), axis=-1)
            outside = k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
            # the bound formula degenerates to 0 at the centre; inside use a
            # scaled-sphere estimate so interior points stay negative
            return np.where(k0 < 1.0, (k0 - 1.0) * float(min(r)), outside).astype(np.float32)
        if self.kind == "cone":
            return _round_cone(P, np.asarray(self.a, np.float32), np.asarray(self.b, np.float32), self.r1, self.r2)
        raise ValueError(f"unknown primitive kind {self.kind!r}")


def _round_cone(P, a, b, r1, r2):
    """Exact SDF of a round cone (two spheres joined by a tangent cone)."""
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = P - a
    y = pa @ ba
    z = y - l2
    xv = pa * l2 - y[:, None] * ba
    x2 = np.einsum("ij,ij->i", xv, xv)
    y2 = y * y * l2
    z2 = z * z * l2
    k = math.copysign(1.0, rr) * rr * rr * x2 if rr != 0 else np.zeros_like(x2)
    d_mid = (np.sqrt(np.maximum(x2 * a2 * il2, 0)) + y * rr) * il2 - r1
    d_b = np.sqrt(x2 + z2) * il2 - r2
    d_a = np.sqrt(x2 + y2) * il2 - r1
    out = np.where(np.sign(y) * a2 * y2 < k, d_a, d_mid)
    out = np.where(np.sign(z) * a2 * z2 > k, d_b, out)
    return out.astype(np.float32)


def _smin(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


@dataclass
class Scene:
    prims: list
    smooth: dict                      # group -> blend radius
    light: tuple = (-0.55, 0.75, 0.55)
    rim: tuple = (0.85, 0.25, -0.35)
    ground_y: float = -1.12
    pitch: float = 9.0                # camera looks down (degrees)
    centre: tuple = (0.22, 0.10)
    span: float = 2.95                # world units across the shorter side
    backdrop: tuple = ("#d6efe9", "#5fb3ad")
    shadow_tint: str = "#4a6f8a"
    action_line: list = field(default_factory=list)   # world 3D points
    details: dict = field(default_factory=dict)

    def groups(self) -> list[str]:
        out: list[str] = []
        for p in self.prims:
            if p.group not in out:
                out.append(p.group)
        return out

    def bounds(self) -> list[tuple[np.ndarray, float]]:
        """Bounding sphere per group (centre, radius); conservative."""
        key = tuple((p.name, p.c, p.r, p.a, p.b, p.r1, p.r2) for p in self.prims)
        if getattr(self, "_bkey", None) == key:
            return self._bounds
        out = []
        for g in self.groups():
            parts = []
            for p in self.prims:
                if p.group != g:
                    continue
                if p.kind == "ell":
                    parts.append((np.asarray(p.c, np.float32), float(max(p.r))))
                else:
                    parts.append((np.asarray(p.a, np.float32), float(p.r1)))
                    parts.append((np.asarray(p.b, np.float32), float(p.r2)))
            c = np.mean([q[0] for q in parts], 0)
            rad = max(float(np.linalg.norm(q[0] - c)) + q[1] for q in parts) + self.smooth.get(g, 0.0) + 1e-3
            out.append((c.astype(np.float32), rad))
        self._bkey, self._bounds = key, out
        return out

    def eval(self, P: np.ndarray, exact: bool = False) -> tuple[np.ndarray, np.ndarray]:
        """Scene distance and group index for points P (N,3).

        Groups are skipped where their bounding sphere is still far away;
        the sphere distance is then a safe lower bound for marching."""
        best = np.full(len(P), np.inf, np.float32)
        gid = np.full(len(P), -1, np.int16)
        for gi, (g, (bc, br)) in enumerate(zip(self.groups(), self.bounds())):
            db = (np.linalg.norm(P - bc, axis=-1) - br).astype(np.float32)
            near = np.arange(len(P)) if exact else np.nonzero(db < 0.08)[0]
            d = db.copy()
            if len(near):
                k = self.smooth.get(g, 0.0)
                Pn = P[near]
                dn = None
                for p in self.prims:
                    if p.group != g:
                        continue
                    dp = p.sdf(Pn)
                    dn = dp if dn is None else _smin(dn, dp, k)
                d[near] = dn
            closer = d < best
            best = np.where(closer, d, best)
            gid[closer] = gi
        return best, gid

    def dist(self, P: np.ndarray, exact: bool = False) -> np.ndarray:
        return self.eval(P, exact)[0]


# --------------------------------------------------------------------------
# The original demo character: a baby dragon, sitting and looking up
# --------------------------------------------------------------------------
@dataclass
class Pose:
    breath: float = 0.0        # -1..1, squash and stretch of the torso
    head_tilt: float = 10.0    # degrees, positive = toward the viewer's right
    head_lift: float = 0.0     # -1..1 nod
    tail_phase: float = 0.0    # radians, overlapping action along the tail
    tail_amp: float = 0.10
    blink: float = 0.0         # 0 open .. 1 closed
    gaze: tuple = (0.22, 0.60, 1.0)
    expression: str = "joy"    # joy | wonder | grumpy
    wing_flap: float = 0.0


PALETTE = {
    "body": "#f07a3c", "belly": "#ffd9a0", "snout": "#f8a06a", "horn": "#fff1d6",
    "wing": "#d9543a", "eye": "#fbfbf7", "iris": "#2f9a5a", "claw": "#fff3de",
    "spot": "#c9552a", "mouth": "#6e1f2a", "tongue": "#ff7f8e", "blush": "#ff6f7a",
}


def _tail_curve(pose: Pose, n: int = 15) -> list[np.ndarray]:
    """Tail spine: a sweeping S that continues the action line, with an
    overlapping-action wave travelling from the root to the tip."""
    pts = []
    for i in range(n):
        s = i / (n - 1)
        x = 0.30 + 1.05 * s - 0.30 * s ** 4
        y = -0.98 - 0.08 * math.sin(math.pi * s) + 0.62 * s ** 2.6
        z = -0.30 + 0.30 * s
        wave = pose.tail_amp * s * s * math.sin(pose.tail_phase - 2.4 * s)
        pts.append(np.array([x + wave * 0.4, y + wave, z], np.float32))
    return pts


def baby_dragon(pose: Pose | None = None, palette: dict | None = None) -> Scene:
    pose = pose or Pose()
    C = dict(PALETTE, **(palette or {}))
    sq = 1.0 + 0.045 * pose.breath           # stretch (volume kept: x,z shrink)
    sx = 1.0 / math.sqrt(sq)
    prims: list[Prim] = []
    add = prims.append

    # --- torso (pear on the action line) ---------------------------------
    add(Prim("chest", "ell", "body", C["body"], c=(-0.04, -0.30 * sq, 0.0), r=(0.48 * sx, 0.56 * sq, 0.44 * sx), rot=(0, 0, 9)))
    add(Prim("hips", "ell", "body", C["body"], c=(0.02, -0.72, -0.02), r=(0.62 * sx, 0.42, 0.55 * sx)))
    add(Prim("belly", "ell", "body", C["belly"], c=(-0.04, -0.52 * sq, 0.22), r=(0.35 * sx, 0.48 * sq, 0.33), rot=(0, 0, 8)))
    # tail as a chain of round cones (same group so it grows out of the hips)
    tail = _tail_curve(pose)
    for i in range(len(tail) - 1):
        r1 = 0.19 * (1 - i / len(tail)) ** 1.2 + 0.03
        r2 = 0.19 * (1 - (i + 1) / len(tail)) ** 1.2 + 0.03
        add(Prim(f"tail{i}", "cone", "body", C["body"], a=tuple(tail[i]), b=tuple(tail[i + 1]), r1=r1, r2=r2))
    tip = tail[-1]
    tdir = _norm(tail[-1] - tail[-2])
    add(Prim("tailtip", "ell", "tip", C["wing"], c=tuple(tip + tdir * 0.10), r=(0.15, 0.09, 0.04),
             rot=(0, 0, math.degrees(math.atan2(tdir[1], tdir[0])))))

    # --- head ------------------------------------------------------------
    hx, hy, hz = 0.10, 0.58 + 0.03 * pose.breath, 0.08
    tilt = pose.head_tilt
    Rh = _rot(-8 - 10 * pose.head_lift, 0, -tilt)

    def H(v):  # head-local -> world
        return tuple((Rh @ np.asarray(v, np.float32)) + np.array([hx, hy, hz], np.float32))

    add(Prim("skull", "ell", "head", C["body"], c=H((0, 0.08, 0)), r=(0.68, 0.58, 0.56), rot=(-8, 0, -tilt)))
    add(Prim("cheekL", "ell", "head", C["body"], c=H((-0.34, -0.16, 0.14)), r=(0.32, 0.27, 0.30)))
    add(Prim("cheekR", "ell", "head", C["body"], c=H((0.34, -0.16, 0.14)), r=(0.32, 0.27, 0.30)))
    add(Prim("snout", "ell", "head", C["snout"], c=H((0.02, -0.24, 0.40)), r=(0.31, 0.20, 0.22), rot=(-8, 0, -tilt)))
    # horns and crest (gloss)
    for side in (-1, 1):
        add(Prim(f"horn{side}", "cone", "horns", C["horn"], material="gloss",
                 a=H((0.34 * side, 0.46, -0.05)), b=H((0.58 * side, 0.86, -0.18)), r1=0.11, r2=0.035))
        add(Prim(f"ear{side}", "ell", "head", C["wing"], c=H((0.66 * side, 0.16, -0.10)), r=(0.17, 0.08, 0.05),
                 rot=(0, 0, -tilt + 28 * side)))
    for i, (x, y) in enumerate(((-0.10, 0.62), (0.05, 0.66), (0.20, 0.62))):
        add(Prim(f"crest{i}", "cone", "crest", C["wing"], a=H((x, y - 0.06, 0.02)), b=H((x * 1.1, y + 0.10, -0.02)), r1=0.06, r2=0.02))
    # eyes: big glossy spheres, slightly apart (appeal)
    blink_ry = max(0.012, 0.245 * (1.0 - pose.blink))
    for side in (-1, 1):
        ex = 0.27 * side
        add(Prim(f"eye{side}", "ell", f"eye{side}", C["eye"], material="eye", c=H((ex, 0.10, 0.38)),
                 r=(0.205, blink_ry, 0.16), rot=(-8, 0, -tilt + 6 * side), gaze=pose.gaze))

    # --- arms (overlap the belly: separate group = overlap line) -----------
    for side in (-1, 1):
        sh = np.array([0.40 * side, -0.20, 0.10], np.float32)
        el = np.array([0.34 * side, -0.52, 0.38], np.float32)
        hd = np.array([0.12 * side, -0.56, 0.52], np.float32)
        add(Prim(f"upper{side}", "cone", f"arm{side}", C["body"], a=tuple(sh), b=tuple(el), r1=0.13, r2=0.10))
        add(Prim(f"fore{side}", "cone", f"arm{side}", C["body"], a=tuple(el), b=tuple(hd), r1=0.10, r2=0.09))
        add(Prim(f"hand{side}", "ell", f"arm{side}", C["body"], c=tuple(hd + np.array([0, 0.01, 0.03], np.float32)), r=(0.11, 0.10, 0.10)))
    # --- legs: thighs, feet, toes ------------------------------------------
    for side in (-1, 1):
        add(Prim(f"thigh{side}", "ell", f"leg{side}", C["body"], c=(0.36 * side, -0.82, 0.24), r=(0.26, 0.24, 0.32), rot=(-12, 16 * side, 0)))
        add(Prim(f"foot{side}", "ell", f"leg{side}", C["snout"], c=(0.44 * side, -1.02, 0.50), r=(0.19, 0.11, 0.24), rot=(0, 10 * side, 0)))
        for t, dx in enumerate((-0.09, 0.0, 0.09)):
            add(Prim(f"toe{side}{t}", "ell", f"toes{side}", C["claw"], material="gloss",
                     c=(0.44 * side + dx, -1.04, 0.73), r=(0.045, 0.04, 0.05)))
    # --- wings behind the shoulders --------------------------------------
    flap = 18 * pose.wing_flap
    for side in (-1, 1):
        wc = np.array([0.52 * side, 0.20, -0.38], np.float32)
        wr = (0.28, 0.15, 0.04)
        wrot = (0, -20 * side, (55 + flap) * side)
        add(Prim(f"wing{side}", "ell", f"wing{side}", C["wing"], c=tuple(wc), r=wr, rot=wrot))
        tip = wc + _rot(*wrot) @ np.array([0.27 * side, 0, 0], np.float32)
        add(Prim(f"wingbone{side}", "cone", f"wing{side}", C["wing"], a=(0.30 * side, -0.02, -0.30),
                 b=tuple(tip), r1=0.05, r2=0.03))

    action = [np.array(v, np.float32) for v in ((1.05, -0.20, 0.0), (0.55, -1.02, 0.0), (0.02, -0.80, 0.0),
                                                 (-0.10, -0.15, 0.0), (0.06, 0.55, 0.0), (0.38 + 0.006 * tilt, 1.20, 0.0))]
    smooth = {"body": 0.10, "head": 0.08, "horns": 0.02, "crest": 0.03, "tip": 0.0}
    for side in (-1, 1):
        smooth[f"arm{side}"] = 0.05
        smooth[f"leg{side}"] = 0.06
        smooth[f"wing{side}"] = 0.03
        smooth[f"toes{side}"] = 0.0
        smooth[f"eye{side}"] = 0.0
    return Scene(prims=prims, smooth=smooth, action_line=action,
                 details={"head": (hx, hy, hz), "head_rot": Rh, "pose": pose, "palette": C})


# --------------------------------------------------------------------------
# Camera and ray marching
# --------------------------------------------------------------------------
class Camera:
    def __init__(self, scene: Scene, width: int, height: int):
        self.w, self.h = width, height
        self.S = min(width, height) / scene.span
        self.cx, self.cy = scene.centre
        p = math.radians(-scene.pitch)
        self.R = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]], np.float32)
        self.dir = self.R @ np.array([0, 0, -1], np.float32)
        self.z0 = 4.0

    def rays(self) -> tuple[np.ndarray, np.ndarray]:
        u, v = np.meshgrid(np.arange(self.w, dtype=np.float32) + 0.5, np.arange(self.h, dtype=np.float32) + 0.5)
        x = (u - self.w / 2) / self.S + self.cx
        y = (self.h / 2 - v) / self.S + self.cy
        oc = np.stack([x, y, np.full_like(x, self.z0)], -1).reshape(-1, 3)
        return oc @ self.R.T, self.dir

    def project(self, P: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """World points -> pixel xy and ray depth t."""
        P = np.atleast_2d(np.asarray(P, np.float32))
        pc = P @ self.R            # inverse rotation (R orthonormal)
        u = (pc[:, 0] - self.cx) * self.S + self.w / 2
        v = self.h / 2 - (pc[:, 1] - self.cy) * self.S
        return np.stack([u, v], -1), self.z0 - pc[:, 2]


def _march(scene: Scene, O: np.ndarray, D: np.ndarray, eps: float, tmax: float = 9.0, steps: int = 110):
    n = len(O)
    t = np.zeros(n, np.float32)
    hit = np.zeros(n, bool)
    active = np.arange(n)
    for _ in range(steps):
        if len(active) == 0:
            break
        P = O[active] + D * t[active, None]
        d = scene.dist(P)
        t[active] += d * 0.92
        h = d < eps
        hit[active[h]] = True
        active = active[~(h | (t[active] > tmax))]
    return t, hit


def _normals(scene: Scene, P: np.ndarray, e: float) -> np.ndarray:
    ex = np.array([e, 0, 0], np.float32)
    ey = np.array([0, e, 0], np.float32)
    ez = np.array([0, 0, e], np.float32)
    f = lambda Q: scene.dist(Q, exact=True)
    n = np.stack([f(P + ex) - f(P - ex), f(P + ey) - f(P - ey), f(P + ez) - f(P - ez)], -1)
    return _norm(n)


def _soft_shadow(scene: Scene, P: np.ndarray, L: np.ndarray, k: float = 9.0, steps: int = 28) -> np.ndarray:
    res = np.ones(len(P), np.float32)
    t = np.full(len(P), 0.03, np.float32)
    for _ in range(steps):
        h = scene.dist(P + L * t[:, None], exact=True)
        res = np.minimum(res, np.clip(k * h / t, 0, 1))
        t += np.clip(h, 0.02, 0.25)
    return _smoothstep(0.0, 1.0, res)


def _ambient_occlusion(scene: Scene, P: np.ndarray, N: np.ndarray) -> np.ndarray:
    occ = np.zeros(len(P), np.float32)
    w = 1.0
    for i in range(1, 6):
        h = 0.035 * i
        occ += (h - scene.dist(P + N * h, exact=True)) * w
        w *= 0.6
    return np.clip(1.0 - 3.2 * occ, 0.0, 1.0)


# --------------------------------------------------------------------------
# Materials ("paint the sphere")
# --------------------------------------------------------------------------
def _material_colours(scene: Scene, P: np.ndarray, gid: np.ndarray) -> tuple[np.ndarray, np.ndarray, list]:
    """Blend prim colours inside each smooth group, so the belly melts into
    the chest like a soft-brush gradient while separate groups stay crisp."""
    groups = scene.groups()
    col = np.zeros((len(P), 3), np.float32)
    mat = np.zeros(len(P), np.int8)    # 0 skin, 1 eye, 2 gloss
    eye_prim: list = [None] * len(P)
    for gi, g in enumerate(groups):
        sel = np.nonzero(gid == gi)[0]
        if len(sel) == 0:
            continue
        members = [p for p in scene.prims if p.group == g]
        D = np.stack([p.sdf(P[sel]) for p in members], -1)
        W = np.exp(-(D - D.min(-1, keepdims=True)) / 0.025)
        W /= W.sum(-1, keepdims=True)
        C = np.stack([_hex(p.color) for p in members])
        col[sel] = W @ C
        kinds = {"skin": 0, "eye": 1, "gloss": 2, "dark": 0}
        mat[sel] = kinds[members[0].material]
        if members[0].material == "eye":
            for i in sel:
                eye_prim[i] = members[0]
    return col, mat, eye_prim


def _shift(c: np.ndarray, mul: Sequence[float], add: Sequence[float] = (0, 0, 0)) -> np.ndarray:
    return np.clip(c * np.asarray(mul, np.float32) + np.asarray(add, np.float32), 0, 1)


def _saturate(c: np.ndarray, amount: float) -> np.ndarray:
    g = c.mean(-1, keepdims=True)
    return np.clip(g + (c - g) * amount, 0, 1)


def _eye_albedo(prim: Prim, P: np.ndarray, iris_col: np.ndarray) -> np.ndarray:
    R = _rot(*prim.rot)
    q = (P - np.asarray(prim.c, np.float32)) @ R
    n = _norm(q / np.asarray(prim.r, np.float32) ** 2)
    g = _norm(np.asarray(prim.gaze, np.float32) @ R)
    a = np.clip(n @ g, -1, 1)
    ang = np.arccos(a)
    iris_r, pupil_r = 0.74, 0.40
    out = np.tile(_hex("#fbfbf7"), (len(P), 1))
    # sclera darkens toward the top (lid shadow)
    out *= (1.0 - 0.22 * np.clip(n[:, 1], 0, 1))[:, None]
    t = np.clip(ang / iris_r, 0, 1)[:, None]
    lower = np.clip(-n[:, 1:2] * 1.5 + 0.4, 0, 1)        # light pools in the lower iris
    iris = iris_col * (0.55 + 0.45 * t) + lower * 0.30 * (_saturate(iris_col, 1.4) + 0.25)
    rim = _smoothstep(0.80, 1.0, t[:, 0])[:, None]
    iris = iris * (1 - 0.55 * rim)
    out = np.where((ang < iris_r)[:, None], np.clip(iris, 0, 1), out)
    out = np.where((ang < pupil_r)[:, None], _hex("#14110f"), out)
    return out.astype(np.float32)


def _shade(scene: Scene, P, N, V, albedo, mat, ao, shadow):
    L = _norm(np.asarray(scene.light, np.float32))
    ndl = N @ L
    lit = _smoothstep(-0.18, 0.50, ndl) * (0.25 + 0.75 * shadow)
    shadow_col = _saturate(_shift(albedo, (0.42, 0.30, 0.52), (0.03, 0.0, 0.09)), 1.10)
    light_col = _saturate(_shift(albedo, (1.05, 1.02, 0.96), (0.05, 0.035, 0.0)), 0.80)
    col = shadow_col + (light_col - shadow_col) * lit[:, None]
    # warm subsurface band at the terminator (skin only)
    band = np.exp(-((ndl - 0.08) / 0.16) ** 2) * (mat == 0)
    col += band[:, None] * np.array([0.12, 0.02, -0.02], np.float32) * shadow[:, None]
    # bounce light from the ground into the underside of each sphere
    bounce = np.clip(-N[:, 1], 0, 1) ** 1.5 * (1 - lit) * 0.30
    col += bounce[:, None] * (_hex(scene.backdrop[1]) * 0.6 + albedo * 0.4) * 0.6
    # cool rim light from behind on the right
    rimd = _norm(np.asarray(scene.rim, np.float32))
    fres = (1 - np.clip(N @ V, 0, 1)) ** 3
    rim = fres * np.clip(N @ rimd + 0.35, 0, 1) * 0.55
    col += rim[:, None] * np.array([0.55, 0.85, 0.95], np.float32)
    # ambient occlusion, tinted (contacts go cool and saturated, not grey)
    occ = (1 - ao)[:, None]
    col = col * (1 - 0.70 * occ) + occ * 0.08 * _hex(scene.shadow_tint)
    # highlight: soft on skin, sharp on eyes and horns
    Hh = _norm(L + V)
    nh = np.clip(N @ Hh, 0, 1)
    spec = np.where(mat == 0, 0.10 * nh ** 18, np.where(mat == 1, 0.85 * nh ** 140, 0.55 * nh ** 60)) * shadow
    col += spec[:, None]
    return np.clip(col, 0, 1)


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
@dataclass
class Layers:
    width: int
    height: int
    mask: np.ndarray        # bool (h,w)
    depth: np.ndarray       # float (h,w), inf in background
    group: np.ndarray       # int (h,w), -1 background
    flat: np.ndarray        # float (h,w,3) albedo
    lit: np.ndarray         # float (h,w) light amount (for ink weight)
    paint: np.ndarray       # float (h,w,3) shaded colour
    backdrop: np.ndarray    # float (h,w,3) background incl. cast shadow
    camera: Camera
    scene: Scene


def _backdrop(scene: Scene, cam: Camera, O: np.ndarray, D: np.ndarray, hit: np.ndarray) -> np.ndarray:
    w, h = cam.w, cam.h
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.47, h * 0.36
    r = np.hypot((xx - cx) / w, (yy - cy) / h) / 0.75
    c0, c1 = _hex(scene.backdrop[0]), _hex(scene.backdrop[1])
    bg = c0 + (c1 - c0) * _smoothstep(0.0, 1.0, r)[..., None]
    # ground plane: soft cast shadow + contact occlusion traced from the SDF.
    # Traced on a coarse grid (it is blurred anyway), then upsampled.
    q = 4
    gw, gh = max(8, w // q), max(8, h // q)
    sub = Camera(scene, gw, gh)
    sub.S = cam.S * gw / w
    Og, Dg = sub.rays()
    flat = np.ones(gw * gh, np.float32)
    if Dg[1] < 0:
        tg = (scene.ground_y - Og[:, 1]) / Dg[1]
        G = Og + Dg * tg[:, None]
        bc = np.mean([b[0] for b in scene.bounds()], 0)
        rho = np.linalg.norm((G - bc)[:, [0, 2]], axis=-1)
        near = np.nonzero(rho < 2.6)[0]
        if len(near):
            Gp = G[near]
            L = _norm(np.asarray(scene.light, np.float32))
            sh = _soft_shadow(scene, Gp + np.array([0, 0.01, 0], np.float32), L, k=5.0, steps=26)
            occ = np.clip(scene.dist(Gp, exact=True) / 0.35, 0, 1) ** 0.6
            val = np.minimum(0.45 + 0.55 * sh, 0.35 + 0.65 * occ)
            fade = _smoothstep(2.6, 1.4, rho[near])
            flat[near] = 1 - (1 - val) * fade
    flat_img = Image.fromarray((flat.reshape(gh, gw) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    flat = np.asarray(flat_img.filter(ImageFilter.GaussianBlur(max(1, w / 300))), np.float32) / 255
    # the character itself hides the ground behind it
    flat = np.where(hit.reshape(h, w), 1.0, flat)
    tint = _hex(scene.shadow_tint)
    bg = bg * flat[..., None] + tint * (1 - flat[..., None]) * 0.35
    # paper grain (very light) so flat areas don't look digital
    rng = np.random.default_rng(7)
    grain = rng.normal(0, 0.012, (h, w, 1)).astype(np.float32)
    return np.clip(bg + grain, 0, 1)


def render_layers(scene: Scene, width: int = 900, height: int = 1100) -> Layers:
    if not (64 <= width <= 2400 and 64 <= height <= 2400):
        raise ValueError("canvas must be 64..2400 px per side")
    cam = Camera(scene, width, height)
    O, D = cam.rays()
    eps = 0.45 / cam.S
    t, hit = _march(scene, O, D, eps)
    n = width * height
    depth = np.full(n, np.inf, np.float32)
    group = np.full(n, -1, np.int16)
    flat = np.zeros((n, 3), np.float32)
    paint = np.zeros((n, 3), np.float32)
    litmap = np.ones(n, np.float32)
    idx = np.nonzero(hit)[0]
    if len(idx):
        P = O[idx] + D * t[idx, None]
        _, gid = scene.eval(P, exact=True)
        N = _normals(scene, P, 0.6 / cam.S)
        V = -D.astype(np.float32)
        alb, mat, eye_prim = _material_colours(scene, P, gid)
        iris = _hex(scene.details.get("palette", PALETTE)["iris"])
        for prim in {id(p): p for p in eye_prim if p is not None}.values():
            sel = np.array([i for i, p in enumerate(eye_prim) if p is prim])
            alb[sel] = _eye_albedo(prim, P[sel], iris)
        L = _norm(np.asarray(scene.light, np.float32))
        sh = _soft_shadow(scene, P + N * (2.5 / cam.S), L)
        ao = _ambient_occlusion(scene, P, N)
        col = _shade(scene, P, N, V, alb, mat, ao, sh)
        depth[idx] = t[idx]
        group[idx] = gid
        flat[idx] = alb
        paint[idx] = col
        litmap[idx] = _smoothstep(-0.18, 0.5, N @ L) * (0.35 + 0.65 * sh)
    back = _backdrop(scene, cam, O, D, hit)
    sh2 = (height, width)
    return Layers(width, height, hit.reshape(sh2), depth.reshape(sh2), group.reshape(sh2),
                  flat.reshape(height, width, 3), litmap.reshape(sh2), paint.reshape(height, width, 3), back, cam, scene)


# --------------------------------------------------------------------------
# Ink (variable weight, coloured lines)
# --------------------------------------------------------------------------
def ink_layer(L: Layers, *, base: float | None = None, coloured: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Return (alpha, colour) for the line art. Lines sit on silhouettes,
    on overlaps between separate volumes and on depth jumps; the weight
    grows on the silhouette and on the shadow side (MT-08)."""
    from scipy.ndimage import distance_transform_edt
    h, w = L.mask.shape
    base = base if base is not None else max(1.5, min(w, h) / 300.0)
    G, T = L.group, L.depth
    edge = np.zeros((h, w), bool)
    sil = np.zeros((h, w), bool)
    jump = 6.0 / L.camera.S
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        G2 = np.roll(np.roll(G, dy, 0), dx, 1)
        T2 = np.roll(np.roll(T, dy, 0), dx, 1)
        front = L.mask & (T <= T2 + 1e-6)
        diff = (G != G2) | (np.abs(np.where(np.isfinite(T2), T2, 1e9) - T) > jump)
        e = front & diff
        edge |= e
        sil |= front & (G2 < 0)
    # line width at each edge pixel
    width = base * (0.85 + 0.75 * sil) * (0.70 + 0.95 * (1 - L.lit))
    groups = L.scene.groups()
    for gi, g in enumerate(groups):
        if not g.startswith("eye"):
            continue
        prim = next(p for p in L.scene.prims if p.group == g)
        c_xy, _ = L.camera.project(np.asarray(prim.c, np.float32)[None])
        yy = np.arange(h, dtype=np.float32)[:, None]
        upper = (G == gi) & (yy < c_xy[0, 1] - 0.15 * prim.r[1] * L.camera.S)
        width = np.where(upper, width * 2.6, width)
    dist, (iy, ix) = distance_transform_edt(~edge, return_indices=True)
    wmap = width[iy, ix]
    alpha = np.clip(wmap * 0.5 + 0.5 - dist, 0, 1) * (edge[iy, ix])
    if coloured:
        src = L.flat[iy, ix]
        colour = _saturate(src * np.array([0.28, 0.18, 0.20], np.float32) + np.array([0.05, 0.03, 0.05], np.float32), 1.15)
    else:
        colour = np.broadcast_to(_hex("#1b1716"), (h, w, 3)).copy()
    return alpha.astype(np.float32), colour.astype(np.float32)


# --------------------------------------------------------------------------
# 2D detail strokes drawn with the Living Pen nib
# --------------------------------------------------------------------------
def _pen(canvas: np.ndarray, pts: np.ndarray, width: float, rgb: Sequence[float], *, taper: bool = True, opacity: float = 1.0):
    from .story_painter import apply_mark
    from .strokes import Stroke
    pts = np.asarray(pts, float)
    keep = np.r_[True, np.linalg.norm(np.diff(pts, axis=0), axis=1) > 1e-6]
    pts = pts[keep]
    if len(pts) < 2:
        return
    st = Stroke(pts)
    n = max(2, int(st.length / max(0.6, width * 0.25)) + 1)
    xy, tan, _, _, _ = st.at_distance(np.linspace(0, st.length, n))
    s = np.linspace(0, 1, n)
    prof = np.sin(np.pi * np.clip(s, 0, 1)) ** 0.55 if taper else np.ones(n)
    h, w = canvas.shape[:2]
    col = [float(np.clip(c, 0, 255)) for c in rgb]
    for (x, y), (tx, ty), p in zip(xy, tan, prof):
        if 0 <= x < w and 0 <= y < h:
            r = max(0.5, min(32.0, width * 0.5 * (0.25 + 0.75 * p)))
            apply_mark(canvas, (float(x), float(y), float(tx) * r * 0.4, float(ty) * r * 0.4, r, float(opacity), *col))


def _surface_points(prim: Prim, uv: np.ndarray) -> np.ndarray:
    """Points on an ellipsoid surface from (azimuth, elevation) radians."""
    az, el = uv[:, 0], uv[:, 1]
    d = np.stack([np.cos(el) * np.sin(az), np.sin(el), np.cos(el) * np.cos(az)], -1).astype(np.float32)
    R = _rot(*prim.rot)
    return (d * np.asarray(prim.r, np.float32)) @ R.T + np.asarray(prim.c, np.float32)


def _visible(L: Layers, P: np.ndarray, tol: float = 0.06) -> tuple[np.ndarray, np.ndarray]:
    xy, t = L.camera.project(P)
    xi = np.clip(np.rint(xy[:, 0]).astype(int), 0, L.width - 1)
    yi = np.clip(np.rint(xy[:, 1]).astype(int), 0, L.height - 1)
    vis = np.abs(L.depth[yi, xi] - t) < tol
    return xy, vis


def _prim(scene: Scene, name: str) -> Prim:
    for p in scene.prims:
        if p.name == name:
            return p
    raise KeyError(name)


def _soft_dab(canvas: np.ndarray, centre, radii, rgb, strength: float, mask: np.ndarray | None = None, angle: float = 0.0):
    h, w = canvas.shape[:2]
    cx, cy = centre
    rx, ry = radii
    x0, x1 = int(max(0, cx - rx * 2)), int(min(w, cx + rx * 2 + 1))
    y0, y1 = int(max(0, cy - ry * 2)), int(min(h, cy + ry * 2 + 1))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    ca, sa = math.cos(angle), math.sin(angle)
    u = ((xx - cx) * ca + (yy - cy) * sa) / rx
    v = (-(xx - cx) * sa + (yy - cy) * ca) / ry
    a = np.exp(-(u * u + v * v) * 1.6) * strength
    if mask is not None:
        a *= mask[y0:y1, x0:x1]
    dst = canvas[y0:y1, x0:x1]
    dst += (np.asarray(rgb, np.float32) - dst) * a[..., None]


def details(L: Layers, canvas: np.ndarray, *, with_colour: bool = True) -> None:
    """Hard-brush details on top of the soft paint (MT-07): catchlights,
    brows, mouth, nostrils, blush, belly plates and spots."""
    sc = L.scene
    C = sc.details["palette"]
    pose: Pose = sc.details["pose"]
    px = L.camera.S / 330.0                       # stroke scale
    ink = np.array([60, 22, 18], np.float32) if with_colour else np.array([27, 23, 22], np.float32)
    body_mask = np.isin(L.group, [i for i, g in enumerate(sc.groups()) if g in ("body", "head")]).astype(np.float32)

    # spots on skin (darker tone, soft edge) – only where visible
    if with_colour:
        rng = np.random.default_rng(11)
        for name, n in (("skull", 7), ("hips", 6), ("chest", 4)):
            pr = _prim(sc, name)
            uv = np.stack([rng.uniform(-2.2, 2.2, n), rng.uniform(-0.2, 1.1 if name == "skull" else 0.6, n)], -1)
            P = _surface_points(pr, uv)
            xy, vis = _visible(L, P)
            for (x, y), v in zip(xy, vis):
                if v:
                    _soft_dab(canvas, (x, y), (8 * px * rng.uniform(0.7, 1.3), 6 * px), _hex(C["spot"]) * 255, 0.55, body_mask)
    # belly plates: arcs following the belly volume
    belly = _prim(sc, "belly")
    for el in np.linspace(-0.55, 0.45, 5):
        uv = np.stack([np.linspace(-0.75, 0.75, 24), np.full(24, el)], -1)
        P = _surface_points(belly, uv)
        xy, vis = _visible(L, P, tol=0.05)
        if vis.sum() > 6:
            seg = xy[vis]
            _pen(canvas, seg, 3.0 * px, (_hex(C["belly"]) * np.array([0.80, 0.58, 0.42]) * 255) if with_colour else ink, opacity=0.9)
    # cheek blush
    if with_colour:
        for side in (-1, 1):
            pr = _prim(sc, "cheekL" if side < 0 else "cheekR")
            P = _surface_points(pr, np.array([[0.55 * side, 0.05]], np.float32))
            xy, vis = _visible(L, P, tol=0.12)
            if vis[0]:
                _soft_dab(canvas, xy[0], (26 * px, 15 * px), _hex(C["blush"]) * 255, 0.42, body_mask)
    # eyes: catchlights (two, from the key light side) and a lash line
    for side in (-1, 1):
        eye = _prim(sc, f"eye{side}")
        if pose.blink > 0.75:
            uv = np.stack([np.linspace(-1.1, 1.1, 20), np.full(20, -0.05)], -1)
            xy, _ = L.camera.project(_surface_points(eye, uv))
            _pen(canvas, xy, 5.5 * px, ink)
            continue
        top = np.stack([np.linspace(-1.45, 1.45, 28), 0.55 + 0.25 * np.cos(np.linspace(-1.45, 1.45, 28))], -1)
        xy, _ = L.camera.project(_surface_points(eye, top))
        _pen(canvas, xy, 7.0 * px, ink)
        if not with_colour:
            # line stage: iris ring and filled pupil on the eye surface
            Re = _rot(*eye.rot)
            g_loc = _norm(np.asarray(eye.gaze, np.float32) @ Re)
            u = _norm(np.cross(g_loc, np.array([0, 1, 0], np.float32)))
            v = np.cross(u, g_loc)
            for ang_r, wdt in ((0.74, 3.0), (0.40, 0.0)):
                th = np.linspace(0, 2 * np.pi, 40)
                d = (np.cos(ang_r) * g_loc[None] + np.sin(ang_r) * (np.cos(th)[:, None] * u + np.sin(th)[:, None] * v))
                q = d / np.linalg.norm(d / np.asarray(eye.r, np.float32), axis=1, keepdims=True)
                xy, _ = L.camera.project(q @ Re.T + np.asarray(eye.c, np.float32))
                if wdt:
                    _pen(canvas, xy, wdt * px, ink, taper=False)
                else:
                    ss = 3
                    hh, ww = canvas.shape[:2]
                    im = Image.new("L", (ww * ss, hh * ss), 0)
                    ImageDraw.Draw(im).polygon([tuple(t * ss) for t in xy], fill=255)
                    mk = np.asarray(im.resize((ww, hh), Image.LANCZOS), np.float32)[..., None] / 255
                    canvas += (ink - canvas) * mk
        c_xy, _ = L.camera.project(np.asarray(eye.c, np.float32)[None])
        R = eye.r[0] * L.camera.S
        g = np.asarray(eye.gaze, np.float32)
        for k, (ox, oy, rr) in enumerate(((-0.26, -0.30, 0.27), (0.26, 0.22, 0.11))):
            cx = c_xy[0, 0] + (ox + g[0] * 0.25) * R
            cy = c_xy[0, 1] + (oy - g[1] * 0.25) * R
            _soft_dab(canvas, (cx, cy), (rr * R, rr * R * 0.85), (255, 255, 252), 1.0)
            _soft_dab(canvas, (cx, cy), (rr * R * 0.55, rr * R * 0.5), (255, 255, 255), 1.0)
    # brows: pushed by the expression (MT-04)
    skull = _prim(sc, "skull")
    lift = {"joy": 0.10, "wonder": 0.18, "grumpy": -0.12}.get(pose.expression, 0.0)
    slant = {"joy": 0.12, "wonder": 0.25, "grumpy": -0.55}.get(pose.expression, 0.0)
    for side in (-1, 1):
        eye = _prim(sc, f"eye{side}")
        e_xy, _ = L.camera.project(np.asarray(eye.c, np.float32)[None])
        R = eye.r[0] * L.camera.S
        k = np.linspace(-1, 1, 14)
        bx = e_xy[0, 0] + (k * 0.85 + 0.05 * side) * R
        arch = 0.22 * (1 - k * k)
        tilt_in = slant * (k * side) * 0.6       # +slant raises the inner end (worry/joy), - lowers it (grumpy)
        by = e_xy[0, 1] - (1.30 + lift * 2.0) * R - arch * R + tilt_in * R
        _pen(canvas, np.stack([bx, by], -1), 5.2 * px, ink)
    # nostrils
    snout = _prim(sc, "snout")
    for side in (-1, 1):
        P = _surface_points(snout, np.array([[0.28 * side + a, 0.55] for a in np.linspace(-0.07, 0.07, 4) * side], np.float32))
        xy, _ = L.camera.project(P)
        _pen(canvas, xy, 4.2 * px, ink)
    # mouth: open smile with tongue (joy / wonder) or a tight line (grumpy)
    if pose.expression == "grumpy":
        uv = np.stack([np.linspace(-0.65, 0.65, 20), -0.24 - 0.16 * np.linspace(-1, 1, 20) ** 2], -1)
        xy, _ = L.camera.project(_surface_points(snout, uv))
        _pen(canvas, xy, 5.0 * px, ink)
        return
    az = np.linspace(-0.74, 0.74, 30)
    upper = np.stack([az, -0.16 - 0.12 * np.cos(az * 2.1)], -1)
    open_amt = 0.85 if pose.expression == "joy" else 1.05
    lower = np.stack([az[::-1], -0.16 - 0.12 * np.cos(az[::-1] * 2.1) - open_amt * np.clip(np.cos(az[::-1] * 2.1), 0, 1) ** 1.3], -1)
    up_xy, _ = L.camera.project(_surface_points(snout, upper))
    lo_xy, _ = L.camera.project(_surface_points(snout, lower))
    poly = np.vstack([up_xy, lo_xy])
    ss = 3
    h, w = canvas.shape[:2]
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).polygon([tuple(p * ss) for p in poly], fill=255)
    mask = np.asarray(m.resize((w, h), Image.LANCZOS), np.float32) / 255.0
    mouth_rgb = _hex(C["mouth"]) * 255 if with_colour else np.array([70, 64, 62], np.float32)
    canvas += (mouth_rgb - canvas) * mask[..., None]
    if with_colour:
        tongue_c = lo_xy.mean(0) + np.array([0.0, -0.18 * (lo_xy[:, 1].max() - up_xy[:, 1].min())], np.float32)
        _soft_dab(canvas, tongue_c, (0.30 * np.ptp(up_xy[:, 0]), 0.32 * np.ptp(lo_xy[:, 1])), _hex(C["tongue"]) * 255, 0.95, mask)
        # inner mouth shading: darker at the top (the palate) like the book
        top = up_xy[:, 1].min()
        depth_shade = np.clip((np.arange(h, dtype=np.float32)[:, None] - top) / max(1.0, np.ptp(lo_xy[:, 1])), 0, 1)
        canvas *= (1 - mask[..., None] * 0.45 * (1 - depth_shade[..., None]))
        # a row of small teeth hanging from the upper lip
        tooth = Image.new("L", (w * ss, h * ss), 0)
        dt = ImageDraw.Draw(tooth)
        for frac, size in ((0.22, 1.0), (0.36, 0.8), (0.64, 0.8), (0.78, 1.0)):
            fx, fy = up_xy[int(len(up_xy) * frac)]
            s = 8 * px * ss * size
            dt.polygon([(fx * ss - s, fy * ss - 2), (fx * ss + s, fy * ss - 2), (fx * ss, fy * ss + 1.9 * s)], fill=255)
        tm = np.asarray(tooth.resize((w, h), Image.LANCZOS), np.float32) / 255.0 * mask
        canvas += (np.array([255, 250, 238], np.float32) - canvas) * tm[..., None]
    _pen(canvas, up_xy, 6.2 * px, ink)
    _pen(canvas, lo_xy, 4.4 * px, ink)
    # smile corners (the push of the cheeks)
    for end in (up_xy[0], up_xy[-1]):
        d = -1 if end[0] < up_xy[:, 0].mean() else 1
        _pen(canvas, np.array([end + np.array([-5 * d, 6]) * px, end, end + np.array([4 * d, -9]) * px]), 4.0 * px, ink)


# --------------------------------------------------------------------------
# Stages (book steps) and composition
# --------------------------------------------------------------------------
PAPER = np.array([248, 246, 241], np.float32)


def _to_img(a: np.ndarray) -> Image.Image:
    return Image.fromarray(np.rint(np.clip(a, 0, 255)).astype(np.uint8))


def _action_line_xy(L: Layers) -> np.ndarray:
    pts = np.asarray(L.scene.action_line, np.float32)
    xy, _ = L.camera.project(pts)
    from .five_books.core_compat import centripetal_catmull_rom
    return np.asarray(centripetal_catmull_rom([[x, y, 1.0] for x, y in xy], 14))[:, :2]


def _construction(L: Layers, canvas: np.ndarray) -> None:
    rng = np.random.default_rng(3)
    blue = (70, 110, 200)
    px = L.camera.S / 330.0
    for p in L.scene.prims:
        if (p.kind == "ell" and max(p.r) < 0.09) or (p.kind == "cone" and p.r1 < 0.06):
            continue
        if p.kind == "ell":
            M = (_rot(*p.rot) * np.asarray(p.r, np.float32)) @ np.eye(3, dtype=np.float32)
            M = L.camera.R.T @ M
            A = M[:2] @ M[:2].T                               # projected ellipse
            evals, evecs = np.linalg.eigh(A)
            ang = np.linspace(0, 2 * np.pi, 48)
            c_xy, _ = L.camera.project(np.asarray(p.c, np.float32)[None])
            for k in range(2):
                jit = 1 + rng.normal(0, 0.015)
                e = np.stack([np.cos(ang) * math.sqrt(evals[0]) * jit, np.sin(ang) * math.sqrt(evals[1]) * jit], -1) @ evecs.T
                pts = c_xy[0] + e * np.array([1, -1]) * L.camera.S
                _pen(canvas, pts, (2.2 if k else 1.3) * px, blue, taper=False, opacity=0.55 if k else 0.3)
            # a contour across the volume: think 3D (MT-02)
            if max(p.r) > 0.2:
                uv = np.stack([np.linspace(-1.4, 1.4, 20), np.zeros(20)], -1)
                xy, _ = L.camera.project(_surface_points(p, uv))
                _pen(canvas, xy, 1.4 * px, (190, 70, 70), taper=False, opacity=0.45)
        else:
            a_xy, _ = L.camera.project(np.asarray([p.a, p.b], np.float32))
            for (x, y), r in zip(a_xy, (p.r1, p.r2)):
                ang = np.linspace(0, 2 * np.pi, 24)
                pts = np.stack([x + np.cos(ang) * r * L.camera.S, y + np.sin(ang) * r * L.camera.S], -1)
                _pen(canvas, pts, 1.3 * px, blue, taper=False, opacity=0.4)
            _pen(canvas, a_xy, 1.6 * px, blue, opacity=0.5)


def compose(L: Layers, stage: str) -> Image.Image:
    """Render one book step as an RGB image."""
    h, w = L.mask.shape
    px = L.camera.S / 330.0
    m = L.mask[..., None].astype(np.float32)
    if stage == "action":
        c = np.broadcast_to(PAPER, (h, w, 3)).copy()
        c += (np.array([235, 200, 180], np.float32) - c) * m * 0.35
        _pen(c, _action_line_xy(L), 9 * px, (200, 40, 40))
        return _to_img(c)
    if stage == "construction":
        c = np.broadcast_to(PAPER, (h, w, 3)).copy()
        _pen(c, _action_line_xy(L), 6 * px, (210, 60, 60), opacity=0.6)
        _construction(L, c)
        return _to_img(c)
    if stage == "silhouette":
        c = np.broadcast_to(PAPER, (h, w, 3)).copy()
        soft = np.asarray(_to_img(L.mask.astype(np.float32)[..., None].repeat(3, -1) * 255).filter(ImageFilter.GaussianBlur(0.6)), np.float32)[..., :1] / 255
        return _to_img(c * (1 - soft) + np.array([18, 16, 18], np.float32) * soft)
    a, col = ink_layer(L, coloured=stage in ("flat", "final"))
    if stage == "ink":
        c = np.broadcast_to(PAPER, (h, w, 3)).copy()
        details(L, c, with_colour=False)
        c = c * (1 - a[..., None]) + col * 255 * a[..., None]
        return _to_img(c)
    if stage == "flat":
        c = np.broadcast_to(PAPER, (h, w, 3)).copy()
        c = c * (1 - m) + L.flat * 255 * m
        details(L, c, with_colour=True)
        c = c * (1 - a[..., None]) + col * 255 * a[..., None]
        return _to_img(c)
    if stage == "values":
        g = (L.paint @ np.array([0.30, 0.59, 0.11], np.float32))[..., None].repeat(3, -1)
        b = (L.backdrop @ np.array([0.30, 0.59, 0.11], np.float32))[..., None].repeat(3, -1)
        c = (b * (1 - m) + g * m) * 255
        return _to_img(c)
    if stage == "final":
        c = (L.backdrop * (1 - m) + L.paint * m) * 255
        details(L, c, with_colour=True)
        c = c * (1 - a[..., None]) + col * 255 * a[..., None]
        return _to_img(c)
    raise ValueError(f"unknown stage {stage!r}")


STAGES = ("action", "construction", "silhouette", "ink", "flat", "values", "final")
STAGE_TITLES = {"action": "1. action line", "construction": "2. big shapes", "silhouette": "3. silhouette",
                "ink": "4. ink", "flat": "5. flat colours", "values": "6. values", "final": "7. paint + details"}


def silhouette_report(L: Layers) -> dict[str, Any]:
    """MT-03 check: coverage, separate holes (negative space) and bbox fill."""
    from scipy.ndimage import label
    m = L.mask
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return {"ok": False, "coverage": 0.0}
    box = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    holes, nh = label(~box)
    border = set(np.unique(np.r_[holes[0], holes[-1], holes[:, 0], holes[:, -1]]))
    inner = [i for i in range(1, nh + 1) if i not in border and (holes == i).sum() > 30]
    fill = float(box.mean())
    return {"ok": bool(0.35 < fill < 0.85), "coverage": round(float(m.mean()), 4),
            "bbox_fill": round(fill, 4), "negative_space_holes": len(inner),
            "aspect": round(box.shape[0] / box.shape[1], 3)}


def quality_report(L: Layers, final: Image.Image) -> dict[str, Any]:
    """Measured checks for the painted look (MT-05/08/09), used by the tests."""
    a, _ = ink_layer(L)
    lum = np.asarray(final.convert("L"), np.float32) / 255
    inside = L.mask
    val = lum[inside]
    ink_w = []
    from scipy.ndimage import distance_transform_edt
    core = a > 0.5
    if core.any():
        dt = distance_transform_edt(core)
        ink_w = dt[core]
    return {
        "value_range": round(float(np.percentile(val, 97) - np.percentile(val, 3)), 3),
        "value_steps": int(len(np.unique(np.round(val * 12)))),
        "ink_weight_p10": round(float(np.percentile(ink_w, 10)) * 2, 2) if len(ink_w) else 0.0,
        "ink_weight_p90": round(float(np.percentile(ink_w, 90)) * 2, 2) if len(ink_w) else 0.0,
        "silhouette": silhouette_report(L),
    }


def style_gate(L: Layers, strict: bool = True) -> dict[str, Any]:
    """Measure the finished character on a white page (as in the book's
    finals) against MITCH_REFERENCE_STATS.json; 11 numeric metrics."""
    from .style_match import compare, measure
    ref = json.loads((Path(__file__).with_name("MITCH_REFERENCE_STATS.json")).read_text(encoding="utf-8"))
    white = replace(L.scene, backdrop=("#ffffff", "#ffffff"))
    Lw = render_layers(white, L.width, L.height) if L.scene.backdrop != white.backdrop else L
    img = compose(Lw, "final")
    from .style_match import auto_mask
    return compare(measure(img, auto_mask(img)), ref["stats"], strict=strict)


def process_sheet(L: Layers, stages: Sequence[str] = STAGES, tile: int = 360) -> Image.Image:
    cols = 4 if len(stages) > 4 else len(stages)
    rows = math.ceil(len(stages) / cols)
    lab = 34
    sheet = Image.new("RGB", (cols * tile, rows * (tile + lab)), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    try:
        from PIL import ImageFont
        font = ImageFont.load_default(size=22)
    except TypeError:     # Pillow < 10.1
        from PIL import ImageFont
        font = ImageFont.load_default()
    for i, st in enumerate(stages):
        im = compose(L, st)
        im.thumbnail((tile, tile), Image.LANCZOS)
        x, y = (i % cols) * tile, (i // cols) * (tile + lab)
        sheet.paste(im, (x + (tile - im.width) // 2, y + lab))
        d.text((x + 10, y + 6), STAGE_TITLES.get(st, st), fill=(120, 28, 36), font=font)
    return sheet


# --------------------------------------------------------------------------
# Animation: Disney principles on the same rig
# --------------------------------------------------------------------------
def idle_pose(frame: int, frames: int) -> Pose:
    """Squash/stretch breath, head follow-through (lags the breath),
    overlapping tail wave, a blink with anticipation, slow-in/slow-out."""
    s = frame / frames
    w = 2 * math.pi * s
    breath = math.sin(w)
    blink_t = (s - 0.62) / 0.07
    blink = max(0.0, 1 - abs(blink_t)) if -1 < blink_t < 1 else 0.0
    blink = blink * blink * (3 - 2 * blink)
    return Pose(breath=breath, head_tilt=10 + 4 * math.sin(w - 0.9), head_lift=0.25 * math.sin(w - 0.6),
                tail_phase=2 * w, tail_amp=0.16, blink=blink,
                gaze=(0.22 + 0.15 * math.sin(w), 0.60, 1.0), wing_flap=0.5 + 0.5 * math.sin(2 * w - 0.8))


def _render_frame(job: tuple) -> str:
    f, frames, size, folder = job
    L = render_layers(baby_dragon(idle_pose(f, frames)), *size)
    path = Path(folder) / f"f{f:04d}.png"
    compose(L, "final").save(path)
    return str(path)


def render_animation(out: Path, *, frames: int = 48, fps: int = 24, size: tuple[int, int] = (540, 660),
                     workers: int | None = None) -> dict[str, Any]:
    import os
    import subprocess
    import tempfile
    from concurrent.futures import ProcessPoolExecutor
    if not (8 <= frames <= 480 and 1 <= fps <= 60):
        raise ValueError("frames 8..480, fps 1..60")
    workers = max(1, min(workers or os.cpu_count() or 1, 8))
    with tempfile.TemporaryDirectory() as td:
        jobs = [(f, frames, size, td) for f in range(frames)]
        if workers == 1:
            list(map(_render_frame, jobs))
        else:
            with ProcessPoolExecutor(workers) as ex:
                list(ex.map(_render_frame, jobs))
        cmd = ["ffmpeg", "-v", "error", "-n", "-framerate", str(fps), "-i", str(Path(td) / "f%04d.png"),
               "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
    return {"frames": frames, "fps": fps, "size": list(size)}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _save_png(img: Image.Image, out: Path) -> None:
    if out.suffix.lower() != ".png":
        raise ValueError("PNG output required")
    if out.exists():
        raise FileExistsError(str(out))
    if not out.parent.is_dir():
        raise ValueError("output directory must exist")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    with out.open("xb") as fh:
        fh.write(buf.getvalue())


def register(actions):
    p = actions.add_parser("mitch", help="Painted cartoon character pipeline (action line → paint)")
    p.add_argument("mode", choices=["principles", "still", "stage", "process", "anim"])
    p.add_argument("--stage", choices=STAGES, default="final")
    p.add_argument("--expression", choices=["joy", "wonder", "grumpy"], default="joy")
    p.add_argument("--tilt", type=float, default=10.0)
    p.add_argument("--width", type=int, default=900)
    p.add_argument("--height", type=int, default=1100)
    p.add_argument("--frames", type=int, default=48)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--out", type=Path)
    p.add_argument("--approve-write", action="store_true")

    def handle(a):
        try:
            if a.mode == "principles":
                print(json.dumps({"ok": True, "principles": principles()}, ensure_ascii=False, indent=2))
                return 0
            if a.out is None:
                raise ValueError("--out required")
            if not a.approve_write:
                print(json.dumps({"ok": False, "would_write": str(a.out), "error": "--approve-write required"}))
                return 3
            if a.mode == "anim":
                if a.out.suffix.lower() != ".mp4" or a.out.exists():
                    raise ValueError("new .mp4 output required")
                info = render_animation(a.out, frames=a.frames, fps=a.fps, size=(a.width, a.height))
                print(json.dumps({"ok": True, "output": str(a.out), "sha256": _sha(a.out), **info}))
                return 0
            pose = Pose(expression=a.expression, head_tilt=float(a.tilt))
            L = render_layers(baby_dragon(pose), a.width, a.height)
            if a.mode == "process":
                img = process_sheet(L)
            else:
                img = compose(L, "final" if a.mode == "still" else a.stage)
            _save_png(img, a.out)
            rep = {}
            if a.mode == "still":
                rep = quality_report(L, compose(L, "final"))
                rep["style_match"] = style_gate(L)
            print(json.dumps({"ok": True, "output": str(a.out), "sha256": _sha(a.out),
                              "width": img.width, "height": img.height, "report": rep}))
            return 0
        except (ValueError, OSError, KeyError) as e:
            print(json.dumps({"ok": False, "error": str(e)}))
            return 1

    p.set_defaults(ext_func=handle)
