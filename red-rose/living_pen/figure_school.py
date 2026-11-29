"""Original six-stage construction exercises, using native normalized strokes."""
import math
from .description_plan import compile_plan

TOPICS = ('figure', 'hand', 'two-point')
GUIDE = [139, 148, 154]
INK = [43, 32, 30]
ACCENT = [143, 81, 63]


def lesson_plan(topic, step=6):
    if topic not in TOPICS or type(step) is not int or not 1 <= step <= 6:
        raise ValueError('invalid academy lesson')
    groups = [[] for _ in range(6)]
    def line(stage, points, color=INK, width=2.5):
        groups[stage-1].append(dict(points=[list(p) for p in points],
                                    rgb=list(color), width=width, pressure=.85,
                                    angle=45, duration=.45))
    def oval(stage, cx, cy, rx, ry, color=GUIDE, width=1.4):
        pts = [(cx+rx*math.cos(i*math.tau/32), cy+ry*math.sin(i*math.tau/32)) for i in range(32)]
        line(stage, pts+[pts[0]], color, width)
    if topic == 'figure':
        # Stylized standing adult, 7.5 head units, not a universal anatomy rule.
        top, h = .08, .112
        line(1, [(.5,top),(.5,top+7.5*h)], GUIDE, 1.4)
        for k in (0,1,2,3,4,5,6,7.5):
            y=top+k*h
            line(1,[(.29,y),(.71,y)],GUIDE,1)
        oval(2,.5,top+h/2,.044,h/2,INK,2.4)
        line(2,[(.38,.23),(.5,.23),(.62,.23)],ACCENT)
        line(2,[(.415,.48),(.5,.49),(.585,.48)],ACCENT)
        line(3,[(.46,.19),(.38,.23),(.40,.34),(.43,.42),(.415,.48),(.5,.51),(.585,.48),(.57,.42),(.60,.34),(.62,.23),(.54,.19)],INK)
        for sign in (-1,1):
            def p(x,y): return (.5+sign*x,y)
            line(4,[p(.12,.23),p(.15,.36),p(.16,.49)],GUIDE,1.5)
            oval(4,*p(.15,.36),.017,.018)
            line(4,[p(.12,.23),p(.17,.28),p(.18,.37),p(.19,.49),p(.15,.54),p(.13,.49),p(.12,.37),p(.09,.30)],INK)
            line(5,[p(.085,.48),p(.07,.70),p(.08,.89)],GUIDE,1.5)
            oval(5,*p(.07,.70),.023,.023)
            line(5,[p(.085,.48),p(.13,.55),p(.105,.70),p(.11,.81),p(.10,.89),p(.15,.92),p(.035,.92),p(.03,.88),p(.035,.70),p(.025,.55),p(0,.51)],INK)
        line(6,[(.46,.134),(.54,.134)],GUIDE,1)
        line(6,[(.5,.10),(.5,.174)],GUIDE,1)
        line(6,[(.43,.36),(.47,.40),(.53,.40),(.57,.36)],ACCENT,1.5)
    elif topic == 'hand':
        line(1,[(.49,.88),(.49,.52),(.49,.16)],GUIDE,1.5)
        line(1,[(.34,.42),(.45,.37),(.57,.39),(.67,.45)],GUIDE,1.5)
        line(2,[(.39,.81),(.34,.60),(.35,.43),(.66,.43),(.68,.61),(.59,.81),(.39,.81)],GUIDE,1.5)
        fingers=[(.36,.43,.32,.18),(.45,.38,.44,.09),(.55,.40,.56,.13),(.64,.45,.68,.25)]
        for x,y,tx,ty in fingers:
            line(3,[(x,y),((x+tx)/2,(y+ty)/2),(tx,ty)],GUIDE,1.4)
            oval(3,(x+tx)/2,(y+ty)/2,.013,.013)
        line(3,[(.38,.66),(.25,.53),(.17,.43)],GUIDE,1.4)
        # Single continuous silhouette, with separated digits.
        line(4,[(.39,.88),(.39,.78),(.34,.68),(.26,.59),(.16,.49),(.15,.44),(.18,.41),(.22,.43),(.34,.52),(.32,.35),(.30,.20),(.32,.17),(.35,.18),(.38,.36),(.40,.38),(.41,.14),(.43,.09),(.46,.09),(.48,.14),(.49,.37),(.52,.38),(.53,.17),(.55,.13),(.58,.14),(.60,.18),(.59,.40),(.62,.42),(.65,.27),(.68,.25),(.71,.28),(.71,.34),(.68,.54),(.67,.64),(.60,.79),(.60,.88)],INK,3)
        for x,y,tx,ty in fingers:
            yy=ty+.065
            line(5,[(tx-.013,yy),(tx+.013,yy)],ACCENT,1.4)
        line(6,[(.35,.54),(.41,.59),(.43,.70)],ACCENT,1.6)
        line(6,[(.39,.49),(.47,.47),(.59,.53)],ACCENT,1.5)
        line(6,[(.43,.73),(.51,.68),(.61,.62)],ACCENT,1.5)
    else:
        # Two vanishing points on the same horizon; projective intersections.
        L,R=(.07,.30),(.93,.30)
        a,b=(.5,.46),(.5,.84)
        def lerp(p,q,t): return tuple(p[i]+t*(q[i]-p[i]) for i in range(2))
        def cross(p,q,r,s):
            x,y=q[0]-p[0],q[1]-p[1]; u,v=s[0]-r[0],s[1]-r[1]
            t=((r[0]-p[0])*v-(r[1]-p[1])*u)/(x*v-y*u)
            return (p[0]+t*x,p[1]+t*y)
        c,d=lerp(a,L,.47),lerp(b,L,.47)
        e,f=lerp(a,R,.42),lerp(b,R,.42)
        g,j=cross(c,R,e,L),cross(d,R,f,L)
        line(1,[L,R],GUIDE,1.3)
        line(2,[a,b],INK,3)
        for p in (a,b):
            line(3,[L,p],GUIDE,1.1)
            line(3,[p,R],GUIDE,1.1)
        for p,q in ((c,d),(d,b),(b,f),(f,e),(e,a),(a,c)):
            line(4,[p,q],INK,3)
        line(5,[c,g],INK,2.5)
        line(5,[g,e],INK,2.5)
        line(5,[d,j],GUIDE,1)
        line(5,[j,f],GUIDE,1)
        line(5,[g,j],GUIDE,1)
        for i in range(1,7):
            t=i/7
            line(6,[lerp(a,c,t),lerp(b,d,t)],ACCENT,1.3)
    return dict(width=512,height=512,anchors={},strokes=[s for g in groups[:step] for s in g])


def figure_spec(topic, step=6):
    return compile_plan(**lesson_plan(topic,step))
