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
                 knee_l=(.51, .7), ankle_l=(.5, .9), toe_l=(.54, .92),
                 knee_r=(.72, .6), ankle_r=(.84, .72), toe_r=(.87, .7),
                 elbow_l=(.25, .26), hand_l=(.13, .24), elbow_r=(.74, .27), hand_r=(.86, .25),
                 support=(.5, .92))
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


NATIVE = {
    "shaded-sphere": shaded_sphere, "hatched-sphere": hatched_sphere, "gradient-strip": gradient_strip,
    "form-primitives": form_primitives, "head-proportions": head_proportions, "head-turn": head_turn,
    "tapered-strokes": tapered_strokes, "contrapposto": contrapposto, "balance-line": balance_line,
    "foreshortened-limb": foreshortened_limb, "bouncing-ball": bouncing_ball, "spacing-chart": spacing_chart,
    "arc-path": arc_path, "cartoon-heads": cartoon_heads, "seeking-lines": seeking_lines,
}

# Exercises served by earlier academy modules (kept, not duplicated).
EXISTING = {
    "value-scale": "pen exercise value-scale", "perspective-box": "pen exercise perspective-box",
    "eye": "pen lesson eye", "nose": "pen lesson nose", "hand": "pen lesson hand",
    "gesture": "pen exercise gesture", "figure": "pen lesson figure",
    "trace-upside-down": "academy observation_plan(image, upside_down=True) — needs an approved local reference",
    "silhouette-check": "book_exercises.silhouette_check(image)", "twins-check": "book_exercises.twins_check(pairs)",
}


def exercise(name):
    if name not in NATIVE:
        raise ValueError(f"unknown native book exercise: {name}")
    return NATIVE[name]()
