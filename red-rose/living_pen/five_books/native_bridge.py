"""Bridge V75's pixel-space plans to the original Living Pen Stroke/brush engine."""
import math
import numpy as np
from PIL import Image, ImageDraw
from ..strokes import Stroke
from ..story_painter import apply_mark


def _densify_polyline(p, step=1.5):
    """Resample each straight segment so the spline cannot bulge past a corner."""
    out=[p[0]]
    for a,b in zip(p[:-1],p[1:]):
        n=max(1,int(math.ceil(float(np.linalg.norm(b[:2]-a[:2]))/step)))
        t=np.linspace(0,1,n+1)[1:,None]
        out.extend(a+(b-a)*t)
    q=np.asarray(out,dtype=float)
    if len(q)>4096:q=q[np.r_[np.linspace(0,len(q)-1,4096).astype(int)]]
    return q


def render_native_plan(plan, *, max_stage=5, supersample=2):
    if not isinstance(plan,dict) or plan.get('schema')!='living-pen/plan-v2':
        raise ValueError('V75 plan schema required')
    w,h=plan['width'],plan['height']
    if any(type(v) is not int or not 32<=v<=768 for v in (w,h)):
        raise ValueError('native study dimensions must be 32..768')
    if type(max_stage) is not int or not 1<=max_stage<=5 or type(supersample) is not int or not 1<=supersample<=3:
        raise ValueError('invalid stage or supersampling')
    # Native soft brush already supplies subpixel coverage; original reference
    # renderer retains its supersampling option. This parameter is compatibility only.
    bg=np.asarray(plan['background'],dtype=float)
    if bg.shape!=(3,) or not np.isfinite(bg).all() or np.any((bg<0)|(bg>255)):
        raise ValueError('invalid background')
    canvas=np.empty((h,w,3),np.float32);canvas[:]=bg
    strokes=plan['strokes']
    if not isinstance(strokes,list) or len(strokes)>256:
        raise ValueError('study stroke budget exceeded')
    fills=plan.get('fills',[])
    if not isinstance(fills,list) or len(fills)>128:raise ValueError('fill budget')
    for fill in fills:
        if fill['stage']>max_stage:continue
        poly=np.asarray(fill['polygon'],dtype=float);rgba=np.asarray(fill['color'],dtype=float)
        if poly.ndim!=2 or poly.shape[1]!=2 or not 3<=len(poly)<=4096 or not np.isfinite(poly).all() or np.max(np.abs(poly))>4096 or rgba.shape!=(4,) or not np.isfinite(rgba).all() or np.any((rgba<0)|(rgba>255)):raise ValueError('invalid fill')
        mask=Image.new('L',(w,h));ImageDraw.Draw(mask).polygon([tuple(x) for x in poly],fill=int(rgba[3]))
        alpha=np.asarray(mask,dtype=np.float32)[...,None]/255
        canvas+=(rgba[:3]-canvas)*alpha
    total=0
    for row in strokes:
        if row['stage']>max_stage:continue
        p=np.asarray(row['points'],dtype=float)
        if p.ndim!=2 or p.shape[1]!=3 or not 2<=len(p)<=4096 or not np.isfinite(p).all() or np.max(np.abs(p[:,:2]))>4096:
            raise ValueError('invalid study points')
        # Remove duplicate consecutive points; preserve the closed seam profile.
        p=p[np.r_[True,np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)>1e-8]]
        if len(p)<2:continue
        if row.get('corners')=='sharp':p=_densify_polyline(p)
        pressure=np.clip(p[:,2]/1.5,.02,1)
        if np.array_equal(p[0,:2],p[-1,:2]):pressure[-1]=pressure[0]
        width=float(row['width']);rgba=np.asarray(row['color'],dtype=float)
        if not math.isfinite(width) or not 0<width<=64 or rgba.shape!=(4,) or not np.isfinite(rgba).all() or np.any((rgba<0)|(rgba>255)):
            raise ValueError('invalid study brush')
        from .shading_media_school import get_media_profile
        profile=get_media_profile(row['media'])
        color=bg if profile.name=='kneaded_eraser' else rgba[:3]
        opacity=(profile.lift_strength if profile.name=='kneaded_eraser' else max(.1,profile.base_opacity))*rgba[3]/255
        if opacity<=0:continue
        st=Stroke(p[:,:2],pressure=pressure,pigment=tuple(int(c) for c in color))
        n=max(2,math.ceil(st.length/max(.75,width*.32))+1);total+=n
        if total>200_000:raise ValueError('study mark budget exceeded')
        xy,tan,_,press,_=st.at_distance(np.linspace(0,st.length,n))
        for (x,y),(tx,ty),pr in zip(xy,tan,press):
            if not (0<=x<w and 0<=y<h):continue
            radius=max(.5,min(32,width*.75*pr*(1+.2*profile.wet_spread)))
            apply_mark(canvas,(x,y,tx*radius*.5,ty*radius*.5,radius,opacity,*color))
    return Image.fromarray(np.rint(canvas).clip(0,255).astype(np.uint8))


def practice_image(exercise):
    from .daily_practice_curriculum import (pressure_loop_exercise,blind_contour_exercise,
        complementary_swatch_palette,minimalist_line_budget)
    from .core_compat import compile_plan_compat
    drill=exercise['drill_type'];day=exercise['day']
    if drill in ('two_handed_mirror','negative_space_profile'):
        from .daily_practice_curriculum import two_handed_mirror_plan,negative_space_profile_plan
        return render_native_plan(two_handed_mirror_plan() if drill=='two_handed_mirror' else negative_space_profile_plan())
    if drill=='pressure_loop':return render_native_plan(pressure_loop_exercise())
    if drill=='blind_contour':return render_native_plan(blind_contour_exercise(seed=day))
    if drill=='complementary_swatch':
        sw=complementary_swatch_palette((180,50,40),steps=5)['swatches']
        # Original colour study template, not a completed still-life project.
        img=Image.new('RGB',(384,256),(248,246,240));draw=ImageDraw.Draw(img)
        for i,c in enumerate(sw):draw.rectangle((24+i*68,80,80+i*68,176),fill=tuple(c))
        return img
    if drill in ('progressive_abstraction','minimalist_line_budget'):
        # Same original leaf motif reduced by successive detail budgets.
        rows=[]
        for panel,count in enumerate((12,8,4,2) if drill=='progressive_abstraction' else (8,)):
            cx=48+panel*96 if drill=='progressive_abstraction' else 192
            cy=120;size=35 if drill=='progressive_abstraction' else 80
            contour=[[cx+size*math.sin(i*math.pi/16)*math.cos(i*math.pi/16),cy-size*math.cos(i*math.pi/16),.9] for i in range(33)]
            rows.append(dict(stage=4,width=2,color=[45,85,56,240],media='graphite_2b',points=contour))
            rows.append(dict(stage=4,width=2,color=[45,85,56,240],media='graphite_2b',points=[[cx,cy-size,.9],[cx,cy+size,.9]]))
            for k in range(count-2):
                q=(k+1)/(count-1);x=cx+(-1 if k%2 else 1)*size*.38*math.sin(math.pi*q);y=cy-size+2*size*q
                rows.append(dict(stage=4,width=1.5,color=[45,85,56,200],media='graphite_2b',points=[[cx,y,.8],[x,y-size*.18,.8]]))
        return render_native_plan(compile_plan_compat(width=384,height=256,strokes=rows,metadata={'drill':drill}))
    raise ValueError('Capstone requires a personal project; use JSON output or read-only exercise metadata.')
