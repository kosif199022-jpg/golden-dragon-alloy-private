"""Safe vector preview of a native pen plan. No SVG parsing or external resources."""
import math
from xml.etree.ElementTree import Element, SubElement, tostring
import numpy as np
from .description_plan import compile_plan
from .strokes import Stroke
from .tools import Qalam


def vector_preview(plan):
    """Export nib sweep polygons; raster antialiasing differs from native PNG."""
    spec=compile_plan(**plan)
    w,h=spec["width"],spec["height"]
    root=Element("svg",xmlns="http://www.w3.org/2000/svg",width=str(w),height=str(h),viewBox=f"0 0 {w} {h}")
    SubElement(root,"rect",width=str(w),height=str(h),fill="#faf5e9")
    total=0
    for i,row in enumerate(spec["strokes"]):
        fields=dict(row); nib=Qalam(**fields.pop("nib")); stroke=Stroke(**fields)
        n=max(2,math.ceil(stroke.length*2)+1)
        total+=n
        if total>200000: raise ValueError("SVG sweep budget exceeded")
        xy,_,_,pressure,_=stroke.at_distance(np.linspace(0,stroke.length,n))
        lo,hi=nib.endpoints(xy,pressure)
        group=SubElement(root,"g",id=f"stroke-{i:03d}",fill="#%02x%02x%02x"%tuple(stroke.pigment))
        for j in range(n-1):
            delta=xy[j+1]-xy[j]; axis=nib.axis
            if abs(delta[0]*axis[1]-delta[1]*axis[0])<1e-12 or pressure[j]+pressure[j+1]==0: continue
            quad=[lo[j],hi[j],hi[j+1],lo[j+1]]
            SubElement(group,"polygon",points=" ".join(f"{x:.4f},{y:.4f}" for x,y in quad))
    return tostring(root,encoding="unicode")
