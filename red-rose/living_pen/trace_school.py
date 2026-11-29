"""Trace a supplied local image into ordered contour points, then native strokes.
A training aid for line art, not photo reconstruction or automatic anatomy.
"""
import math
import numpy as np
from PIL import Image
from .description_plan import compile_plan


def trace_plan(image, threshold=128, spacing=4, max_paths=64):
    import cv2
    if type(threshold) is not int or not 0<=threshold<=255:
        raise ValueError("threshold must be 0..255")
    if type(spacing) is not int or not 2<=spacing<=32:
        raise ValueError("spacing must be 2..32")
    if type(max_paths) is not int or not 1<=max_paths<=128:
        raise ValueError("max_paths must be 1..128")
    if not isinstance(image, Image.Image):
        raise ValueError("expected PIL image")
    w,h=image.size
    if not 2<=w<=2048 or not 2<=h<=2048 or w*h>1_500_000:
        raise ValueError("image outside tracing budget")
    rgba=image.convert("RGBA")
    gray=np.array(Image.alpha_composite(Image.new("RGBA",rgba.size,"white"),rgba).convert("L"))
    mask=np.uint8(gray<=threshold)*255
    contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)
    ranked=sorted(contours,key=lambda c:(-cv2.arcLength(c,True),cv2.boundingRect(c),c.tobytes()))
    paths=[]
    for contour in ranked:
        if len(paths)>=max_paths: break
        if cv2.arcLength(contour,True)<max(12,spacing*3): continue
        p=contour.reshape(-1,2).astype(float)
        p=np.vstack([p,p[0]])
        d=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
        if d[-1]<=0: continue
        n=min(4095,max(4,math.ceil(d[-1]/spacing)))
        t=np.linspace(0,d[-1],n+1)
        xy=np.column_stack([np.interp(t,d,p[:,i]) for i in (0,1)])
        xy[-1]=xy[0]
        if np.any(np.linalg.norm(np.diff(xy,axis=0),axis=1)<1e-9): continue
        paths.append({"points":(xy/[w-1,h-1]).tolist(),"width":2,"pressure":.9,
                      "angle":45,"duration":float(min(60,max(.1,d[-1]/120)))})
    if not paths: raise ValueError("no traceable dark contours")
    return {"width":w,"height":h,"anchors":{},"strokes":paths}


def trace_spec(image, **kwargs):
    return compile_plan(**trace_plan(image,**kwargs))


def dotted_guide(plan):
    """An independent, transparent guide layer; never composited into final art."""
    from PIL import ImageDraw
    spec=compile_plan(**plan)
    guide=Image.new("RGBA",(spec["width"],spec["height"]))
    draw=ImageDraw.Draw(guide)
    for row in spec["strokes"]:
        for x,y in row["points"]:
            draw.ellipse((x-1,y-1,x+1,y+1),fill=(70,120,200,180))
    return guide


def measure_plan(plan):
    """Geometry and palette summary derived from supplied points, not inferred anatomy."""
    spec=compile_plan(**plan)
    pts=np.array([p for row in spec["strokes"] for p in row["points"]])
    spans=[sum(math.dist(a,b) for a,b in zip(row["points"],row["points"][1:])) for row in spec["strokes"]]
    return {"stroke_count":len(spans),"point_count":len(pts),"bounds_px":[*pts.min(axis=0).tolist(),*pts.max(axis=0).tolist()],
            "polyline_length_px":sum(spans),"palette":sorted(set(tuple(row["pigment"]) for row in spec["strokes"]))}


def examine(plan, rendered, tolerance=6):
    """Fraction of planned center points near dark output; not aesthetic approval."""
    if type(tolerance) is not int or not 0<=tolerance<=16: raise ValueError("invalid tolerance")
    spec=compile_plan(**plan)
    im=np.asarray(rendered)
    if im.shape!=(spec["height"],spec["width"],3): raise ValueError("wrong render size")
    dark=im.min(axis=2)<180
    hits=total=0
    for row in spec["strokes"]:
        for x,y in row["points"]:
            x,y=round(x),round(y)
            hits+=bool(dark[max(0,y-tolerance):y+tolerance+1,max(0,x-tolerance):x+tolerance+1].any())
            total+=1
    return {"point_coverage":hits/total,"point_count":total,"tolerance_px":tolerance}
