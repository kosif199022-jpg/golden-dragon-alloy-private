"""Native practice drawings for the book-school lessons.

Every exercise is original geometry written for the Living Pen; nothing is
traced from the books. Each returns a native qalam spec plus measurements the
examiner can check (for example: the bouncing ball keeps its area, the eye line
sits at half the head height, the contrapposto pelvis and shoulders tilt in
opposite directions). Coordinates are normalized to a square page.
"""
import math

from .description_plan import compile_plan

INK = [40, 30, 28]
GUIDE = [150, 156, 162]
ACCENT = [196, 72, 44]
SOFT = [110, 96, 90]
TAU = 2 * math.pi


class _Sheet:
    def __init__(self, size=512):
        self.size = size
        self.rows = []
        self.profiles = {}

    def line(self, points, width=2.5, rgb=INK, pressure=.9, angle=45, duration=.3, profile=None):
        pts = []
        for x, y in points:
            p = [min(1., max(0., float(x))), min(1., max(0., float(y)))]
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-6:
                pts.append(p)
        if len(pts) < 2:
            return
        if len(self.rows) >= 256:
            raise ValueError("exercise stroke budget exceeded")
        if profile is not None:
            self.profiles[len(self.rows)] = profile
        self.rows.append(dict(points=pts, width=width, rgb=list(rgb), pressure=pressure,
                              angle=angle, duration=duration))

    def ellipse(self, cx, cy, rx, ry, rot=0., a0=0., a1=TAU, n=40, **kw):
        c, s = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            x, y = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + x * c - y * s, cy + x * s + y * c))
        self.line(pts, **kw)

    def dot(self, x, y, r=.006, **kw):
        kw.setdefault("width", 2)
        self.ellipse(x, y, r, r, n=10, **kw)

    def spec(self):
        plan = dict(width=self.size, height=self.size, anchors={}, strokes=self.rows)
        spec = compile_plan(**plan)
        for i, prof in self.profiles.items():
            n = len(spec["strokes"][i]["points"])
            spec["strokes"][i]["pressure"] = [round(max(0., min(1., prof(k / (n - 1)))), 4) for k in range(n)]
        return plan, spec


def _straight(a, b, n=6):
    """Evenly spaced points so the plan smoothing keeps a straight edge straight."""
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def _nib(a, b):
    """Nib angle across the stroke so a straight edge keeps its full width."""
    return round((math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90) % 180, 2)


def _hatch_inside(sheet, inside, shade, threshold, angle, spacing, width, rgb, box):
    """Parallel hatch lines kept where inside(x,y) and shade(x,y) > threshold."""
    x0, y0, x1, y1 = box
    dx, dy = math.cos(angle), math.sin(angle)
    nx, ny = -dy, dx
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half = math.hypot(x1 - x0, y1 - y0) / 2
    k = -half
    while k <= half:
        seg = []
        for i in range(81):
            t = -half + 2 * half * i / 80
            x, y = cx + nx * k + dx * t, cy + ny * k + dy * t
            if inside(x, y) and shade(x, y) > threshold:
                seg.append((x, y))
            elif len(seg) >= 2:
                sheet.line(seg, width=width, rgb=rgb, pressure=.8, duration=.05); seg = []
            else:
                seg = []
        if len(seg) >= 2:
            sheet.line(seg, width=width, rgb=rgb, pressure=.8, duration=.05)
        k += spacing


def _sphere_shade(cx, cy, r, light=(-.55, -.6, .58)):
    lx, ly, lz = light
    n = math.sqrt(lx * lx + ly * ly + lz * lz); lx, ly, lz = lx / n, ly / n, lz / n

    def shade(x, y):
        u, v = (x - cx) / r, (y - cy) / r
        q = u * u + v * v
        if q >= 1:
            return 0.
        w = math.sqrt(1 - q)
        lam = u * lx + v * ly + w * lz
        s = 1 - max(0., lam)                    # 0 = full light, 1 = darkest
        if lam < 0:                             # reflected light along the shadow rim
            s -= .45 * (1 - w) ** 2
        return s
    return shade


def shaded_sphere():
    """VAL-01: five elements of shading with hatch density, no outline."""
    sh = _Sheet()
    cx, cy, r = .45, .45, .24
    shade = _sphere_shade(cx, cy, r)
    inside = lambda x, y: (x - cx) ** 2 + (y - cy) ** 2 < r * r
    box = (cx - r, cy - r, cx + r, cy + r)
    _hatch_inside(sh, inside, shade, .12, .25 * math.pi / 2, .032, 1.0, SOFT, box)   # halftone veil
    for t, a in ((.35, .25), (.55, -.6), (.72, .95), (.86, -1.25)):
        _hatch_inside(sh, inside, shade, t, a * math.pi / 2, .017, 1.6, INK, box)
    # cast shadow opposite the light, darkest tone, touching the sphere base
    ex, ey, erx, ery = cx + .1, cy + r * .98, r * 1.05, r * .22
    ins = lambda x, y: ((x - ex) / erx) ** 2 + ((y - ey) / ery) ** 2 < 1
    _hatch_inside(sh, ins, lambda x, y: 1., 0, 0., .011, 2.2, INK, (ex - erx, ey - ery, ex + erx, ey + ery))
    _hatch_inside(sh, ins, lambda x, y: 1., 0, math.pi / 2, .02, 1.6, INK, (ex - erx, ey - ery, ex + erx, ey + ery))
    sh.line([(.08, ey + ery * .4), (.92, ey + ery * .4)], width=1, rgb=GUIDE)
    plan, spec = sh.spec()
    samples = {name: round(shade(cx + r * u, cy + r * v), 3) for name, (u, v) in {
        "full_light": (-.45, -.5), "halftone": (0., 0.), "core_shadow": (.55, .45),
        "reflected_light": (.74, .64)}.items()}
    return spec, {"lesson": "VAL-01", "light": "upper left", "shade_samples": samples,
                  "outline_strokes": 0}


def hatched_sphere():
    """VAL-06: hatching that follows the form (arcs around the light)."""
    sh = _Sheet()
    cx, cy, r = .5, .48, .26
    shade = _sphere_shade(cx, cy, r)
    hx, hy = cx - .45 * r, cy - .5 * r
    for layer, (ox, oy, start) in enumerate(((hx, hy, .4), (hx + .05, hy - .03, .66))):
        rad = .06
        while rad < 2.1 * r:
            seg = []
            for i in range(73):
                a = TAU * i / 72
                x, y = ox + rad * math.cos(a), oy + rad * math.sin(a)
                ok = (x - cx) ** 2 + (y - cy) ** 2 < r * r and shade(x, y) > start
                if ok:
                    seg.append((x, y))
                elif len(seg) >= 2:
                    sh.line(seg, width=1.6, rgb=INK, duration=.05); seg = []
                else:
                    seg = []
            if len(seg) >= 2:
                sh.line(seg, width=1.6, rgb=INK, duration=.05)
            rad += .016 if layer == 0 else .022
    plan, spec = sh.spec()
    return spec, {"lesson": "VAL-06", "hatch": "concentric arcs around the highlight, second layer crossing"}


def gradient_strip():
    """VAL-03: one strip from darkest to paper white with no visible step."""
    sh = _Sheet()
    x, x0, x1 = .1, .1, .9
    count = 0
    while x < x1:
        d = 1 - (x - x0) / (x1 - x0)
        sh.line([(x, .42), (x + .004, .58)], width=1.2 + 2.2 * d, rgb=INK, pressure=.15 + .85 * d,
                angle=0, duration=.03)
        x += .0045 + .02 * (1 - d) ** 1.5
        count += 1
    plan, spec = sh.spec()
    return spec, {"lesson": "VAL-03", "strokes": count, "rule": "spacing grows and pressure falls smoothly"}


def form_primitives():
    """FRM-01: sphere, box, cylinder and cone, each showing more than one face."""
    sh = _Sheet()
    sh.ellipse(.27, .27, .14, .14, width=2.6)
    sh.ellipse(.27, .27, .14, .045, a0=0, a1=math.pi, width=1.4, rgb=GUIDE)
    sh.ellipse(.27, .27, .05, .14, a0=-math.pi / 2, a1=math.pi / 2, width=1.4, rgb=GUIDE)
    a, b, c, d = (.6, .18), (.8, .14), (.9, .22), (.7, .26)
    down = lambda p: (p[0], p[1] + .17)
    for p, q in ((a, b), (b, c), (c, d), (d, a), (a, down(a)), (d, down(d)), (c, down(c)),
                 (down(a), down(d)), (down(d), down(c))):
        sh.line(_straight(p, q), width=2.6, angle=_nib(p, q))
    sh.ellipse(.27, .62, .12, .04, width=2.6)
    sh.line([(.15, .62), (.15, .86)], width=2.6); sh.line([(.39, .62), (.39, .86)], width=2.6)
    sh.ellipse(.27, .86, .12, .04, a0=0, a1=math.pi, width=2.6)
    sh.ellipse(.27, .86, .12, .04, a0=math.pi, a1=TAU, width=1.2, rgb=GUIDE)
    sh.ellipse(.75, .84, .12, .04, width=2.6)
    sh.line(_straight((.63, .84), (.75, .56)), width=2.6, angle=_nib((.63, .84), (.75, .56)))
    sh.line(_straight((.75, .56), (.87, .84)), width=2.6, angle=_nib((.75, .56), (.87, .84)))
    plan, spec = sh.spec()
    return spec, {"lesson": "FRM-01", "forms": ["sphere", "box", "cylinder", "cone"],
                  "visible_faces_box": 3}


def head_proportions():
    """FRM-03: front head with halves and thirds; features hung on the guides."""
    sh = _Sheet()
    top, chin, cx, half_w = .2, .8, .5, .2
    eye_y = (top + chin) / 2
    hairline, brow, nose_y = .3, .3 + (chin - .3) / 3, .3 + 2 * (chin - .3) / 3
    ew = 2 * half_w / 5
    for y in (top, hairline, brow, eye_y, nose_y, chin):
        sh.line([(.22, y), (.78, y)], width=1, rgb=GUIDE)
    sh.line([(cx, .16), (cx, .84)], width=1, rgb=GUIDE)
    sh.ellipse(cx, (top + chin) / 2, half_w, (chin - top) / 2, width=2.6)
    for side in (-1, 1):
        ex = cx + side * (ew / 2 + ew / 2)
        sh.ellipse(ex, eye_y, ew / 2, ew / 5, width=2.2)
        sh.dot(ex, eye_y, .011, rgb=INK)
        sh.line([(ex - ew * .55, brow - .005), (ex, brow - .02), (ex + ew * .55, brow - .008)], width=2.4)
        sh.ellipse(cx + side * (half_w + .018), (brow + nose_y) / 2, .022, (nose_y - brow) / 2,
                   width=2.2)
    sh.line([(cx - ew / 2, nose_y - .01), (cx - ew * .2, nose_y + .01), (cx + ew * .2, nose_y + .01),
             (cx + ew / 2, nose_y - .01)], width=2.4)
    mouth_y = nose_y + (chin - nose_y) / 3
    sh.line([(cx - ew, mouth_y), (cx - ew * .3, mouth_y - .01), (cx, mouth_y - .004),
             (cx + ew * .3, mouth_y - .01), (cx + ew, mouth_y)], width=2.4)
    plan, spec = sh.spec()
    return spec, {"lesson": "FRM-03", "eye_line_ratio": round((eye_y - top) / (chin - top), 4),
                  "thirds": [round(brow - hairline, 4), round(nose_y - brow, 4), round(chin - nose_y, 4)],
                  "eye_gap_over_eye_width": 1.0, "head_width_in_eyes": 5.0}


def head_turn():
    """FRM-04: circle-and-cross layout at three yaw angles; features follow the curves."""
    sh = _Sheet()
    pitch = math.radians(12)
    out = []
    for cx, yaw_deg in ((.19, 0), (.5, 35), (.81, 70)):
        yaw, cy, r = math.radians(yaw_deg), .42, .12
        sh.ellipse(cx, cy, r, r, width=2.4)
        mer = []
        for i in range(25):
            phi = -math.pi / 2 + math.pi * i / 24
            mer.append((cx + r * math.sin(yaw) * math.cos(phi), cy + r * math.sin(phi)))
        sh.line(mer, width=1.4, rgb=ACCENT)
        eq = []
        for i in range(25):
            lam = -math.pi / 2 + math.pi * i / 24
            eq.append((cx + r * math.sin(lam), cy + r * math.sin(pitch) * math.cos(lam)))
        sh.line(eq, width=1.2, rgb=GUIDE)
        chin = (cx + r * math.sin(yaw) * .55, cy + r * 1.45)
        sh.line([(cx - r * math.cos(yaw) * .95, cy + r * .2), (cx - r * .5 * math.cos(yaw) + r * .25 * math.sin(yaw), cy + r * 1.2), chin,
                 (cx + r * .55 * math.cos(yaw) + r * .45 * math.sin(yaw), cy + r * 1.1), (cx + r * .98, cy + r * .1)],
                width=2.4)
        for off in (-.42, .42):
            lam = yaw + off
            if math.cos(lam) > .05:
                ex = cx + r * math.sin(lam)
                ey = cy + r * math.sin(pitch) * math.cos(lam) + .005
                sh.ellipse(ex, ey, .022 * math.cos(lam) + .003, .01, width=2)
        out.append({"yaw_deg": yaw_deg, "center_line_offset": round(r * math.sin(yaw), 4)})
    plan, spec = sh.spec()
    return spec, {"lesson": "FRM-04", "heads": out}


def tapered_strokes():
    """FRM-08: quick hair strokes, heavy start and thin end, in growth direction, layered."""
    sh = _Sheet()
    taper = lambda t: 1 - t ** 1.6
    for layer, (rgb, width, n) in enumerate(((SOFT, 2.6, 26), (INK, 2.2, 22))):
        for i in range(n):
            x0 = .12 + .76 * i / (n - 1) + .006 * layer
            bend = .08 + .05 * math.sin(i * 1.7 + layer)
            pts = [(x0 + bend * t * t, .25 + .5 * t - .03 * math.sin(math.pi * t)) for t in (j / 6 for j in range(7))]
            sh.line(pts, width=width, rgb=rgb, pressure=1, angle=0, duration=.12, profile=taper)
    sh.line([(.12, .84), (.88, .84)], width=3.2, rgb=GUIDE, angle=0)
    plan, spec = sh.spec()
    tapered = all(isinstance(s["pressure"], list) and s["pressure"][0] > .9 and s["pressure"][-1] < .05
                  for s in spec["strokes"][:-1])
    return spec, {"lesson": "FRM-08", "all_strokes_tapered": tapered, "layers": 2}


def _stick_pose(kind):
    """Shared pose skeleton for balance lessons. Returns points by name."""
    if kind == "contrapposto":
        P = dict(head=(.5, .12), neck=(.5, .22), sh_l=(.37, .205), sh_r=(.63, .245),
                 spine_mid=(.455, .37), pelvis_c=(.48, .52), hip_l=(.4, .545), hip_r=(.56, .5),
                 knee_l=(.385, .72), ankle_l=(.345, .885), toe_l=(.315, .9),
                 knee_r=(.535, .71), ankle_r=(.5, .9), toe_r=(.53, .92),
                 elbow_l=(.33, .37), hand_l=(.35, .52), elbow_r=(.71, .36), hand_r=(.585, .475),
                 support=(.5, .92))
    else:  # one-leg balance, torso leaning forward, free leg lifted back
        P = dict(head=(.47, .13), neck=(.5, .22), sh_l=(.39, .22), sh_r=(.61, .24),
                 spine_mid=(.52, .36), pelvis_c=(.54, .5), hip_l=(.47, .51), hip_r=(.6, .49),
                 knee_l=(.53, .7), ankle_l=(.52, .9), toe_l=(.56, .92),
                 knee_r=(.72, .6), ankle_r=(.84, .72), toe_r=(.87, .7),
                 elbow_l=(.25, .26), hand_l=(.13, .24), elbow_r=(.74, .27), hand_r=(.86, .25),
                 support=(.52, .92))
    return P


def _draw_pose(sh, P):
    sh.ellipse(P["head"][0], P["head"][1], .055, .065, width=2.6)
    sh.line([P["neck"], P["spine_mid"], P["pelvis_c"]], width=3.2, rgb=ACCENT)
    bones = [("sh_l", "sh_r"), ("hip_l", "hip_r"), ("neck", "sh_l"), ("neck", "sh_r")]
    for s in ("l", "r"):
        bones += [("sh_" + s, "elbow_" + s), ("elbow_" + s, "hand_" + s), ("hip_" + s, "knee_" + s),
                  ("knee_" + s, "ankle_" + s), ("ankle_" + s, "toe_" + s)]
    for a, b in bones:
        sh.line(_straight(P[a], P[b]), width=2.6, angle=_nib(P[a], P[b]))
    for j in ("sh_l", "sh_r", "hip_l", "hip_r", "elbow_l", "elbow_r", "knee_l", "knee_r"):
        sh.dot(*P[j], r=.008, rgb=INK)
    x = P["neck"][0]
    y = P["neck"][1]
    while y < .93:  # dashed plumb line from the pit of the neck
        sh.line([(x, y), (x, min(.935, y + .02))], width=1.2, rgb=GUIDE, duration=.02)
        y += .035
    sx, sy = P["support"]
    sh.line([(sx - .04, sy + .01), (sx + .04, sy + .01)], width=3, rgb=ACCENT)


def _angle(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def pose_report(P):
    pelvis, shoulder = _angle(P["hip_l"], P["hip_r"]), _angle(P["sh_l"], P["sh_r"])
    return {"pelvis_tilt_deg": round(pelvis, 2), "shoulder_tilt_deg": round(shoulder, 2),
            "tilts_opposite": pelvis * shoulder < 0,
            "plumb_offset_from_support": round(abs(P["neck"][0] - P["support"][0]), 4),
            "plumb_inside_support": abs(P["neck"][0] - P["support"][0]) <= .04,
            "twins": twins_check({"arm": ([P["sh_l"], P["elbow_l"], P["hand_l"]], [P["sh_r"], P["elbow_r"], P["hand_r"]]),
                                  "leg": ([P["hip_l"], P["knee_l"], P["ankle_l"]], [P["hip_r"], P["knee_r"], P["ankle_r"]])})}


def contrapposto():
    """FIG-07: weight on one leg; pelvis and shoulders tilt opposite; plumb on the support."""
    sh = _Sheet(); P = _stick_pose("contrapposto"); _draw_pose(sh, P)
    plan, spec = sh.spec()
    return spec, dict(lesson="FIG-07", **pose_report(P))


def balance_line():
    """FIG-02: one-leg balance; the line from the neck falls on the standing foot."""
    sh = _Sheet(); P = _stick_pose("balance"); _draw_pose(sh, P)
    plan, spec = sh.spec()
    return spec, dict(lesson="FIG-02", **pose_report(P))


def foreshortened_limb():
    """FIG-09: an arm coming toward the viewer as overlapping cylinders with cross sections."""
    sh = _Sheet()
    segs = [((.25, .25), (.45, .47), .035, .055), ((.45, .47), (.63, .7), .06, .1)]
    for (a, b, r0, r1) in segs:
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        nx, ny = -math.sin(ang), math.cos(ang)
        sh.line([(a[0] + nx * r0, a[1] + ny * r0), (b[0] + nx * r1, b[1] + ny * r1)], width=2.6)
        sh.line([(a[0] - nx * r0, a[1] - ny * r0), (b[0] - nx * r1, b[1] - ny * r1)], width=2.6)
        for k in range(5):
            t = k / 4
            cx, cy = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            rr = r0 + (r1 - r0) * t
            sh.ellipse(cx, cy, rr * .45, rr, rot=ang, width=1.3 if k else 1.0, rgb=GUIDE)
    sh.ellipse(.63, .7, .045, .1, rot=math.atan2(.23, .18), width=2.8)   # crisp near end
    sh.ellipse(.66, .75, .07, .06, width=2.6)                            # fist, nearest form
    plan, spec = sh.spec()
    return spec, {"lesson": "FIG-09", "near_over_far_ratio": round(.1 / .035, 2),
                  "rule": "near forms larger and overlapping; cross sections show the turn"}


def bouncing_ball(bounces=(.5, .3, .15), radius=.035):
    """ANI-01/06/07: arcs, spacing slow at the top, squash/stretch with constant area."""
    sh = _Sheet()
    ground, x = .86, .08
    span = .84 / len(bounces)
    areas = []
    sh.line([(.04, ground + radius), (.96, ground + radius)], width=1.4, rgb=GUIDE)
    for h in bounces:
        n = 9
        for i in range(n):
            q = i / (n - 1)
            px = x + span * q
            py = ground - h * 4 * q * (1 - q)
            vy = h * 4 * (1 - 2 * q)
            speed = abs(vy) / h
            if i in (0, n - 1):
                rx, ry, rot = radius * 1.4, radius / 1.4, 0.
            else:
                k = 1 + .25 * max(0., speed - 1.2)
                rx, ry = radius / k, radius * k
                rot = math.atan2(-vy, span) + math.pi / 2 if k > 1 else 0.
            areas.append(rx * ry)
            sh.ellipse(px, py + (radius - ry if i in (0, n - 1) else 0), rx, ry, rot=rot, width=2.4,
                       rgb=ACCENT if i in (0, n - 1) else INK, n=24)
        x += span
    plan, spec = sh.spec()
    base = radius * radius
    return spec, {"lesson": "ANI-01", "frames": len(areas),
                  "area_max_deviation": round(max(abs(a - base) / base for a in areas), 6),
                  "spacing": "physics parabola: frames bunch at the top and spread near the ground"}


def min_jerk(q):
    return 10 * q ** 3 - 15 * q ** 4 + 6 * q ** 5


def spacing_chart(frames=13):
    """ANI-06: eased spacing (top) against linear spacing (bottom) between two keys."""
    if type(frames) is not int or not 3 <= frames <= 60:
        raise ValueError("frames must be 3..60")
    sh = _Sheet()
    eased = [.1 + .8 * min_jerk(i / (frames - 1)) for i in range(frames)]
    linear = [.1 + .8 * i / (frames - 1) for i in range(frames)]
    for y, xs, rgb in ((.38, eased, ACCENT), (.66, linear, GUIDE)):
        sh.line([(.08, y), (.92, y)], width=1.4, rgb=GUIDE)
        for i, x in enumerate(xs):
            key = i in (0, frames - 1)
            sh.line([(x, y - (.07 if key else .04)), (x, y + (.07 if key else .04))],
                    width=3 if key else 2, rgb=INK if key else rgb)
    plan, spec = sh.spec()
    gaps = [round(b - a, 5) for a, b in zip(eased, eased[1:])]
    return spec, {"lesson": "ANI-06", "eased_gaps": gaps,
                  "middle_gap_over_end_gap": round(gaps[len(gaps) // 2] / gaps[0], 2)}


def arc_path(frames=9):
    """ANI-07: inbetweens on the arc (accent) versus the dead straight chord (grey)."""
    sh = _Sheet()
    a, c, b = (.18, .72), (.42, .18), (.84, .4)
    def bez(t):
        return ((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * c[0] + t * t * b[0],
                (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * c[1] + t * t * b[1])
    sh.line([bez(i / 40) for i in range(41)], width=1.2, rgb=GUIDE)
    sh.line([a, b], width=1.0, rgb=GUIDE)
    dev = 0.
    for i in range(frames):
        t = min_jerk(i / (frames - 1))
        p = bez(t)
        s = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        dev = max(dev, math.dist(p, s))
        key = i in (0, frames - 1)
        sh.dot(*p, r=.022 if key else .012, rgb=INK if key else ACCENT, width=2.6 if key else 2.2)
        if not key:
            sh.dot(*s, r=.008, rgb=GUIDE, width=1.4)
    plan, spec = sh.spec()
    return spec, {"lesson": "ANI-07", "max_arc_deviation": round(dev, 4),
                  "deviation_over_path": round(dev / math.dist(a, b), 3)}


def cartoon_heads():
    """CAR-01/02: one base head shape, eye-nose unit high, middle and low; alternating sizes."""
    sh = _Sheet()
    out = []
    for cx, unit_y, eye_r, nose_r in ((.19, .36, .018, .05), (.5, .45, .03, .03), (.81, .55, .022, .055)):
        cy, w, h = .45, .13, .17
        pts = [(cx + w * math.copysign(abs(math.cos(t)) ** .6, math.cos(t)),
                cy + h * math.copysign(abs(math.sin(t)) ** .6, math.sin(t))) for t in (TAU * i / 48 for i in range(49))]
        sh.line(pts, width=2.6)
        sh.line([(cx, cy - h - .02), (cx, cy + h + .02)], width=1, rgb=GUIDE)
        sh.line([(cx - w - .02, unit_y), (cx + w + .02, unit_y)], width=1, rgb=GUIDE)
        for side in (-1, 1):
            sh.ellipse(cx + side * .045, unit_y - eye_r * .6, eye_r, eye_r * 1.25, width=2.2)
            sh.dot(cx + side * .045 + .006, unit_y - eye_r * .4, .006)
        sh.ellipse(cx, unit_y + nose_r * .8, nose_r * .75, nose_r * .6, width=2.4)
        my = cy + h * .62
        sh.line([(cx - .045, my - .01), (cx, my + .012), (cx + .05, my - .015)], width=2.4)
        out.append({"eye_nose_unit_y": unit_y, "eye_r": eye_r, "nose_r": nose_r})
    plan, spec = sh.spec()
    return spec, {"lesson": "CAR-01", "heads": out, "shared_base_shape": True}


def seeking_lines():
    """MAN-01: light circle-and-X layout, layered seeking lines, then one clean contour."""
    sh = _Sheet()
    cx, cy, r = .5, .42, .2
    sh.ellipse(cx, cy, r, r, width=1.2, rgb=GUIDE, pressure=.35)
    sh.line([(cx, cy - r), (cx + .02, cy + r)], width=1.2, rgb=GUIDE, pressure=.35)
    sh.line([(cx - r, cy + .01), (cx + r, cy + .03)], width=1.2, rgb=GUIDE, pressure=.35)
    def jaw(o):
        return [(cx - r + o, cy), (cx - r * .8 + o, cy + r * .75), (cx - .02 + o, cy + r * 1.35),
                (cx + .04 + o, cy + r * 1.3), (cx + r * .82 + o, cy + r * .7), (cx + r + o * .5, cy - .01)]
    for o in (-.012, .008, -.004):
        sh.line(jaw(o), width=1.4, rgb=SOFT, pressure=.45)
    sh.line(jaw(0), width=3, rgb=INK, pressure=1)
    for side in (-1, 1):
        sh.ellipse(cx + side * .085 + .01, cy + .035, .042, .05, width=2.4)
    plan, spec = sh.spec()
    stages = {"layout": 3, "seeking": 3, "clean": 1 + 2}
    return spec, {"lesson": "MAN-01", "stages": stages, "pressure_layout": .35, "pressure_clean": 1.0}


def twins_check(pairs):
    """ANI-11: flag mirror-identical limb pairs ("twins").

    pairs: {name: (left_polyline, right_polyline)} in normalized coordinates.
    A pair is a twin when, after mirroring the right limb, every segment angle
    differs by under 8 degrees and lengths by under 8 percent.
    """
    out = {}
    for name, (left, right) in pairs.items():
        if len(left) != len(right) or len(left) < 2:
            raise ValueError("limb polylines must match and have 2+ points")
        twin = True
        for (a, b), (c, d) in zip(zip(left, left[1:]), zip(right, right[1:])):
            la, lb = math.dist(a, b), math.dist(c, d)
            ang_l = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
            ang_r = math.degrees(math.atan2(d[1] - c[1], -(d[0] - c[0])))
            diff = abs((ang_l - ang_r + 180) % 360 - 180)
            if diff >= 8 or abs(la - lb) / max(la, lb, 1e-9) >= .08:
                twin = False
        out[name] = twin
    return out


def silhouette_check(image, background=(250, 245, 233), tolerance=60):
    """ANI-03 heuristic: how much of the subject's bounding box the solid mass fills.

    Lower fill means limbs and props reach out of the main mass, which usually
    reads better in silhouette. It is a heuristic, not a judgement of clarity.
    """
    import numpy as np
    arr = np.asarray(image, dtype=np.int16)
    if arr.ndim != 3 or arr.shape[2] < 3:
        raise ValueError("RGB image expected")
    mask = np.abs(arr[:, :, :3] - np.array(background, dtype=np.int16)).sum(axis=2) > tolerance
    if not mask.any():
        return {"ok": False, "reason": "empty drawing"}
    ys, xs = np.nonzero(mask)
    box = (ys.max() - ys.min() + 1) * (xs.max() - xs.min() + 1)
    return {"ok": True, "ink_fraction_of_box": round(float(mask.sum()) / float(box), 4),
            "box_px": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())],
            "note": "heuristic; fill the pose with ink and review the silhouette visually"}


# ======================= second batch: owner's kits + deeper book points =======================
import random as _random

WARM = [214, 120, 40]
COOL = [52, 84, 150]


def _poly_ellipse(cx, cy, rx, ry, n=48, a0=0., a1=TAU):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def _face(sh, cx, cy, r, mood):
    """Bean head with brows, eyes and mouth set together for one mood (MAN-05)."""
    sh.ellipse(cx, cy, r, r * 1.08, width=2.4)
    M = mood if isinstance(mood, tuple) else {  # brow inner/outer lift, eye openness, mouth curve, mouth open
        "neutral": (0, 0, 1., 0., 0.), "joy": (.01, .01, .55, .9, .3), "anger": (-.035, .015, .8, -.4, 0.),
        "sadness": (.03, -.01, .8, -.7, 0.), "surprise": (.04, .03, 1.4, 0., .9), "worry": (.03, -.005, 1.1, -.3, .2)}[mood]
    if len(M) != 5:
        raise ValueError("face controls must have five values")
    bin_, bout, eye, curve, open_ = M
    for side in (-1, 1):
        ex, ey = cx + side * r * .38, cy - r * .1
        sh.ellipse(ex, ey, r * .16, r * .2 * eye, width=2)
        sh.dot(ex + r * .03, ey + r * .03, r * .05)
        inner, outer = (ex - side * r * .18, ey - r * .34 - bin_), (ex + side * r * .2, ey - r * .34 - bout)
        sh.line(_straight(inner, outer, 3), width=2.6, angle=_nib(inner, outer))
    my = cy + r * .5
    if open_ > .5:
        sh.ellipse(cx, my, r * .14, r * .18 * open_, width=2.2)
    else:
        sh.line([(cx - r * .3, my - curve * r * .02), (cx, my + curve * r * .14), (cx + r * .3, my - curve * r * .02)],
                width=2.4)
        if open_:
            sh.line([(cx - r * .2, my + curve * r * .05), (cx + r * .2, my + curve * r * .05)], width=1.4)
    return {"brow_inner_lift": bin_, "eye_open": eye, "mouth_curve": curve}


MOODS = ("neutral", "joy", "anger", "sadness", "surprise", "worry")


def expression_sheet():
    """MAN-05: six expressions on one head; brows, eyes and mouth change together."""
    sh = _Sheet(); rows = {}
    for i, mood in enumerate(MOODS):
        rows[mood] = _face(sh, .2 + .3 * (i % 3), .28 + .42 * (i // 3), .11, mood)
    plan, spec = sh.spec()
    distinct = len({tuple(v.values()) for v in rows.values()}) == len(MOODS)
    return spec, {"lesson": "MAN-05", "moods": rows, "all_distinct": distinct}


def speed_lines(kind="focus", n=48, seed=7):
    """MAN-06: radial focus lines with an empty centre, or parallel motion lines; all tapered."""
    if kind not in ("focus", "motion"):
        raise ValueError("kind must be focus or motion")
    rng = _random.Random(seed); sh = _Sheet(); taper = lambda t: 1 - t ** 1.4
    cx, cy, hole = .5, .5, .17
    if kind == "focus":
        for i in range(n):
            a = TAU * i / n + rng.uniform(-.03, .03)
            r0 = .72; r1 = hole + rng.uniform(.0, .12)
            sh.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
                    width=2 + 2.5 * rng.random(), pressure=1, angle=_nib((0, 0), (math.cos(a), math.sin(a))),
                    duration=.05, profile=taper)
        clear = hole
    else:
        for i in range(n // 2):
            y = .1 + .8 * i / (n // 2 - 1) + rng.uniform(-.006, .006)
            x0 = .02 + rng.uniform(0, .1); x1 = .55 + rng.uniform(0, .3)
            sh.line([(x0, y), (x1, y)], width=1.6 + 2 * rng.random(), pressure=1, angle=90, duration=.05,
                    profile=taper)
        sh.ellipse(.82, .5, .07, .07, width=3)
        clear = None
    plan, spec = sh.spec()
    return spec, {"lesson": "MAN-06", "kind": kind, "lines": len(spec["strokes"]), "clear_radius": clear}


def speech_balloons():
    """CAR-08: speech oval, shout burst and thought cloud, each tail pointing at its speaker's mouth."""
    sh = _Sheet(); out = []
    specs = (("speech", .27, .18, (.22, .42)), ("shout", .73, .2, (.8, .44)), ("thought", .52, .6, (.33, .84)))
    for kind, bx, by, mouth in specs:
        rx, ry = .17, .1
        if kind == "speech":
            sh.ellipse(bx, by, rx, ry, width=2.6)
        elif kind == "shout":
            pts = [(bx + (rx if i % 2 == 0 else rx * .7) * math.cos(TAU * i / 22),
                    by + (ry if i % 2 == 0 else ry * .7) * math.sin(TAU * i / 22)) for i in range(23)]
            for a, b in zip(pts, pts[1:]):
                sh.line(_straight(a, b, 2), width=2.6, angle=_nib(a, b))
        else:
            for i in range(9):
                a = TAU * i / 9
                sh.ellipse(bx + rx * .85 * math.cos(a), by + ry * .8 * math.sin(a), .045, .04, width=2.2)
        # tail from the balloon edge toward the mouth
        ang = math.atan2(mouth[1] - by, mouth[0] - bx)
        base = (bx + rx * .95 * math.cos(ang), by + ry * .95 * math.sin(ang))
        tip = (base[0] + (mouth[0] - base[0]) * .8, base[1] + (mouth[1] - base[1]) * .8)
        if kind == "thought":
            for k in range(1, 3):
                q = k / 3
                sh.dot(base[0] + (mouth[0] - base[0]) * q, base[1] + (mouth[1] - base[1]) * q, .012 / k + .004)
        else:
            nx, ny = -math.sin(ang) * .03, math.cos(ang) * .03
            sh.line([(base[0] + nx, base[1] + ny), tip, (base[0] - nx, base[1] - ny)], width=2.4)
        sh.ellipse(mouth[0], mouth[1] - .05, .06, .07, width=2.2, rgb=SOFT)           # the speaker's head
        sh.line([(mouth[0] - .02, mouth[1]), (mouth[0] + .02, mouth[1])], width=2.2, rgb=ACCENT)
        out.append({"kind": kind, "tail_to_mouth": round(math.dist(tip, mouth), 4),
                    "center_to_mouth": round(math.dist((bx, by), mouth), 4)})
    plan, spec = sh.spec()
    return spec, {"lesson": "CAR-08", "balloons": out,
                  "tails_point_at_speaker": all(b["tail_to_mouth"] < b["center_to_mouth"] for b in out)}


def girdle_pose(abduction_deg):
    """Front-view right shoulder for arm abduction 0..180 deg (FIG-14).

    Above 30 deg roughly one third of further elevation comes from the shoulder
    blade rotating, which lifts the shoulder crest; the clavicle follows it.
    """
    if not 0 <= abduction_deg <= 180:
        raise ValueError("abduction must be 0..180 degrees")
    scap = max(0., abduction_deg - 30) / 3
    sterno = (.5, .36)
    clav_len = .14
    clav_ang = math.radians(-6 - scap * .55)                 # clavicle tilts up as the blade rotates
    acromion = (sterno[0] + clav_len * math.cos(clav_ang), sterno[1] + clav_len * math.sin(clav_ang))
    arm = math.radians(90 - abduction_deg)                   # 0 deg hangs down
    elbow = (acromion[0] + .2 * math.sin(math.radians(abduction_deg)), acromion[1] + .2 * math.cos(math.radians(abduction_deg)))
    return {"sterno": sterno, "acromion": acromion, "elbow": elbow, "scapular_rotation_deg": round(scap, 2),
            "glenohumeral_deg": round(abduction_deg - scap, 2), "arm_dir": arm}


def shoulder_girdle():
    sh = _Sheet(); rows = []
    for k, ab in enumerate((0, 90, 170)):
        P = girdle_pose(ab); dx = -.3 + .3 * k
        mv = lambda p: (p[0] + dx - .05, p[1] + .1)
        sh.line(_straight(mv((.36, .36)), mv(P["sterno"]), 3), width=1.4, rgb=GUIDE)
        sh.line(_straight(mv(P["sterno"]), mv(P["acromion"])), width=2.6, angle=_nib(P["sterno"], P["acromion"]))
        sh.line(_straight(mv(P["acromion"]), mv(P["elbow"])), width=2.6, angle=_nib(P["acromion"], P["elbow"]))
        sh.dot(*mv(P["acromion"]), r=.01, rgb=ACCENT)
        sh.line([(mv(P["sterno"])[0] - .02, mv((0, .36))[1]), (mv(P["sterno"])[0] + .2, mv((0, .36))[1])],
                width=1, rgb=GUIDE)
        rows.append({"abduction": ab, "acromion_y": round(P["acromion"][1], 4),
                     "scapular_rotation_deg": P["scapular_rotation_deg"]})
    plan, spec = sh.spec()
    rises = rows[0]["acromion_y"] > rows[1]["acromion_y"] > rows[2]["acromion_y"]
    return spec, {"lesson": "FIG-14", "poses": rows, "shoulder_crest_rises": rises}


def annotation_path(kind="circle", center=(.5, .5), size=(.2, .07), frames=12, seed=3, rtl=True):
    """STY-04: hand-drawn circle or underline as frame-by-frame partial paths with small jitter."""
    if kind not in ("circle", "underline") or not 8 <= frames <= 15:
        raise ValueError("kind circle|underline, frames 8..15")
    rng = _random.Random(seed) if seed is not None else None
    jit = (lambda k: rng.uniform(-k, k)) if rng else (lambda k: 0.)
    cx, cy = center; rx, ry = size
    if kind == "circle":
        start = -2.2 if rtl else math.pi + .9               # starts upper right for Arabic
        sweep = -(TAU + .45) if rtl else TAU + .45          # closes past its start
        pts = []
        for i in range(61):
            q = i / 60; a = start + sweep * q
            j = 1 + jit(.012)
            pts.append((cx + rx * j * math.cos(a), cy + ry * j * math.sin(a) - .006 * q))
    else:
        x0, x1 = (cx + rx, cx - rx) if rtl else (cx - rx, cx + rx)
        pts = [(x0 + (x1 - x0) * i / 40, cy + ry + jit(.002) + .004 * math.sin(i / 6)) for i in range(41)]
    eased = [min_jerk(f / (frames - 1)) for f in range(frames)]
    cuts = [max(2, round(e * (len(pts) - 1)) + 1) for e in eased]
    return pts, cuts


def hand_annotation():
    sh = _Sheet()
    circ, cuts_c = annotation_path("circle", (.5, .33), (.24, .09))
    under, cuts_u = annotation_path("underline", (.5, .64), (.22, .02))
    sh.line(_straight((.34, .33), (.66, .33)), width=6, rgb=GUIDE, angle=90)       # the word stand-in
    sh.line(_straight((.33, .62), (.67, .62)), width=6, rgb=GUIDE, angle=90)
    sh.line(circ, width=3, rgb=ACCENT, pressure=.95, duration=.4)
    sh.line(under, width=3.2, rgb=ACCENT, pressure=.95, duration=.35, angle=90)
    # frame strip of the circle being drawn (small, bottom)
    for f, c in enumerate(cuts_c[::2]):
        part = [(.08 + .12 * f + (x - .5) * .22, .86 + (y - .33) * .22) for x, y in circ[:c]]
        sh.line(part, width=1.6, rgb=INK, duration=.05)
    plan, spec = sh.spec()
    clean, _ = annotation_path("circle", (.5, .33), (.24, .09), seed=None)
    jitter = max(math.dist(p, q) / .09 for p, q in zip(circ, clean))   # relative to the half height
    return spec, {"lesson": "STY-04", "frames": len(cuts_c), "underline_starts_right": under[0][0] > under[-1][0],
                  "circle_overshoot_rad": .45, "max_relative_jitter": round(jitter, 4)}


def boil_outline(points, seed, amount=.004):
    rng = _random.Random(seed)
    return [(x + rng.uniform(-amount, amount), y + rng.uniform(-amount, amount)) for x, y in points]


def line_boil(frames=3):
    """STY-05: the same outline redrawn with a fresh small jitter per drawing (on twos)."""
    sh = _Sheet(); base = _poly_ellipse(.5, .45, .2, .24, 36)
    devs = []
    for f in range(frames):
        b = boil_outline(base, 100 + f)
        devs.append(max(math.dist(p, q) for p, q in zip(base, b)))
        shift = (f - (frames - 1) / 2) * .0
        sh.line([(x + shift, y) for x, y in b], width=2.2, rgb=[INK, ACCENT, COOL][f % 3], pressure=.8)
    plan, spec = sh.spec()
    return spec, {"lesson": "STY-05", "drawings": frames, "fps_on_twos": 12,
                  "max_deviation": round(max(devs), 4), "frames_differ": len({tuple(map(tuple, boil_outline(base, 100 + f)[:3])) for f in range(frames)}) == frames}


SPRINGS = {"snappy": (26., .9), "default": (16., .8), "heavy": (10., 1.0), "playful": (14., .45)}


def spring(t, preset="default"):
    """Closed-form damped spring from 0 to 1 (pure function of time in seconds)."""
    if preset not in SPRINGS:
        raise ValueError("unknown spring preset")
    w, z = SPRINGS[preset]
    if t <= 0:
        return 0.
    if z >= 1:
        return 1 - (1 + w * t) * math.exp(-w * t)
    wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z / math.sqrt(1 - z * z) * math.sin(wd * t))


def pop_scale(q):
    """0.8 -> 1.05 -> 1.0 entrance over q in [0,1]."""
    q = min(1., max(0., q))
    return .8 + .25 * min_jerk(q / .6) if q < .6 else 1.05 - .05 * min_jerk((q - .6) / .4)


def spring_curves():
    sh = _Sheet(); stats = {}
    sh.line([(.08, .85), (.94, .85)], width=1.2, rgb=GUIDE); sh.line([(.08, .3), (.94, .3)], width=1, rgb=GUIDE)
    for name, rgb in zip(SPRINGS, (ACCENT, INK, SOFT, COOL)):
        vals = [spring(i / 60, name) for i in range(61)]
        sh.line([(.08 + .86 * i / 60, .85 - .55 * v) for i, v in enumerate(vals)], width=2.2, rgb=rgb, pressure=.9)
        t95 = next((i / 60 for i, v in enumerate(vals) if v >= .95), None)
        stats[name] = {"overshoot": round(max(vals) - 1, 4), "t95": t95}
    plan, spec = sh.spec()
    return spec, {"lesson": "STY-09", "springs": stats}


def warm_cool_light():
    """STY-02: night scene hatched cool, a warm lamp glow with its own radius."""
    sh = _Sheet(); lx, ly, R = .62, .4, .22
    inside_glow = lambda x, y: math.hypot(x - lx, y - ly) < R
    _hatch_inside(sh, lambda x, y: not inside_glow(x, y), lambda x, y: 1., 0, -.6, .022, 1.6, COOL, (0, 0, 1, 1))
    _hatch_inside(sh, lambda x, y: not inside_glow(x, y) and y > .7, lambda x, y: 1., 0, .5, .03, 1.6, COOL, (0, .7, 1, 1))
    for k, r in enumerate((.05, .1, .15)):
        sh.ellipse(lx, ly, r, r, width=1.4, rgb=WARM, pressure=.5 + .15 * (2 - k))
    # cone of light on the ground
    sh.line([(lx - .03, ly + .02), (lx - .16, .86)], width=1.6, rgb=WARM)
    sh.line([(lx + .03, ly + .02), (lx + .16, .86)], width=1.6, rgb=WARM)
    sh.line([(lx, .2), (lx, ly - .04)], width=2, rgb=INK)
    sh.ellipse(lx, ly, .03, .04, width=2.4, rgb=INK)
    plan, spec = sh.spec()
    return spec, {"lesson": "STY-02", "light": (lx, ly), "glow_radius": R}


def view_for_angle(facing_deg, camera_deg):
    """STY-07: which drawn view to show from the angle between facing and camera directions."""
    d = abs((facing_deg - camera_deg + 180) % 360 - 180)
    view = "front" if d <= 25 else "three-quarter" if d <= 70 else "side" if d <= 115 else "back"
    mirrored = ((facing_deg - camera_deg) % 360) > 180
    return {"view": view, "mirrored": mirrored and view not in ("front", "back"), "angle": round(d, 2)}


def view_angle():
    """Turnaround of a bean head with one signature (round glasses) in four views."""
    sh = _Sheet(); out = []
    for k, (yaw, name) in enumerate(((0, "front"), (45, "three-quarter"), (90, "side"), (180, "back"))):
        cx, cy, r = .14 + .24 * k, .45, .09
        sh.ellipse(cx, cy, r, r * 1.15, width=2.4)
        if yaw < 180:
            y = math.radians(yaw)
            for off in (-.45, .45):
                lam = y + off
                if math.cos(lam) > .05:
                    gx = cx + r * math.sin(lam)
                    sh.ellipse(gx, cy - .01, .026 * math.cos(lam) + .004, .024, width=2.2, rgb=ACCENT)
        else:
            sh.line([(cx - r * .9, cy - .015), (cx + r * .9, cy - .015)], width=2.2, rgb=ACCENT)   # glasses strap
        out.append({"yaw": yaw, "view": view_for_angle(yaw, 0)["view"], "expected": name})
    plan, spec = sh.spec()
    return spec, {"lesson": "STY-07", "views": out, "views_match": all(v["view"] == v["expected"] for v in out)}


def idle_schedule(characters=3, seconds=10., fps=24, period=3.2, seed=11):
    """STY-08: per-character blink frames (staggered, never frame 0) and a breathing bob."""
    if type(characters) is not int or not 1 <= characters <= 12:
        raise ValueError("characters must be 1..12")
    rng = _random.Random(seed); out = []
    total = int(seconds * fps)
    for c in range(characters):
        phase = period * (c + .5) / characters + rng.uniform(-.2, .2)
        frames, t = [], phase
        while t * fps < total:
            f = max(1, int(round(t * fps)))
            frames.append(f)
            t += period * rng.uniform(.8, 1.25)
        bob = [round(.006 * math.sin(TAU * (f / fps) / 3.6 + c), 5) for f in range(0, total, fps)]
        out.append({"blinks": frames, "breath_bob": bob})
    return out


def idle_schedule_sheet():
    sh = _Sheet(); rows = idle_schedule()
    for c, row in enumerate(rows):
        y = .3 + .2 * c
        sh.line([(.06, y), (.94, y)], width=1.2, rgb=GUIDE)
        for f in row["blinks"]:
            x = .06 + .88 * f / 240
            sh.line([(x, y - .04), (x, y + .04)], width=3, rgb=[ACCENT, INK, COOL][c])
    plan, spec = sh.spec()
    frames = [f for r in rows for f in r["blinks"]]
    return spec, {"lesson": "STY-08", "rows": rows, "no_frame_zero": 0 not in frames,
                  "no_shared_frames": len(frames) == len(set(frames))}


def staging_check(characters, walls, body_width):
    """STY-10: characters [{name,x,reach}] on a line, walls [x...]; clearances by calculation."""
    if body_width <= 0:
        raise ValueError("body_width must be positive")
    rows, ok = [], True
    xs = sorted(characters, key=lambda c: c["x"])
    for c in xs:
        reach = c.get("reach", 0.)
        wall = min((abs(c["x"] - w) - reach for w in walls), default=float("inf"))
        nb = min((abs(c["x"] - o["x"]) for o in xs if o is not c), default=float("inf"))
        good = wall >= body_width and nb >= 1.2 * body_width
        ok &= good
        rows.append({"name": c["name"], "wall_clearance": round(wall, 4), "neighbour": round(nb, 4), "ok": good})
    return {"ok": ok, "rows": rows}


def staging_sheet():
    sh = _Sheet(); bw = .1
    cast = [{"name": "A", "x": .3}, {"name": "B", "x": .43}, {"name": "C", "x": .58, "reach": .04}]
    walls = [.15, .8]
    res = staging_check(cast, walls, bw)
    for w in walls:
        sh.line(_straight((w, .2), (w, .8)), width=4, rgb=INK, angle=0)
    for c, r in zip(sorted(cast, key=lambda c: c["x"]), res["rows"]):
        sh.ellipse(c["x"], .38, .035, .04, width=2.4, rgb=INK if r["ok"] else ACCENT)
        sh.line(_straight((c["x"], .42), (c["x"], .62)), width=2.4, rgb=INK if r["ok"] else ACCENT)
    plan, spec = sh.spec()
    return spec, dict(lesson="STY-10", **res)


def value_map(image, levels=5):
    """VAL-09: quantize an approved local reference into equal-count value bands (1 = lightest)."""
    import numpy as np
    arr = np.asarray(image)
    if arr.ndim == 3:
        arr = arr[:, :, :3] @ np.array([.299, .587, .114])
    if arr.ndim != 2 or arr.size == 0 or not 2 <= levels <= 9:
        raise ValueError("image and 2..9 levels expected")
    edges = np.quantile(arr, np.linspace(0, 1, levels + 1)[1:-1])
    bands = levels - np.digitize(arr, edges)                    # 1 lightest .. levels darkest
    shades = np.linspace(245, 30, levels)
    out = shades[bands - 1].astype(np.uint8)
    share = [round(float((bands == k).mean()), 4) for k in range(1, levels + 1)]
    return np.stack([out] * 3, axis=2), {"lesson": "VAL-09", "levels": levels, "share": share}


def palette(image, count=5):
    """COL-04: deterministic k-means palette from an approved local reference, sorted dark to light."""
    import numpy as np
    arr = np.asarray(image)[:, :, :3].reshape(-1, 3).astype(float)
    if not 2 <= count <= 8 or len(arr) < count:
        raise ValueError("count must be 2..8")
    step = max(1, len(arr) // 20000); px = arr[::step]
    lum = px @ np.array([.299, .587, .114]); order = np.argsort(lum)
    centers = px[order[np.linspace(0, len(px) - 1, count).astype(int)]].copy()
    for _ in range(12):
        lab = np.argmin(((px[:, None, :] - centers[None]) ** 2).sum(2), axis=1)
        for k in range(count):
            if (lab == k).any():
                centers[k] = px[lab == k].mean(0)
    lab = np.argmin(((px[:, None, :] - centers[None]) ** 2).sum(2), axis=1)
    rows = sorted(({"rgb": [int(round(v)) for v in centers[k]], "share": round(float((lab == k).mean()), 4)}
                   for k in range(count)), key=lambda r: sum(r["rgb"]))
    return {"lesson": "COL-04", "swatches": [dict(r, hex="#%02x%02x%02x" % tuple(r["rgb"])) for r in rows]}

NATIVE = {
    "shaded-sphere": shaded_sphere, "hatched-sphere": hatched_sphere, "gradient-strip": gradient_strip,
    "form-primitives": form_primitives, "head-proportions": head_proportions, "head-turn": head_turn,
    "tapered-strokes": tapered_strokes, "contrapposto": contrapposto, "balance-line": balance_line,
    "foreshortened-limb": foreshortened_limb, "bouncing-ball": bouncing_ball, "spacing-chart": spacing_chart,
    "arc-path": arc_path, "cartoon-heads": cartoon_heads, "seeking-lines": seeking_lines,
    "expression-sheet": expression_sheet, "speed-lines": speed_lines, "speech-balloons": speech_balloons,
    "shoulder-girdle": shoulder_girdle, "hand-annotation": hand_annotation, "line-boil": line_boil,
    "spring-curves": spring_curves, "warm-cool-light": warm_cool_light, "view-angle": view_angle,
    "idle-schedule": idle_schedule_sheet, "staging-check": staging_sheet,
}

# Exercises served by earlier academy modules (kept, not duplicated).
EXISTING = {
    "value-scale": "pen exercise value-scale", "perspective-box": "pen exercise perspective-box",
    "eye": "pen lesson eye", "nose": "pen lesson nose", "hand": "pen lesson hand",
    "gesture": "pen exercise gesture", "figure": "pen lesson figure",
    "trace-upside-down": "academy observation_plan(image, upside_down=True) — needs an approved local reference",
    "silhouette-check": "book_exercises.silhouette_check(image)", "twins-check": "book_exercises.twins_check(pairs)",
    "value-map": "pen school analyze value-map <image>", "palette": "pen school analyze palette <image>",
}


def all_exercises():
    from .book_algorithms import ALGO_EXERCISES
    return {**NATIVE, **ALGO_EXERCISES}


def exercise(name):
    table = all_exercises()
    if name not in table:
        raise ValueError(f"unknown native book exercise: {name}")
    return table[name]()
