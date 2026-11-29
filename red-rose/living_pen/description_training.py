"""Original bilingual description-to-native-plan curriculum and render feedback.
No model training, external assets, executable generated code, or file writes.
"""
import math
import random
import numpy as np
from .description_plan import compile_plan
from .render import render_spec

COLORS={"red":([165,30,45],"أحمر"),"blue":([35,65,170],"أزرق"),
        "green":([32,125,75],"أخضر")}
SHAPES={"circle":"دائرة","square":"مربع","triangle":"مثلث"}


def _shape(kind, cx, cy, radius, color):
    if kind=="circle":
        pts=[[cx+radius*math.cos(i*math.tau/32),cy+radius*math.sin(i*math.tau/32)] for i in range(32)]
    elif kind=="square":
        pts=[[cx-radius,cy-radius],[cx+radius,cy-radius],[cx+radius,cy+radius],[cx-radius,cy+radius]]
    elif kind=="triangle":
        pts=[[cx,cy-radius],[cx+radius,cy+radius],[cx-radius,cy+radius]]
    else: raise ValueError("unknown shape")
    return {"points":pts+[pts[0]],"rgb":COLORS[color][0][:],"width":4,"pressure":1.0}


def examples(split="train", count=24):
    """Disjoint shape/position signatures by split; synthetic outlines only."""
    if split not in ("train","eval") or type(count) is not int or not 1<=count<=48:
        raise ValueError("invalid split or count")
    rng=random.Random(731 if split=="train" else 1931)
    shapes=list(SHAPES); colors=list(COLORS)
    # Different size bands prevent identical plans across splits.
    radius=.13 if split=="train" else .17
    for i in range(count):
        kind=rng.choice(shapes); color=rng.choice(colors)
        if i%2==0:
            rows=[_shape(kind,.5,.5,radius,color)]
            en=f"{color} {kind} outline in the center"
            ar=f"حدود {SHAPES[kind]} بلون {COLORS[color][1]} في المنتصف"
        else:
            second=rng.choice(shapes); c2=rng.choice(colors)
            rows=[_shape(kind,.5,.28,radius,color),_shape(second,.5,.72,radius,c2)]
            en=f"{color} {kind} outline above {c2} {second} outline"
            ar=f"حدود {SHAPES[kind]} بلون {COLORS[color][1]} فوق حدود {SHAPES[second]} بلون {COLORS[c2][1]}"
        yield {"id":f"{split}-{i:03d}","description_en":en,"description_ar":ar,
               "plan":{"width":256,"height":256,"anchors":{},"strokes":rows}}


def render_example(example):
    return render_spec(compile_plan(**example["plan"]))


def compare_render(target, candidate, background=(250,245,233)):
    """Pixel and foreground overlap metrics; not semantic/artistic similarity."""
    a=np.asarray(target); b=np.asarray(candidate)
    if a.shape!=b.shape or a.ndim!=3 or a.shape[2]!=3 or not a.size or a.dtype!=np.uint8 or b.dtype!=np.uint8:
        raise ValueError("expected matching uint8 RGB arrays")
    bg=np.asarray(background,dtype=np.int16)
    x=a.astype(np.int16); y=b.astype(np.int16)
    ma=np.max(np.abs(x-bg),axis=2)>24; mb=np.max(np.abs(y-bg),axis=2)>24
    union=int(np.count_nonzero(ma|mb)); intersection=int(np.count_nonzero(ma&mb))
    iou=intersection/union if union else 1.0
    # Foreground-weighted error avoids blank-background dominance.
    mae=float(np.abs(x-y)[ma|mb].mean()/255) if union else 0.0
    return {"foreground_iou":iou,"foreground_mae":mae,"score":iou*(1-mae)}


def review_attempts(target, plans):
    """Bounded candidate selection. Baseline stays on ties; never tunes code."""
    if not isinstance(plans,list) or not 1<=len(plans)<=8:
        raise ValueError("need 1..8 attempts")
    reports=[]
    for i,plan in enumerate(plans):
        try:
            metrics=compare_render(target,render_spec(compile_plan(**plan)))
            reports.append({"index":i,"valid":True,**metrics})
        except (ValueError,TypeError,KeyError) as e:
            reports.append({"index":i,"valid":False,"error":str(e)})
    valid=[r for r in reports if r["valid"]]
    best=max(valid,key=lambda r:r["score"]) if valid else None
    return {"attempts":reports,"best_index":best["index"] if best else None,
            "improved":bool(best and reports[0]["valid"] and best["score"]>reports[0]["score"])}
