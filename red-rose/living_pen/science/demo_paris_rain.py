"""Proof scene for the science library: two ink figures walking in night rain on a wet street.

Every moving thing comes from a measured module: legs from gait+ik, braid from a Verlet strand pinned to
the head, scarf from a Verlet cloth pinned to the neck, rain from RainField (terminal speeds, wind lean,
shutter streaks), puddle rings from rain.ripple at real splash points, lamp halos from optics.lamp_glow,
street reflections from optics.wet_street_reflection, hand tremor on every line from randomness.tremor.
This is a technical demonstration, not a finished art piece.

usage: python -m living_pen.science.demo_paris_rain OUT_DIR [--seconds 4] [--fps 24]
"""
from __future__ import annotations
import argparse
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from . import gait, verlet_rope, rain, optics, randomness

W, H = 540, 960
GROUND = int(H * 0.66)
SCALE = 230.0  # px per metre
INK = (24, 20, 30)


def to_px(p, cam_x):
    return (W * 0.5 + (p[0] - cam_x) * SCALE, GROUND - p[1] * SCALE)


def line(draw, pts, cam_x, width, color=INK, seed=0, tremble=True):
    px = np.array([to_px(p, cam_x) for p in pts])
    if tremble and len(px) > 1:
        dense = np.concatenate([np.linspace(px[i], px[i + 1], 6, endpoint=False) for i in range(len(px) - 1)] + [px[-1:]])
        px = randomness.tremor(dense, 0.7, 0.05, seed)
    draw.line([tuple(p) for p in px], fill=color, width=width, joint="curve")


class Figure:
    def __init__(self, x0, height, speed, phase, braid, seed):
        self.w = gait.WalkCycle(height=height, speed=speed, cadence=1.8)
        self.x0, self.phase, self.seed, self.h = x0, phase, seed, height
        s = self.w.seg
        self.head_r = s["head"] * 0.42
        self.braid = verlet_rope.Strand(self.head(0) + [-self.head_r * 0.6, 0], n=10, length=0.42) if braid else None
        neck = self.neck(0)
        self.scarf = verlet_rope.Cloth((neck[0] - 0.02, neck[1]), cols=3, rows=7, spacing=0.035)
        self.scarf_prev = neck.copy()
        if self.braid:
            self.braid.add_collider(self.neck(0) + [0, -0.12], 0.09)

    def pose(self, t):
        p = self.w.pose(t + self.phase)
        off = np.array([self.x0 - self.w.speed * self.phase, 0.0])
        return p, off

    def head(self, t):
        p, off = self.pose(t)
        return p["pelvis"] + off + [0.03, self.w.seg["torso"] + self.w.seg["head"] * 0.55]

    def neck(self, t):
        p, off = self.pose(t)
        return p["pelvis"] + off + [0.02, self.w.seg["torso"]]

    def update(self, t, dt, wind):
        if self.braid:
            self.braid.pin(0, self.head(t) + [-self.head_r * 0.7, -0.02])
            self.braid.colliders[0] = (self.neck(t) + [0.02, -0.16], 0.1)
            # air moves backwards relative to a walker: drag pushes the braid behind the head
            self.braid.step(dt, wind=(wind * 0.6 - self.w.speed * 5, 0))
        n = self.neck(t)
        self.scarf.move_pins(n - self.scarf_prev)
        self.scarf_prev = n.copy()
        self.scarf.step(dt, wind=(-self.w.speed * 6 + wind, 0))

    def draw(self, d, t, cam_x):
        p, off = self.pose(t)
        hip = p["pelvis"] + off
        neck = self.neck(t)
        s = self.seed
        for i, L in enumerate(p["legs"]):
            shade = INK if i == 0 else (70, 64, 80)
            line(d, [L["hip"] + off, L["knee"] + off, L["ankle"] + off,
                     L["ankle"] + off + [0.11 * self.h / 1.75, 0]], cam_x, 6, shade, s + i)
        # coat: trapezoid from shoulders to below hips
        coat = [neck + [-0.09, 0], neck + [0.09, 0], hip + [0.13, -0.18], hip + [-0.15, -0.18], neck + [-0.09, 0]]
        d.polygon([to_px(q, cam_x) for q in coat], fill=(46, 40, 58))
        line(d, coat, cam_x, 3, INK, s + 7)
        # arms swing opposite to legs (counter-rotation), elbow by IK
        for i, sign in ((0, 1), (1, -1)):
            ph = 2 * np.pi * ((t + self.phase) / self.w.period)
            hand = neck + [0.0, -0.02] + np.array([np.sin(ph) * 0.22 * sign, -0.55])
            from .ik import two_bone
            elbow, wrist = two_bone(neck + [0, -0.02], hand, self.w.seg["upper_arm"], self.w.seg["forearm"], bend=-1)
            line(d, [neck + [0, -0.02], elbow, wrist], cam_x, 5, INK if i else (70, 64, 80), s + 10 + i)
        hx, hy = to_px(self.head(t), cam_x)
        r = self.head_r * SCALE
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(232, 214, 196), outline=INK, width=3)
        if self.braid:
            line(d, self.braid.p, cam_x, 7, (60, 30, 24), s + 20)
        sc = self.scarf.p.reshape(self.scarf.rows, self.scarf.cols, 2)
        for c in range(self.scarf.cols):
            line(d, sc[:, c], cam_x, 4, (170, 30, 40), s + 30 + c, tremble=False)


def render(out_dir, seconds=4.0, fps=24):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    frames = out / "frames"
    frames.mkdir(exist_ok=True)
    dt = 1 / fps
    wind = 1.6
    figs = [Figure(0.0, 1.62, 1.1, 0.0, True, 1), Figure(0.55, 1.80, 1.1, 0.27, False, 2)]
    rf = rain.RainField(n=900, width=W / SCALE + 2, height=H / SCALE, rain_rate=8, wind=wind, seed=4)
    lamps = [(-1.2, 2.3), (1.4, 2.3), (4.0, 2.3), (6.6, 2.3)]
    n_frames = int(seconds * fps)
    sub = 4
    for k in range(n_frames):
        t = k * dt
        for j in range(sub):
            for f in figs:
                f.update(t + j * dt / sub, dt / sub, wind)
            rf.step(dt / sub, t + j * dt / sub)
        cam_x = 0.3 + 1.1 * t
        img = np.zeros((H, W, 3))
        yy = np.linspace(0, 1, H)[:, None]
        img[:] = (np.array([18, 22, 44]) * (1 - yy) + np.array([40, 38, 60]) * yy)[:, None, :] / 255
        img[GROUND:] = np.array([30, 30, 38]) / 255
        for lx, ly in lamps:
            px, py = to_px((lx, ly), cam_x)
            g = optics.lamp_glow((H, W), (px, py), 26, sigma_fog=0.25)
            img += g[..., None] * np.array([1.0, 0.78, 0.45]) * 0.9
        img = np.clip(img, 0, 1)
        pil = Image.fromarray((img * 255).astype(np.uint8))
        d = ImageDraw.Draw(pil)
        for lx, ly in lamps:
            a, b = to_px((lx, 0), cam_x), to_px((lx, ly), cam_x)
            d.line([a, b], fill=(15, 14, 20), width=7)
            d.ellipse([b[0] - 9, b[1] - 9, b[0] + 9, b[1] + 9], fill=(255, 236, 190))
        for f in figs:
            f.draw(d, t, cam_x)
        arr = np.asarray(pil).astype(float) / 255
        arr = optics.wet_street_reflection(arr, GROUND, wetness=0.85, roughness=0.35, view_cos=0.12, seed=k)
        pil = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
        d = ImageDraw.Draw(pil, "RGBA")
        # puddle ripples at real splash points (recent ones only)
        rr = np.linspace(0, 0.3, 60)
        for sx, t0, size in rf.splashes[-400:]:
            age = t - t0
            if 0 <= age < 0.6:
                h = rain.ripple(rr, age)
                rad = rr[np.argmax(h)] * SCALE * 0.5 * (size / 2)
                if rad > 1:
                    px = W * 0.5 + (sx - rf.W / 2) * SCALE
                    py = GROUND + 30 + (hash((round(sx, 3), round(t0, 3))) % 200)
                    alpha = int(160 * np.exp(-1.8 * age))
                    d.ellipse([px - rad, py - rad * 0.25, px + rad, py + rad * 0.25], outline=(200, 205, 230, alpha), width=1)
        s0, s1 = rf.streaks(shutter=1 / 48)
        for a, b in zip(s0, s1):
            pa = (W * 0.5 + (a[0] - rf.W / 2) * SCALE, H - a[1] * SCALE)
            pb = (W * 0.5 + (b[0] - rf.W / 2) * SCALE, H - b[1] * SCALE)
            d.line([pa, pb], fill=(190, 200, 230, 90), width=1)
        pil.convert("RGB").save(frames / f"f{k:04d}.png")
    video = out / "science_demo_paris_rain.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames / "f%04d.png"),
                    "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(video)], check=True)
    picks = [Image.open(frames / f"f{i:04d}.png") for i in np.linspace(0, n_frames - 1, 4).astype(int)]
    sheet = Image.new("RGB", (W * 4, H), "white")
    for i, im in enumerate(picks):
        sheet.paste(im, (i * W, 0))
    sheet.save(out / "science_demo_contact_sheet.png")
    return video


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--fps", type=int, default=24)
    a = ap.parse_args()
    print(render(a.out_dir, a.seconds, a.fps))
