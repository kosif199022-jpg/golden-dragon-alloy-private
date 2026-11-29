"""Academy lesson 01: original, parametric frontal eye drawing grammar.

Illustrative geometry, not anatomical reconstruction. Compiles to native
Stage 1 qalam strokes. All dimensions are normalized to eye width.
"""
import math

LESSON_STEPS = ("upper lid", "lower lid", "iris", "pupil", "fold", "lashes")


def eye_spec(step=6, gaze=0.0):
    if type(step) is not int or not 1 <= step <= 6:
        raise ValueError("step must be 1..6")
    if isinstance(gaze, (bool, str, bytes)) or not isinstance(gaze, (int, float)) or not math.isfinite(gaze) or abs(gaze) > .08:
        raise ValueError("gaze must be finite and within [-0.08,0.08]")
    size, cx, cy = 340, 256, 256
    rows = []
    time = 0.0

    def add(points, width, pressure, color, duration=1.0, angle=65):
        nonlocal time
        rows.append(dict(points=[[cx+size*x, cy+size*y] for x,y in points],
                         pressure=pressure, pigment=list(color), duration=duration,
                         start_time=time, nib=dict(width=width,angle=angle)))
        time += duration

    def lid(height, offset=0):
        return [(-.5+i/16, offset+height*math.sin(math.pi*i/16)) for i in range(17)]

    def circle(radius):
        p=[(gaze+radius*math.cos(2*math.pi*i/32),radius*math.sin(2*math.pi*i/32)) for i in range(32)]
        return p+[p[0]]

    ink=(46,33,29)
    taper=[.45+.55*math.sin(math.pi*i/16) for i in range(17)]
    add(lid(-.28), 5, taper, ink)
    if step >= 2:
        add(lid(.24), 3, taper, ink)
    if step >= 3:
        add(circle(.16), 3, .85, (85,65,48))
    if step >= 4:
        add(circle(.065), 5, 1.0, ink)
        # Original concentric hatching rather than a raster stamp.
        for radius in (.049,.033,.017):
            add(circle(radius), 7, 1.0, ink, .35)
    if step >= 5:
        add(lid(-.28,-.065)[2:-2], 2, .6, (120,87,73))
    if step >= 6:
        for i in (2,4,6,8,10,12,14):
            x=-.5+i/16
            y=-.28*math.sin(math.pi*i/16)
            add([(x,y),(x+x*.10,y-.045),(x+x*.20,y-.085)], 3,
                [1,.65,.12], ink, .25, 10)
    return dict(width=512,height=512,background=[250,245,233],supersample=4,strokes=rows)
