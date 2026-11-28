"""Bounded academy coordinator. Deterministic roles, not independent LLM agents."""
import math
import numpy as np
from .construction_school import lesson_plan
from .academy import eye_spec
from .description_plan import compile_plan
from .trace_school import trace_plan,measure_plan,examine
from .reference_school import reference_palette,synthesize_ratios
from .render import render_spec


def _eye_plan(step):
    spec=eye_spec(step)
    w,h=spec["width"],spec["height"]
    rows=[]
    for s in spec["strokes"]:
        # Keep the exact pressure profile for rendering (compiler supports scalars only).
        rows.append({"points":[[x/(w-1),y/(h-1)] for x,y in s["points"]],
                     "pressure":float(sum(s["pressure"])/len(s["pressure"])) if isinstance(s["pressure"],list) else s["pressure"],
                     "rgb":s.get("pigment",[25,20,18]),"width":s["nib"]["width"],
                     "angle":s["nib"]["angle"],"duration":s["duration"]})
    return dict(width=w,height=h,anchors={},strokes=rows)


def run_academy(topic=None, step=6, teacher_plan=None, reference=None,
                ratios=None, trace=False):
    """Select an explicit source of geometry, attach independent reference evidence,
    and render/review through one coordinator. No implicit overlay of unrelated shapes.
    """
    if type(trace) is not bool: raise ValueError("trace must be boolean")
    if trace and reference is None: raise ValueError("trace requires reference")
    if sum([topic is not None,teacher_plan is not None,trace])!=1:
        raise ValueError("choose one geometry source: lesson, teacher plan or trace")
    if topic is not None:
        plan=_eye_plan(step) if topic=="eye" else lesson_plan(topic,step)
        source="construction"
    elif teacher_plan is not None:
        plan=teacher_plan
        source="teacher"
    else:
        plan=trace_plan(reference)
        source="trace"
    spec=compile_plan(**plan)
    measure=measure_plan(plan)
    evidence={"palette":reference_palette(reference) if reference is not None else None,
              "ratios":synthesize_ratios(ratios) if ratios is not None else None}
    # Preserve original eye rendering including pressure profiles. Its plan is a measurement proxy.
    if topic=="eye": spec=eye_spec(step)
    image=render_spec(spec)
    review=examine(plan,image)
    # This metric is dark-mark proximity only; it cannot certify pale or white strokes.
    review["status"]="review_required"
    review["limitation"]="dark point coverage is not artistic similarity"
    return {"image":image,"spec":spec,"report":{
        "teacher":{"geometry_source":source,"canvas_px":[spec["width"],spec["height"]],
                   "measurements":measure,"reference_evidence":evidence,
                   "reference_evidence_applied_to_geometry":False},
        "student":{"stroke_count":len(spec["strokes"]),"native_renderer":"qalam"},
        "examiner":review}}
