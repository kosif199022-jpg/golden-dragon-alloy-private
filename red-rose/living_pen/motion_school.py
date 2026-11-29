"""Bounded turtle-like motion language, compiled to the native Living Pen.
Commands are data, never executed as Python or foreign source code.
Coordinates in pixels, +y down, positive turn clockwise.
"""
import math
from .description_plan import compile_plan, _number

ALIASES={"امشي":"move","لف":"turn","ارفع":"up","انزل":"down",
         "ضغط":"pressure","لون":"color","عرض":"width","سرعة":"speed"}


def motion_plan(commands,width=512,height=512,start=None):
    if any(type(v) is not int or not 2<=v<=2048 for v in (width,height)):
        raise ValueError("invalid canvas")
    if not isinstance(commands,list) or not 1<=len(commands)<=1024:
        raise ValueError("invalid command count")
    if start is None: start=((width-1)/2,(height-1)/2)
    if not isinstance(start,(list,tuple)) or len(start)!=2:
        raise ValueError("invalid starting point")
    x,y=_number(start[0],0,width-1),_number(start[1],0,height-1)
    heading=0.; down=True; pressure=1.; nib_width=3.; speed=120.; color=[25,20,18]
    rows=[]
    for command in commands:
        if not isinstance(command,list) or not command or not isinstance(command[0],str):
            raise ValueError("invalid command")
        op=ALIASES.get(command[0],command[0])
        args=command[1:]
        if op in ("up","down"):
            if args: raise ValueError("unexpected arguments")
            down=op=="down"
            continue
        if len(args)!=1: raise ValueError("expected one argument")
        v=args[0]
        if op=="turn": heading=(heading+_number(v,-3600,3600))%360
        elif op=="pressure": pressure=_number(v,0,1)
        elif op=="width": nib_width=_number(v,.01,100)
        elif op=="speed": speed=_number(v,1,2000)
        elif op=="color":
            if not isinstance(v,list) or len(v)!=3 or any(type(z) is not int or not 0<=z<=255 for z in v):
                raise ValueError("invalid RGB")
            color=v[:]
        elif op=="move":
            distance=_number(v,-4096,4096)
            if abs(distance)<1e-8: raise ValueError("zero movement")
            a=math.radians(heading)
            nx=x+distance*math.cos(a); ny=y+distance*math.sin(a)
            if not (-1e-9<=nx<=width-1+1e-9 and -1e-9<=ny<=height-1+1e-9):
                raise ValueError("movement outside canvas")
            nx=min(width-1,max(0.,nx)); ny=min(height-1,max(0.,ny))
            if down:
                duration=abs(distance)/speed
                if not .001<=duration<=60: raise ValueError("movement duration outside budget")
                rows.append({"points":[[x/(width-1),y/(height-1)],[nx/(width-1),ny/(height-1)]],
                             "pressure":pressure,"rgb":color[:],"width":nib_width,
                             "angle":(heading+90)%360,"duration":duration})
                if len(rows)>256: raise ValueError("stroke budget exceeded")
            x,y=nx,ny
        else: raise ValueError("unknown motion command")
    plan={"width":width,"height":height,"anchors":{},"strokes":rows}
    compile_plan(**plan)
    return plan
