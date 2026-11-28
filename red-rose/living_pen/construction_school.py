"""Illustrative construction lessons sharing the teacher's coordinate language."""
import math
from .description_plan import compile_plan

TOPICS=("nose","mouth","ear","face")


def lesson_plan(topic, step=6):
    if topic not in TOPICS or type(step) is not int or not 1<=step<=6:
        raise ValueError("invalid construction lesson")
    rows=[]
    def line(points, width=3, rgb=(46,33,29)):
        rows.append(dict(points=points,width=width,rgb=list(rgb),pressure=.9))
    def arc(cx,cy,rx,ry,a,b):
        return [[cx+rx*math.cos(a+(b-a)*i/24),cy+ry*math.sin(a+(b-a)*i/24)] for i in range(25)]
    def nose(cx,cy,s):
        line([[cx-.08*s,cy-.22*s],[cx-.055*s,cy-.08*s],[cx-.11*s,cy+.03*s]])
        line([[cx+.07*s,cy-.16*s],[cx+.045*s,cy-.05*s],[cx+.1*s,cy+.03*s]])
        line([[cx-.12*s,cy+.04*s],[cx-.08*s,cy+.065*s],[cx,cy+.075*s],[cx+.08*s,cy+.065*s],[cx+.12*s,cy+.04*s]])
    def mouth(cx,cy,s):
        line([[cx-.24*s,cy],[cx-.08*s,cy-.09*s],[cx,cy-.055*s],[cx+.08*s,cy-.09*s],[cx+.24*s,cy]])
        line([[cx-.24*s,cy],[cx,cy+.025*s],[cx+.24*s,cy]],2)
        line([[cx-.24*s,cy],[cx-.1*s,cy+.095*s],[cx+.1*s,cy+.095*s],[cx+.24*s,cy]])
    def ear(cx,cy,s):
        line(arc(cx,cy,.14*s,.24*s,-math.pi/2,3*math.pi/2))
        line(arc(cx,cy,.085*s,.16*s,-2.0,2.3),2)
        line([[cx-.02*s,cy-.07*s],[cx+.035*s,cy],[cx-.02*s,cy+.07*s]],2)
    def eye(cx,cy,s):
        line([[cx-.12*s,cy],[cx,cy-.065*s],[cx+.12*s,cy]])
        line([[cx-.12*s,cy],[cx,cy+.045*s],[cx+.12*s,cy]],2)
        line(arc(cx,cy,.04*s,.04*s,0,2*math.pi),2)
    if topic=="nose": nose(.5,.5,1.5)
    elif topic=="mouth": mouth(.5,.5,1.3)
    elif topic=="ear": ear(.5,.5,1.4)
    else:
        line(arc(.5,.49,.32,.42,0,2*math.pi))
        eye(.36,.40,.85)
        eye(.64,.40,.85)
        nose(.5,.53,.65)
        mouth(.5,.68,.60)
        ear(.16,.48,.45)
        ear(.84,.48,.45)
    # Preserve ordered prefixes, allowing multiple strokes per stage.
    count=max(1,math.ceil(len(rows)*step/6))
    return dict(width=512,height=512,anchors={},strokes=rows[:count])


def construction_spec(topic,step=6):
    return compile_plan(**lesson_plan(topic,step))
