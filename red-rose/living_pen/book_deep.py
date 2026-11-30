"""Deep-read exercises: measured tools rebuilt from the third, chapter-by-chapter pass over the books.

Every function is original code; the books only gave the principle (page refs live in book_school).
- lip_sync_schedule   ANI-18  dialogue: mouth on the modulation, body leads, closed mouths held (disney 460-463)
- stagger_sequence    ANI-14  the 4-5-4-5-6-5-6-7 stagger; vibration with no two images in one place (disney 115-116)
- growth_proportions  FIG-21  head x2, torso x3, arms x4, legs x5 from birth; eye axis drops to centre (anatomy 122-124)
- contact_shadow      ANI-15  the shadow that pins a figure to the ground (disney 251)
- eye_pair            FRM-13  eyes sit on a line square to the face axis, whatever the tilt (hammond 126)
"""
import math
import random

from .book_exercises import ACCENT, GUIDE, INK, SOFT, _Sheet, _nib, _straight

# ---------------------------------------------------------------- dialogue (ANI-18)
SHAPES = {"closed": "m b p", "open": "a h", "wide": "e i t g k s", "round": "o u w y", "fv": "f v", "rest": "_"}
_PHON = {p: s for s, ps in SHAPES.items() for p in ps.split()}
LEAD = {"soft": 2, "normal": 3, "strong": 5}


def lip_sync_schedule(events, fps=24, strength="normal"):
    """events: [(seconds, phoneme)] in order. Mouth keys land on the sound; head/body accents lead it.

    Rules (paraphrased from the book): closed mouths (m b p) sit on the consonant and stay closed at least
    two frames; the body/head move leads the heavy modulation by a few frames (more for strong lines);
    the last shape is held into the pause instead of snapping to rest.
    """
    if strength not in LEAD or not 1 <= fps <= 120 or not events:
        raise ValueError("strength soft|normal|strong, fps 1..120 and at least one event")
    keys, last = [], -1
    for t, ph in events:
        if ph not in _PHON or t < 0:
            raise ValueError(f"bad event {(t, ph)}")
        f = max(round(t * fps), last + 1)
        if keys and keys[-1]["shape"] == "closed" and f - keys[-1]["frame"] < 2:
            f = keys[-1]["frame"] + 2                      # a closed mouth must be seen for two frames
        keys.append({"frame": f, "shape": _PHON[ph], "phoneme": ph}); last = f
    accents = [{"frame": max(0, k["frame"] - LEAD[strength]), "for_frame": k["frame"]}
               for k in keys if k["shape"] in ("open", "round")]
    end_hold = {"frame": keys[-1]["frame"] + 1, "shape": keys[-1]["shape"], "softened": True}
    holds = [b["frame"] - a["frame"] for a, b in zip(keys, keys[1:]) if a["shape"] == "closed"]
    return {"keys": keys, "body_accents": accents, "end_hold": end_hold, "lead_frames": LEAD[strength],
            "min_closed_hold": min(holds) if holds else None,
            "end_keeps_last_shape": end_hold["shape"] != "rest"}


def _mouth(sh, cx, cy, r, shape):
    if shape == "closed":
        sh.line(_straight((cx - r, cy), (cx + r, cy), 4), width=3, angle=_nib((cx - r, cy), (cx + r, cy)))
    elif shape == "open":
        sh.ellipse(cx, cy, r * .8, r * .75, width=2.4)
    elif shape == "wide":
        sh.ellipse(cx, cy, r, r * .35, width=2.4)
        sh.line(_straight((cx - r * .7, cy - r * .1), (cx + r * .7, cy - r * .1), 4), width=1.2, rgb=SOFT, angle=0)
    elif shape == "round":
        sh.ellipse(cx, cy, r * .42, r * .5, width=2.6)
    elif shape == "fv":
        sh.line([(cx - r, cy), (cx, cy + r * .12), (cx + r, cy)], width=2.4)
        sh.line(_straight((cx - r * .5, cy - r * .12), (cx + r * .5, cy - r * .12), 4), width=1.2, rgb=SOFT, angle=0)
    else:
        sh.line([(cx - r * .8, cy), (cx, cy + r * .08), (cx + r * .8, cy)], width=2)


def lip_sync():
    """ANI-18: a short line 'mama, oh beep!' as mouth keys on a frame ruler, body accents ahead of the sound."""
    ev = [(0.0, "m"), (0.06, "a"), (0.2, "m"), (0.24, "a"), (0.5, "o"), (0.75, "b"), (0.8, "e"), (0.95, "p")]
    r = lip_sync_schedule(ev, 24, "normal")
    sh = _Sheet(); last = r["end_hold"]["frame"]; x = lambda f: .08 + .84 * f / last
    sh.line(_straight((.06, .62), (.94, .62), 10), width=1.2, rgb=GUIDE, angle=90)
    for f in range(last + 1):
        sh.line([(x(f), .61), (x(f), .63 + (.015 if f % 6 == 0 else 0))], width=1, rgb=GUIDE)
    for k in r["keys"] + [r["end_hold"]]:
        _mouth(sh, x(k["frame"]), .45, .032, k["shape"])
        sh.line([(x(k["frame"]), .5), (x(k["frame"]), .6)], width=1, rgb=GUIDE)
    for a in r["body_accents"]:
        sh.line([(x(a["frame"]), .66), (x(a["frame"]), .74)], width=2, rgb=ACCENT)
        sh.line([(x(a["frame"]), .74), (x(a["for_frame"]), .74)], width=1.2, rgb=ACCENT)
    _, spec = sh.spec()
    return spec, {"lesson": "ANI-18", **{k: r[k] for k in ("lead_frames", "min_closed_hold", "end_keeps_last_shape")},
                  "keys": [(k["frame"], k["shape"]) for k in r["keys"]]}


# ---------------------------------------------------------------- stagger and vibration (ANI-14)
def stagger_sequence(start, end):
    """Exposure order for a tense, progressing stagger: 4 5 | 4 5 6 | 5 6 7 | ... | end-2 end-1 end."""
    if type(start) is not int or type(end) is not int or end - start < 2:
        raise ValueError("integer drawings with end >= start + 2")
    seq = [start, start + 1]
    for k in range(start, end - 1):
        seq += [k, k + 1, k + 2]
    return seq


def vibration_positions(n, progress, amp, seed=3):
    """Two interleaved extremes (odd/even) creeping forward; successive images never share a place."""
    if n < 3 or amp <= 0:
        raise ValueError("n >= 3 and positive amplitude")
    rnd = random.Random(seed); out = []
    for i in range(n):
        base = progress * i / (n - 1)
        side = amp if i % 2 else -amp
        # the two extremes also differ vertically, so forward creep can never cancel the jump
        out.append((base + side * (.7 + .3 * rnd.random()), side * .5 * (.8 + .2 * rnd.random())))
    gaps = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(out, out[1:])]
    return out, round(min(gaps), 6)


def stagger_vibration():
    """ANI-14: top row the stagger exposure (drawing number per frame); bottom a vibrating take."""
    sh = _Sheet(); seq = stagger_sequence(4, 9)
    for f, d in enumerate(seq):
        x, y = .07 + .86 * f / (len(seq) - 1), .38 - (d - 4) * .045
        sh.dot(x, y, r=.008, rgb=INK if f == 0 or d > seq[f - 1] else ACCENT)
        if f:
            px, py = .07 + .86 * (f - 1) / (len(seq) - 1), .38 - (seq[f - 1] - 4) * .045
            sh.line(_straight((px, py), (x, y), 3), width=1.2, rgb=GUIDE)
    pts, gap = vibration_positions(8, .5, .025)
    for i, (dx, dy) in enumerate(pts):
        sh.ellipse(.25 + dx, .72 + dy, .05, .06, width=1.6 if i < 7 else 2.6, rgb=SOFT if i < 7 else INK)
    _, spec = sh.spec()
    return spec, {"lesson": "ANI-14", "stagger": seq, "min_successive_gap": gap, "amp": .025,
                  "never_same_place": gap > .5 * .025}


# ---------------------------------------------------------------- growth (FIG-21)
_BIRTH = {"head": 12.5, "torso": 18.5, "legs": 19.0, "arms": 19.5}   # cm, ~50 cm newborn, about four heads
_FACTOR = {"head": 2, "torso": 3, "legs": 5, "arms": 4}


def growth_proportions(t):
    """t = 0 newborn .. 1 fully grown. Linear blend of the book's growth factors; the eye axis rises to mid-head."""
    if not 0 <= t <= 1:
        raise ValueError("t in 0..1")
    seg = {k: v * (1 + (_FACTOR[k] - 1) * t) for k, v in _BIRTH.items()}
    height = seg["head"] + seg["torso"] + seg["legs"]
    return {"t": t, **{k: round(v, 2) for k, v in seg.items()}, "height": round(height, 2),
            "heads_tall": round(height / seg["head"], 2), "eye_axis_from_top": round(.6 - .1 * t, 3)}


def age_growth():
    """FIG-21: four ages on one ground line; the head gets relatively smaller and the legs take over."""
    sh = _Sheet(); rows = []; scale = .82 / growth_proportions(1)["height"]
    for i, t in enumerate((0., .3, .6, 1.)):
        g = growth_proportions(t); cx, ground = .14 + .24 * i, .92
        hh, to, lg = g["head"] * scale, g["torso"] * scale, g["legs"] * scale
        top = ground - g["height"] * scale
        sh.ellipse(cx, top + hh / 2, hh * .4, hh / 2, width=2.2)
        ey = top + hh * g["eye_axis_from_top"]
        sh.line(_straight((cx - hh * .3, ey), (cx + hh * .3, ey), 3), width=1, rgb=GUIDE, angle=0)
        neck, hip = top + hh, top + hh + to
        sh.line(_straight((cx, neck), (cx, hip), 4), width=2.6)
        for s in (-1, 1):
            sh.line(_straight((cx, hip), (cx + s * hh * .25, ground), 4), width=2.4)
            sh.line(_straight((cx, neck + to * .1), (cx + s * hh * .45, neck + g["arms"] * scale), 4), width=2)
        rows.append({"t": t, "heads_tall": g["heads_tall"], "eye_axis_from_top": g["eye_axis_from_top"]})
    sh.line(_straight((.04, .92), (.96, .92), 8), width=1.2, rgb=GUIDE, angle=90)
    _, spec = sh.spec()
    return spec, {"lesson": "FIG-21", "ages": rows,
                  "head_share_falls": all(a["heads_tall"] < b["heads_tall"] for a, b in zip(rows, rows[1:]))}


# ---------------------------------------------------------------- contact shadow (ANI-15)
def contact_shadow(x, height, base_w=.12, max_h=.5):
    """Shadow stays under the object; it narrows and fades as the object lifts off the ground."""
    if height < 0 or base_w <= 0 or max_h <= 0:
        raise ValueError("height >= 0, positive base width and max height")
    k = max(.25, 1 - height / max_h * .75)
    return {"x": x, "width": round(base_w * k, 5), "opacity": round(.25 + .6 * k, 4)}


def contact_shadows():
    """ANI-15: a hopping ball with its ground shadow at every key."""
    sh = _Sheet(); ground = .82; rows = []
    for i in range(7):
        x = .1 + .8 * i / 6; h = .4 * math.sin(math.pi * i / 2) ** 2
        s = contact_shadow(x, h)
        g = int(255 - 140 * s["opacity"])
        sh.ellipse(x, ground, s["width"] / 2, .012, width=2.4, rgb=[g, g, g + 4])
        sh.ellipse(x, ground - .045 - h, .04, .04, width=2.2)
        rows.append({"ball_x": round(x, 4), "shadow_x": round(s["x"], 4), "height": round(h, 4),
                     **{k: s[k] for k in ("width", "opacity")}})
    _, spec = sh.spec()
    hi = sorted(rows, key=lambda r: r["height"])
    return spec, {"lesson": "ANI-15", "keys": rows,
                  "narrows_when_high": hi[0]["width"] >= hi[-1]["width"],
                  "always_under": all(r["ball_x"] == r["shadow_x"] for r in rows)}


# ---------------------------------------------------------------- eyes in pairs (FRM-13)
def eye_pair(cx, cy, tilt_deg, spacing):
    """Eye centres on a line perpendicular to the face's centre axis (the axis leans by tilt_deg)."""
    a = math.radians(tilt_deg)
    ux, uy = math.cos(a), math.sin(a)                    # eye-line direction
    left = (cx - ux * spacing / 2, cy - uy * spacing / 2); right = (cx + ux * spacing / 2, cy + uy * spacing / 2)
    axis = (-uy, ux)
    dot = ux * axis[0] + uy * axis[1]
    return {"left": left, "right": right, "axis": axis, "angle_to_axis_deg": round(math.degrees(math.acos(max(-1, min(1, dot)))), 6)}


def eye_pair_tilt():
    """FRM-13: three heads tilted -20, 0, +20 degrees; the eyes follow the tilt instead of staying level."""
    sh = _Sheet(); rows = []
    for i, tilt in enumerate((-20, 0, 20)):
        cx, cy, r = .2 + .3 * i, .5, .12
        e = eye_pair(cx, cy - r * .05, tilt, r * .8)
        rot = math.radians(tilt)
        sh.ellipse(cx, cy, r * .85, r, rot=rot, width=2.4)
        ax = e["axis"]
        sh.line(_straight((cx - ax[0] * r, cy - ax[1] * r), (cx + ax[0] * r, cy + ax[1] * r), 4), width=1, rgb=GUIDE)
        sh.line(_straight(e["left"], e["right"], 4), width=1, rgb=GUIDE)
        for p in (e["left"], e["right"]):
            sh.ellipse(*p, r * .15, r * .09, rot=rot, width=2.2)
            sh.dot(*p, r=r * .05)
        rows.append({"tilt": tilt, "angle_to_axis_deg": e["angle_to_axis_deg"]})
    _, spec = sh.spec()
    return spec, {"lesson": "FRM-13", "heads": rows}


DEEP_EXERCISES = {"lip-sync": lip_sync, "stagger-vibration": stagger_vibration, "age-growth": age_growth,
                  "contact-shadow": contact_shadows, "eye-pair-tilt": eye_pair_tilt}
