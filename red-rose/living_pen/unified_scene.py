"""Versioned native scene candidate: persistent brush marks and articulated transforms.

Original implementation. CPU reference; no external provider or legacy Dragon.
"""
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import numpy as np
from .five_books.motion_bridge import CLIPS, motion_plan
from .story_painter import apply_mark
from .strokes import Stroke, number
from .global_media import MEDIA, pigment_field

def keys(obj, allowed, required=()):
    if not isinstance(obj, dict) or set(obj)-set(allowed) or not set(required)<=set(obj):
        raise ValueError("invalid scene fields")

def scalar(v, lo, hi):
    v=number(v,"scene value")
    if not lo<=v<=hi: raise ValueError("scene value outside bounds")
    return v

def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("invalid integer")
    return v

def pair(v,lo=-2048,hi=2048):
    if not isinstance(v,(list,tuple)) or len(v)!=2: raise ValueError("XY pair required")
    return np.array([scalar(x,lo,hi) for x in v])

def color(v):
    if not isinstance(v,(list,tuple)) or len(v)!=3: raise ValueError("RGB required")
    return tuple(integer(c,0,255) for c in v)

def ident(v):
    if not isinstance(v,str) or not 1<=len(v)<=64 or not all(c.isalnum() or c in "_-" for c in v):
        raise ValueError("invalid ID")
    return v

def rotate(p, angle):
    c,s=math.cos(angle),math.sin(angle)
    return p @ np.array([[c,s],[-s,c]])

class LivingPenScene:
    """A bounded scene with persistent object/stroke IDs; depth is painter order."""
    def __init__(self,spec):
        keys(spec,("version","width","height","fps","frames","seed","background","layers","rigs","rain","moon","camera","toon_finish"),("version","width","height","fps","frames","layers"))
        if type(spec["version"]) is not int or spec["version"]!=1: raise ValueError("scene version must be 1")
        self.w=integer(spec["width"],32,768); self.h=integer(spec["height"],32,768)
        self.fps=integer(spec["fps"],12,60); self.n=integer(spec["frames"],12,240)
        if not self.fps<=self.n<=30*self.fps: raise ValueError("duration must be 1..30 seconds")
        self.seed=integer(spec.get("seed",17),0,2**32-1)
        self.bg=color(spec.get("background",[18,31,56]))
        camera=spec.get("camera",[0,0])
        if isinstance(camera,dict):
            from .five_books.motion_bridge import camera_offset
            camera=camera_offset(camera)
        self.camera=pair(camera,-256,256)
        self.rain=integer(spec.get("rain",0),0,200)
        self.toon_finish=scalar(spec.get("toon_finish",0),0,1)
        self.moon=spec.get("moon")
        if self.moon is not None: self.moon=pair(self.moon,0,768)
        self.rigs={}
        rigs=spec.get("rigs",[])
        if not isinstance(rigs,list) or len(rigs)>4: raise ValueError("rig budget")
        for rig in rigs:
            keys(rig,("id","clip","origin","scale"),("id","clip","origin"))
            name=ident(rig["id"])
            if name in self.rigs or rig["clip"] not in CLIPS: raise ValueError("invalid rig")
            self.rigs[name]=(motion_plan(rig["clip"],self.n/self.fps,self.fps)["frames"],pair(rig["origin"]),scalar(rig.get("scale",.4),.05,2))
        self.layers=[]; seen=set(); total=0; work=0; layer_ids=set()
        layers=spec["layers"]
        if not isinstance(layers,list) or not 1<=len(layers)<=16: raise ValueError("layer budget")
        for layer in layers:
            keys(layer,("id","depth","strokes"),("id","strokes"))
            lid=ident(layer["id"])
            if lid in layer_ids: raise ValueError("duplicate layer ID")
            layer_ids.add(lid)
            rows=layer["strokes"]
            if not isinstance(rows,list) or not rows: raise ValueError("empty layer")
            parsed=[]
            for row in rows:
                keys(row,("id","points","color","radius","opacity","pressure","medium","travel","rig","joint","end_joint"),("id","points","color"))
                sid=ident(row["id"])
                if sid in seen: raise ValueError("duplicate stroke ID")
                seen.add(sid); total+=1
                if total>128: raise ValueError("stroke budget")
                pts=row["points"]
                if not isinstance(pts,list) or not 2<=len(pts)<=64: raise ValueError("point budget")
                pts=np.array([pair(p) for p in pts])
                length=float(np.linalg.norm(np.diff(pts,axis=0),axis=1).sum())
                work+=math.ceil(length)
                if length>1800 or work>10000: raise ValueError("stroke sampling budget")
                radius=scalar(row.get("radius",3),.5,16)
                pressure=scalar(row.get("pressure",1),.05,1)
                medium=row.get("medium","swept")
                if medium not in ("swept","toon") and medium not in MEDIA: raise ValueError("unknown medium")
                # Existing native geometry validates and smooths control points.
                stroke=Stroke(pts,pressure=pressure,pigment=color(row["color"]))
                xy,tan,_,_,_=stroke.at_distance(np.linspace(0,stroke.length,max(2,math.ceil(stroke.length/2)+1)))
                attachment=row.get("rig")
                if attachment is not None:
                    if attachment not in self.rigs: raise ValueError("unknown rig")
                    joints=self.rigs[attachment][0][0]["joints"]
                    if row.get("joint") not in joints or row.get("end_joint") not in joints: raise ValueError("unknown attachment joint")
                    if row["joint"]==row["end_joint"]: raise ValueError("degenerate bone")
                elif "joint" in row or "end_joint" in row: raise ValueError("joint needs rig")
                parsed.append((sid,pts,xy,tan,color(row["color"]),radius,scalar(row.get("opacity",.95),.01,1),pressure,medium,pair(row.get("travel",[0,0]),-512,512),attachment,row.get("joint"),row.get("end_joint")))
            self.layers.append((scalar(layer.get("depth",0),-100,100),lid,parsed))
        self.layers.sort(key=lambda x:x[:2])
        if self.n*self.w*self.h>90_000_000: raise ValueError("pixel-frame budget")
        pigment_count=sum(r[8]!="swept" for _,_,rows in self.layers for r in rows)
        if pigment_count*self.n*self.w*self.h>50_000_000: raise ValueError("pigment budget")
        rng=np.random.default_rng(self.seed)
        self.drops=rng.random((self.rain,3))

    def _transform(self,row,frame):
        sid,pts,xy,tan,col,r,alpha,pressure,medium,travel,rig,joint,end=row
        q=frame/(self.n-1); offset=(travel-self.camera)*q; angle=0.; scale=1.
        if rig is not None:
            poses,origin,scale=self.rigs[rig]; j=poses[frame]["joints"]
            a=np.asarray(j[joint][:2]); b=np.asarray(j[end][:2]); d=b-a
            angle=math.atan2(d[1],d[0]); offset=offset+origin+scale*a
        return rotate(xy*scale,angle)+offset,rotate(tan,angle),rotate(pts*scale,angle)+offset

    def render_frame(self,frame):
        integer(frame,0,self.n-1)
        canvas=np.empty((self.h,self.w,3),np.float32); canvas[:]=self.bg
        if self.moon is not None:
            yy,xx=np.ogrid[:self.h,:self.w]; d=np.hypot(xx-self.moon[0],yy-self.moon[1])
            glow=(.22*np.exp(-d*d/1800)+.78*np.clip(13-d,0,1))[...,None]
            canvas+=(np.array([239,228,198])-canvas)*glow
        marks=0
        for _,_,rows in self.layers:
            for row in rows:
                sid,_,_,_,col,r,alpha,pressure,medium,*_=row
                xy,tan,pts=self._transform(row,frame)
                if medium=="toon":
                    from PIL import Image, ImageDraw
                    from .toon_ink import ink_polygon
                    seed=int.from_bytes(hashlib.sha256(f"{self.seed}:{sid}".encode()).digest()[:4],"big")
                    polygon=ink_polygon(pts.tolist(),2*r*pressure,seed=seed)
                    mask=Image.new("L",(self.w,self.h),0)
                    ImageDraw.Draw(mask).polygon(polygon,fill=255)
                    canvas+=(np.asarray(col)-canvas)*(np.asarray(mask,dtype=np.float32)*alpha/255)[...,None]
                    marks+=len(xy)
                elif medium!="swept":
                    seed=int.from_bytes(hashlib.sha256(f"{self.seed}:{sid}".encode()).digest()[:4],"big")
                    field=pigment_field(Stroke(pts,pressure=pressure,pigment=col),self.w,self.h,medium,r,seed)
                    canvas+=(np.asarray(col)-canvas)*((1-np.exp(-field))*alpha)[...,None]
                    marks+=len(xy)
                else:
                    for (x,y),(tx,ty) in zip(xy,tan):
                        if 0<=x<self.w and 0<=y<self.h:
                            apply_mark(canvas,(x,y,tx*r*.55,ty*r*.55,max(.5,r*pressure),alpha,*col)); marks+=1
        for x,y,z in self.drops:
            px=(x*self.w-frame*(.5+z))%self.w; py=(y*self.h+frame*(3+5*z))%self.h
            apply_mark(canvas,(px,py,-1.5,4+3*z,.6,.18+.24*z,161,189,211))
        if self.toon_finish:
            from .toon_ink import old_cartoon_finish
            canvas=255*old_cartoon_finish(np.clip(canvas/255,0,1),frame=frame,seed=self.seed,strength=self.toon_finish)
        return np.rint(canvas).clip(0,255).astype(np.uint8),marks

    def metrics(self):
        drift=0.; foot=0.; ids=sum(len(rows) for _,_,rows in self.layers)
        for poses,_,scale in self.rigs.values():
            for i,p in enumerate(poses):
                j=p["joints"]
                for k,side in enumerate(("left","right")):
                    for a,b,length in (("hip","knee",148),("knee","ankle",100),("shoulder","elbow",98),("elbow","wrist",100)):
                        drift=max(drift,abs(float(np.linalg.norm(np.asarray(j[side+"_"+a])-j[side+"_"+b]))-length))
                    if i and p["contacts"][k] and poses[i-1]["contacts"][k]:
                        foot=max(foot,float(np.linalg.norm(np.asarray(j[side+"_ankle"])-poses[i-1]["joints"][side+"_ankle"]))*scale*self.fps)
        return dict(stroke_ids=ids,max_bone_drift=drift,planted_foot_speed_px_s=foot)

def load(path):
    p=Path(path)
    if p.stat().st_size>1_000_000: raise ValueError("scene file too large")
    return LivingPenScene(json.loads(p.read_text(encoding="utf-8-sig")))

def export(scene,output,approved=False,frame=0):
    if not approved: raise PermissionError("--approve-write required")
    out=Path(output).absolute()
    if out.exists() or out.is_symlink() or not out.parent.is_dir() or out.suffix.lower() not in (".png",".mp4"):
        raise ValueError("unused PNG or MP4 destination required")
    published=False
    try:
        with tempfile.TemporaryDirectory(prefix="living-pen-",dir=out.parent) as td:
            target=Path(td)/out.name
            count=1; marks=0; flicker=0.
            if out.suffix.lower()==".png":
                from PIL import Image
                rgb,marks=scene.render_frame(frame); Image.fromarray(rgb).save(target)
                with Image.open(target) as im: im.verify()
            else:
                if scene.w%2 or scene.h%2: raise ValueError("MP4 needs even dimensions")
                if not all(shutil.which(x) for x in ("ffmpeg","ffprobe")): raise ImportError("ffmpeg and ffprobe required")
                raw=Path(td)/"frames.rgb"; previous=None
                with raw.open("xb") as f:
                    for i in range(scene.n):
                        rgb,m=scene.render_frame(i); marks+=m; f.write(rgb.tobytes())
                        if previous is not None: flicker+=float(np.abs(rgb.astype(np.int16)-previous).mean())
                        previous=rgb.astype(np.int16)
                subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{scene.w}x{scene.h}","-framerate",str(scene.fps),"-i",str(raw),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",str(target)],check=True,timeout=180)
                meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries","stream=nb_read_frames,width,height","-of","json",str(target)],timeout=60))["streams"][0]
                count=int(meta["nb_read_frames"])
                if (count,meta["width"],meta["height"])!=(scene.n,scene.w,scene.h): raise ValueError("video QA mismatch")
                subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(target),"-f","null","-"],check=True,timeout=120)
            with out.open("xb") as dest:
                published=True
                with target.open("rb") as src: shutil.copyfileobj(src,dest)
        return dict(ok=True,mode="original-scene",output=str(out),frames=count,marks=marks,mean_frame_difference=flicker/max(1,count-1),**scene.metrics())
    except BaseException:
        if published: out.unlink(missing_ok=True)
        raise

def handle(args):
    try:
        if not args.approve_write: raise PermissionError("--approve-write required")
        result=export(load(args.spec),args.out,True,args.frame)
        print(json.dumps(result)); return 0
    except PermissionError as e: print(json.dumps(dict(ok=False,error=str(e)))); return 3
    except (ValueError,TypeError,OSError,ImportError,subprocess.SubprocessError) as e:
        print(json.dumps(dict(ok=False,error=str(e)))); return 1

def register(actions):
    p=actions.add_parser("scene",help="render versioned original scene with persistent strokes")
    p.add_argument("spec");p.add_argument("--out",required=True)
    p.add_argument("--frame",type=int,default=0);p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
