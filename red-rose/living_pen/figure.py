"""Experimental articulated figure; rigid local strokes, not anatomical simulation."""
from dataclasses import dataclass
from math import cos, sin, pi, isfinite
from .strokes import Point, Stroke, minimum_jerk, loomis_guides

@dataclass(frozen=True)
class Joint:
    name: str
    parent: str | None
    x: float
    y: float

@dataclass(frozen=True)
class Mark:
    joint: str
    stroke: Stroke

JOINTS = (
    Joint("root", None, 200, 230),
    Joint("head", "root", 0, -105),
    Joint("left_arm", "root", -38, -64),
    Joint("left_forearm", "left_arm", 0, 52),
    Joint("right_arm", "root", 38, -64),
    Joint("right_forearm", "right_arm", 0, 52),
    Joint("left_leg", "root", -20, 32),
    Joint("left_shin", "left_leg", 0, 65),
    Joint("right_leg", "root", 20, 32),
    Joint("right_shin", "right_leg", 0, 65),
)

def line(name, coords):
    return Stroke(name, tuple(Point(x,y) for x,y in coords))

def oval(name, x, y, rx, ry, n=48):
    return line(name, [(x+rx*cos(2*pi*i/n), y+ry*sin(2*pi*i/n)) for i in range(n+1)])

def figure():
    marks = [
        Mark("root", oval("torso",0,-15,38,65)),
        Mark("head", oval("head",0,-20,36,43)),
        Mark("head", oval("eye.left",-13,-23,6,9)),
        Mark("head", oval("eye.right",13,-23,6,9)),
        Mark("head", line("mouth",[(-11,-1),(0,4),(11,-1)])),
    ]
    for side in ("left","right"):
        sign = -1 if side == "left" else 1
        marks += [
            Mark(side+"_arm",oval(side+".upper_arm",0,26,11,28)),
            Mark(side+"_forearm",oval(side+".forearm",0,24,9,26)),
            Mark(side+"_forearm",oval(side+".hand",0,53,12,14)),
            Mark(side+"_leg",oval(side+".thigh",0,32,14,34)),
            Mark(side+"_shin",oval(side+".shin",0,30,10,32)),
            Mark(side+"_shin",oval(side+".foot",sign*7,65,18,9)),
        ]
    return tuple(marks)

def pose(t):
    if not isfinite(t) or not 0 <= t <= 1:
        raise ValueError("normalized time required")
    envelope = minimum_jerk(min(1,4*t,4*(1-t)))
    return {
        "root": .025*sin(2*pi*t),
        "head": .09*sin(2*pi*t),
        "left_arm": .17,
        "right_arm": -1.25*envelope,
        "right_forearm": -envelope*(.9+.35*sin(8*pi*t)),
        "left_leg": .08*sin(2*pi*t),
        "right_leg": -.08*sin(2*pi*t),
    }

def transforms(angles):
    known={j.name for j in JOINTS}
    if set(angles)-known or not all(isfinite(x) for x in angles.values()):
        raise ValueError("unknown joint or nonfinite angle")
    result={}
    for j in JOINTS:
        px,py,pa=result[j.parent] if j.parent else (0.,0.,0.)
        result[j.name]=(px+cos(pa)*j.x-sin(pa)*j.y,
                        py+sin(pa)*j.x+cos(pa)*j.y,
                        pa+angles.get(j.name,0.))
    return result

def frame(marks, t):
    angles=transforms(pose(t))
    output=[]
    ids=set()
    for mark in marks:
        if mark.stroke.id in ids:
            raise ValueError("duplicate mark identity")
        ids.add(mark.stroke.id)
        x,y,a=angles[mark.joint]
        c,s=cos(a),sin(a)
        points=tuple(Point(x+c*p.x-s*p.y,y+s*p.x+c*p.y,p.pressure)
                     for p in mark.stroke.points)
        output.append(Stroke(mark.stroke.id,points))
    return tuple(output)

def svg(strokes, fraction=1., nib_angles=None):
    if not isfinite(fraction) or not 0<=fraction<=1:
        raise ValueError("fraction outside [0,1]")
    from html import escape
    from math import atan2
    from .strokes import qalam_width
    budget=sum(s.length for s in strokes)*fraction
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 500">','<rect width="400" height="500" fill="#faf6ef"/>']
    for stroke in strokes:
        if budget<=0: break
        points=stroke.prefix(min(1.,budget/stroke.length))
        budget-=stroke.length
        parts.append('<g id="'+escape(stroke.id,quote=True)+'">')
        for p,q in zip(points,points[1:]):
            w=qalam_width(atan2(q.y-p.y,q.x-p.x), (nib_angles or {}).get(stroke.id,pi/4),3.,.7,(p.pressure+q.pressure)/2)
            if w>0:
                parts.append(f'<line x1="{p.x:.5f}" y1="{p.y:.5f}" x2="{q.x:.5f}" y2="{q.y:.5f}" stroke="#30231c" stroke-width="{w:.5f}" stroke-linecap="round"/>')
        parts.append('</g>')
    return ''.join(parts)+'</svg>'


def render_frame(marks, t, fraction=1.):
    """Rotate each deposited nib footprint with its joint; preserve ink widths."""
    marks=tuple(marks)
    tr=transforms(pose(t))
    angles={m.stroke.id:pi/4+tr[m.joint][2] for m in marks}
    return svg(frame(marks,t),fraction,angles)
