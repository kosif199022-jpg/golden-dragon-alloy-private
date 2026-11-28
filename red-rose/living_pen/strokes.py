"""Stage 1: deterministic 2D pen paths, not a fluid or anatomy solver."""
from dataclasses import dataclass
from math import atan2, cos, hypot, isfinite, pi, sin, sqrt


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    pressure: float = 1.0

    def __post_init__(self):
        if not all(isfinite(v) for v in (self.x, self.y, self.pressure)) or not 0 <= self.pressure <= 1:
            raise ValueError('finite coordinates and pressure in [0, 1] required')


def distance(a, b):
    return hypot(b.x - a.x, b.y - a.y)


@dataclass(frozen=True)
class Stroke:
    id: str
    points: tuple[Point, ...]

    def __post_init__(self):
        object.__setattr__(self, 'points', tuple(self.points))
        if not self.id or len(self.points) < 2:
            raise ValueError('stroke needs identity and two or more points')
        if not all(isinstance(p, Point) for p in self.points):
            raise TypeError('stroke points must be Point instances')
        if not isfinite(self.length) or self.length <= 0:
            raise ValueError('positive finite path length required')

    @property
    def length(self):
        return sum(distance(a, b) for a, b in zip(self.points, self.points[1:]))

    def prefix(self, fraction):
        if not isfinite(fraction) or not 0 <= fraction <= 1:
            raise ValueError('fraction outside [0, 1]')
        if fraction == 1:
            return self.points
        out = [self.points[0]]
        left = self.length * fraction
        for a, b in zip(self.points, self.points[1:]):
            if left <= 0:
                break
            d = distance(a, b)
            if d > left:
                t = left / d
                out.append(Point(a.x + t*(b.x-a.x), a.y + t*(b.y-a.y), a.pressure + t*(b.pressure-a.pressure)))
                break
            out.append(b)
            left -= d
        return tuple(out)


def minimum_jerk(t):
    if not isfinite(t) or not 0 <= t <= 1:
        raise ValueError('normalized time outside [0, 1]')
    return t**3 * (10 + t*(-15 + 6*t))


def qalam_width(direction, nib_angle, width, thickness, pressure=1.0):
    """Projected rectangular nib footprint; linear pressure is an approximation."""
    if not all(isfinite(v) for v in (direction,nib_angle,width,thickness,pressure)) or not 0 < thickness <= width or not 0 <= pressure <= 1:
        raise ValueError('invalid nib parameters')
    a = direction - nib_angle
    return pressure * (width*abs(sin(a)) + thickness*abs(cos(a)))


def loomis_guides(cx=200., brow=190., radius=90., segments=128):
    """Parametric front construction, not a finished anatomical portrait."""
    if not all(isfinite(v) for v in (cx,brow,radius)) or radius <= 0 or not isinstance(segments,int) or not 8 <= segments <= 4096:
        raise ValueError('invalid construction parameters')
    u = 2*radius/3
    w = radius*sqrt(5)/3
    circle = tuple(Point(cx+radius*cos(2*pi*i/segments),brow+radius*sin(2*pi*i/segments)) for i in range(segments+1))
    lines = [Stroke('cranium',circle),Stroke('axis',(Point(cx,brow-radius),Point(cx,brow+2*u)))]
    for name,y in [('hair',brow-u),('brow',brow),('nose',brow+u),('chin',brow+2*u)]:
        lines.append(Stroke(name,(Point(cx-w,y),Point(cx+w,y))))
    return tuple(lines)
