"""Original elementary exercises; not reproductions of copyrighted courses."""
import math
from PIL import Image
from .description_plan import compile_plan
from .trace_school import trace_plan, measure_plan


def exercise_plan(topic):
    rows=[]
    def line(*points,width=2):
        rows.append(dict(points=[list(p) for p in points],width=width,pressure=.9))
    if topic=="box":
        # Parallel projection: three edge families and shared vertices.
        a=(.2,.38); b=(.58,.38); c=(.58,.76); d=(.2,.76)
        e=(.38,.22); f=(.76,.22); g=(.76,.60)
        line(a,b,c,d,a); line(a,e,f,b); line(f,g,c)
    elif topic=="gesture":
        # One invented pose: action line, shoulder/hip axes and limb chains.
        line((.46,.2),(.52,.37),(.48,.55),(.59,.8),width=4)
        line((.3,.34),(.52,.37),(.72,.42))
        line((.34,.57),(.48,.55),(.61,.51))
        line((.3,.34),(.2,.48),(.32,.61))
        line((.72,.42),(.79,.25),(.88,.29))
        line((.34,.57),(.31,.73),(.21,.88))
        line((.61,.51),(.71,.68),(.59,.8),(.73,.89))
    elif topic=="line-control":
        for i in range(7):
            y=.2+i*.1
            line((.18,y),(.82,y))
    else: raise ValueError("unknown training exercise")
    return dict(width=512,height=512,anchors={},strokes=rows)


def observation_plan(image, upside_down=False):
    if type(upside_down) is not bool: raise ValueError("upside_down must be boolean")
    if not isinstance(image,Image.Image): raise ValueError("expected local image")
    return trace_plan(image.transpose(Image.Transpose.ROTATE_180) if upside_down else image)


def exercise_spec(topic):
    return compile_plan(**exercise_plan(topic))


def measure_landmarks(width,height,points):
    """Measure explicitly supplied normalized landmarks, not infer them from pixels."""
    if any(type(x) is not int or not 2<=x<=2048 for x in (width,height)):
        raise ValueError("invalid canvas")
    if not isinstance(points,dict) or not 2<=len(points)<=64:
        raise ValueError("need 2..64 landmarks")
    from .description_plan import _number
    names=sorted(points)
    pixel={}
    for n in names:
        p=points[n]
        if not isinstance(p,(list,tuple)) or len(p)!=2: raise ValueError("invalid point")
        pixel[n]=[_number(p[0],0,1)*(width-1),_number(p[1],0,1)*(height-1)]
    distances=[]
    for i,a in enumerate(names):
        for b in names[i+1:]:
            dx=pixel[b][0]-pixel[a][0];dy=pixel[b][1]-pixel[a][1]
            distances.append(dict(a=a,b=b,distance_px=math.hypot(dx,dy),
                                  angle_deg=math.degrees(math.atan2(dy,dx)) if dx or dy else None))
    return dict(points_px=pixel,pairs=distances)
