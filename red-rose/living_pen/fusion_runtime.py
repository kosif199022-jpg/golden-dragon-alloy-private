"""Native fusion: existing brush, motion and Japanese geometry in one bounded scene path.
Guide rasters are procedural input, not the final output. Every video frame is
painted by the existing swept-nib repaint engine. No external generative model.
"""
import json
import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

MODES=("reference-image","reference-video","stroke","media","japan-art","motion-plan","scene","native-scene")
FORMAT="living-pen/fusion-v1"

def scene_spec(spec):
    from .magic_ink import CLIPS
    if not isinstance(spec,dict) or set(spec)-{"schema","width","height","seconds","fps","clip","seed","rain"} or spec.get("schema")!=FORMAT:
        raise ValueError("invalid fusion scene schema")
    s=dict(width=360,height=640,seconds=3,fps=24,clip="sway",seed=17,rain=.5,**{})
    s.update({k:v for k,v in spec.items() if k!="schema"})
    w,h=s["width"],s["height"]
    if any(type(x) is not int or not 64<=x<=768 or x%2 for x in (w,h)) or w*h>400000:
        raise ValueError("scene dimensions must be even and bounded")
    if type(s["fps"]) is not int or not 12<=s["fps"]<=30 or type(s["seconds"]) not in (int,float) or not math.isfinite(s["seconds"]) or not 1<=s["seconds"]<=10:
        raise ValueError("invalid duration or fps")
    if s["clip"] not in CLIPS or type(s["seed"]) is not int or not 0<=s["seed"]<=2**32-1:
        raise ValueError("invalid clip or seed")
    if type(s["rain"]) not in (int,float) or not math.isfinite(s["rain"]) or not 0<=s["rain"]<=1:
        raise ValueError("invalid rain")
    return s

def guide_frames(spec):
    """Persistent rest-space ornament, rigged joints, spring braid and rain guides."""
    import numpy as np
    from PIL import Image,ImageDraw
    from .magic_ink import motion_plan
    from .japanese_art import art_plan
    from .attached_motion import warp
    s=scene_spec(spec);w,h=s["width"],s["height"]
    plan=motion_plan(s["clip"],s["seconds"],s["fps"])
    rng=random.Random(s["seed"])
    drops=[(rng.random(),rng.random(),rng.uniform(.12,.65),rng.uniform(.006,.024)) for _ in range(160)]
    motif=art_plan(0)["strokes"]
    # Design in normalized stage units, then map to pixel coordinates.
    scale=min(w/360,h/640)
    def pt(x,y):return (round(x*w/360),round(y*h/640))
    def line(draw,points,color,width=1):
        draw.line([pt(*p) for p in points],fill=color,width=max(1,round(width*scale)),joint="curve")
    def oval(draw,box,color):
        draw.ellipse((*pt(box[0],box[1]),*pt(box[2],box[3])),fill=color)
    def poly(draw,points,color):
        draw.polygon([pt(*p) for p in points],fill=color)
    # Fixed sky and sea palettes; no copied pixels, stable noise coordinates.
    bg=np.zeros((h,w,3),dtype=np.uint8)
    for yy in range(h):
        q=yy/max(1,h-1)
        c=np.interp(q,[0,.46,.52,.80,1],[8,28,22,29,24])
        bg[yy,:,:]=[c,c+8,c+23]
    for i,row in enumerate(plan["frames"]):
        t=i/s["fps"]; im=Image.fromarray(bg.copy());d=ImageDraw.Draw(im)
        for rad in range(54,8,-3):
            q=1-rad/56
            oval(d,(272-rad,104-rad,272+rad,104+rad),(int(16+26*q),int(30+32*q),int(52+42*q)))
        oval(d,(260,92,284,116),(220,230,225))
        for k in range(19):
            y=320+k*9.5; a=2+k*.11
            pts=[(x,y+a*math.sin(x*.055+t*1.8+k*.71)) for x in range(0,361,5)]
            line(d,pts,(33+k,55+k,74+k),1)
        for k in range(23):
            y=324+k*7.0;cx=272+7*math.sin(k*.92+t*1.1);r=4+k*.52
            line(d,[(cx-r,y),(cx+r,y)],(64+k,85+k,105+k),1)
        poly(d,[(0,505),(70,493),(157,502),(240,490),(360,501),(360,640),(0,640)],(30,34,43))
        oval(d,(104,557,252,580),(18,23,31))
        # Existing Magic Ink joints drive a deliberately stylized mannequin.
        j=row["joints"]
        def p(name):
            x,y,_=j[name];return (180+x*.70,258+y*.70)
        def limb(names,col,thick):
            line(d,[p(n) for n in names],col,thick)
        for side in ("left","right"):
            limb([side+"_hip",side+"_knee",side+"_ankle"],(66,52,61),16)
            ax,ay=p(side+"_ankle");oval(d,(ax-10,ay-3,ax+12,ay+8),(64,25,44))
        ls,rs=p("left_shoulder"),p("right_shoulder")
        px,py=p("pelvis");nx,ny=p("neck");hx,hy=p("head")
        sway=row["cloth"]*.40
        coat=[ls,rs,(px+22,py),(px+46+sway,py+111),(px-46+sway,py+111),(px-22,py)]
        poly(d,coat,(112,24,52))
        poly(d,[ls,(nx,ny+27),(px-8,py+108),(px-46+sway,py+111),(px-22,py)],(144,38,66))
        line(d,[(px-22,py),(px+22,py)],(81,21,42),6)
        for side in ("left","right"):
            limb([side+"_shoulder",side+"_elbow",side+"_wrist"],(111,28,54),16)
            x,y=p(side+"_wrist");oval(d,(x-5,y-7,x+5,y+7),(220,151,115))
        oval(d,(hx-26,hy-35,hx+26,hy+28),(63,33,31))
        oval(d,(hx-19,hy-25,hx+19,hy+24),(231,177,138))
        for dx in (-8,8):
            oval(d,(hx+dx-3,hy-3,hx+dx+3,hy+4),(50,34,32))
            oval(d,(hx+dx-2,hy-2,hx+dx,hy),(243,225,200))
        line(d,[(hx-5,hy+12),(hx,hy+14),(hx+5,hy+12)],(148,64,70),1.4)
        line(d,[(hx-21,hy-9),(hx-13,hy-28),(hx+2,hy-29),(hx+21,hy-12)],(85,42,32),7)
        # Spring secondary motion drives persistent braid beads.
        for k in range(12):
            y=hy+17+k*7;x=hx-19+row["braid"]*.36*(k/11)+2*math.sin(k*.7)
            oval(d,(x-6+k*.2,y-6,x+6-k*.2,y+6),(86+int(k*1.2),43,34))
        # Transfer the same native Japanese ornament strokes to a positive cage
        # attached to the coat, instead of rebuilding the motif each frame.
        cage=np.array([[px-12,py+26],[px+12,py+26],[px+14+sway*.2,py+53],[px-14+sway*.2,py+53]])
        for mark in motif:
            path=warp(mark["points"],[0,0,1,1],cage)
            line(d,path,tuple(mark["rgb"]),max(.7,mark["width"]*.32))
        # Stable particle identities with depth-dependent speed and length.
        for x,y,v,l in drops[:round(len(drops)*s["rain"])]:
            xx=((x+t*v*.13)%1)*360;yy=((y+t*v)%1)*640
            line(d,[(xx,yy),(xx+l*60,yy+l*640)],(92,111,133),.7)
        yield np.asarray(im,dtype=np.uint8)

def _read_json(path):
    with open(path,"rb") as f:data=f.read(2_000_001)
    if len(data)>2_000_000:raise ValueError("spec too large")
    return json.loads(data)

def _save(out,data,suffix):
    if out.suffix.lower()!=suffix:raise ValueError("expected "+suffix)
    with out.open("xb") as f:f.write(data)

def run(mode,source,output,*,approved=False):
    if not approved:raise PermissionError("--approve-write required")
    if mode not in MODES:raise ValueError("unknown fusion mode")
    src=Path(source);out=Path(output).absolute()
    if not src.is_file() or out.exists() or out.is_symlink() or not out.parent.is_dir():
        raise ValueError("local source and unused output required")
    if mode=="native-scene":
        from .unified_scene import load, export
        return dict(export(load(src),out,approved=True),fusion_mode=mode)
    if mode=="reference-video":
        from .video_repaint import repaint
        return dict(repaint(src,out,approved=True),fusion_mode=mode)
    if mode=="scene":
        from .video_repaint import repaint
        raw=_read_json(src);s=scene_spec(raw)
        if out.suffix.lower()!=".mp4":raise ValueError("MP4 required")
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):raise ImportError("FFmpeg and FFprobe required")
        with tempfile.TemporaryDirectory(prefix="pen-fusion-",dir=out.parent) as tmp:
            guide=Path(tmp)/"guide.mkv"
            cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24","-s",f'{s["width"]}x{s["height"]}',"-r",str(s["fps"]),"-i","pipe:0","-an","-c:v","ffv1","-pix_fmt","bgr0",str(guide)]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
            try:
                for frame in guide_frames(raw):p.stdin.write(frame.tobytes())
                p.stdin.close()
                if p.wait(timeout=120):raise ValueError("guide encoder failed")
            finally:
                if p.poll() is None:p.kill();p.wait()
                if p.stdin and not p.stdin.closed:p.stdin.close()
            result=repaint(guide,out,approved=True,seed=s["seed"])
        return dict(result,fusion_mode=mode,guide="native-magic-ink-rig",ornament="rest-space-cage",reference_motion=False)
    if mode=="motion-plan":
        from .magic_ink import motion_plan
        spec=_read_json(src)
        if not isinstance(spec,dict) or set(spec)-{"clip","seconds","fps"}:raise ValueError("invalid motion spec")
        data=json.dumps(motion_plan(**spec),allow_nan=False).encode()
        _save(out,data,".json")
        return dict(ok=True,fusion_mode=mode,output=str(out))
    from .render import render_spec,png_bytes
    if mode=="reference-image":
        from PIL import Image
        from .story_painter import paint_reference
        with Image.open(src) as im:img,marks,_=paint_reference(im)
    elif mode=="media":
        from .global_media import render_media
        img=render_media(_read_json(src));marks=[]
    elif mode=="japan-art":
        from .japanese_art import art_plan
        from .description_plan import compile_plan
        spec=_read_json(src)
        if not isinstance(spec,dict) or set(spec)-{"q"}:raise ValueError("invalid ornament spec")
        img=render_spec(compile_plan(**art_plan(**spec)));marks=[]
    else:img=render_spec(_read_json(src));marks=[]
    _save(out,png_bytes(img),".png")
    return dict(ok=True,fusion_mode=mode,output=str(out),width=img.shape[1],height=img.shape[0],total_marks=len(marks) if mode=="reference-image" else None)

def register(actions):
    def handle(args):
        try:
            print(json.dumps(run(args.mode,args.source,args.out,approved=args.approve_write),ensure_ascii=False));return 0
        except PermissionError as e:print(json.dumps(dict(ok=False,error=str(e))));return 3
        except (ValueError,TypeError,KeyError,OSError,ImportError,subprocess.SubprocessError) as e:
            print(json.dumps(dict(ok=False,error=str(e))));return 1
    p=actions.add_parser("fusion",help="Unified native still, motion and video workflow")
    p.add_argument("mode",choices=MODES);p.add_argument("source");p.add_argument("--out",required=True)
    p.add_argument("--approve-write",action="store_true");p.set_defaults(ext_func=handle)
