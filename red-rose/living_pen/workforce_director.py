"""Native workforce coordinator: validated geometry/motion -> fixed Blender shot.
Experimental, no registry promotion. No installation or arbitrary user code.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from . import language_workers as radial, nadesiko_worker as spiral
from .tonyu_motion_probe import native_motion

HERE=Path(__file__).resolve().parent

def collect(nadesiko_dir, tonyu_dir, *, approved=False, go_physics=False):
    if approved is not True:
        raise PermissionError("approved native execution required")
    result={"schema":"living-pen.workforce.v1","workers":{}}
    for name in ("ruby","javascript"):
        points,version,_=radial._execute(name,8 if name=="ruby" else 12)
        result[name]=points
        result["workers"][name]={"version":version,"native":True}
    points,version=spiral._native(32,nadesiko_dir)
    result["nadesiko"]=spiral._validate(points,32)
    result["workers"]["nadesiko"]={"version":version,"native":True}
    motion=native_motion(tonyu_dir,approve_execute=True)
    result["tonyu"]=motion["frames"]
    result["workers"]["tonyu"]={"commit":motion["compiler_commit"],"native":True}
    result["workers"]["python"]={"native":True}
    if go_physics:
        from .go_physics import native
        result["physics"],version=native(approved=True)
        result["workers"]["go"]={"version":version,"native":True}
    return result

def validate_bundle(data):
    from .tonyu_motion_probe import validate_motion
    if not isinstance(data,dict) or data.get("schema")!="living-pen.workforce.v1":
        raise ValueError("invalid workforce schema")
    for name,n in (("ruby",8),("javascript",12)):
        got=data[name]; expected=radial.native_points(n)
        if not isinstance(got,list) or len(got)!=len(expected):
            raise ValueError("invalid radial geometry")
        for p,q in zip(got,expected):
            if not isinstance(p,list) or len(p)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x-y)>1e-10 for x,y in zip(p,q)):
                raise ValueError("invalid radial point")
    spiral._validate(data["nadesiko"],32)
    validate_motion(data["tonyu"])
    if "physics" in data:
        from .go_physics import validate
        validate(data["physics"])
    return data

def run(out, nadesiko_dir, tonyu_dir, *, approved=False, paint=False, preview=False, go_physics=False):
    if approved is not True:
        raise PermissionError("--approve-write required")
    out=Path(out).absolute()
    receipt=out.with_suffix(".json")
    if out.suffix.lower()!=".mp4" or out.exists() or receipt.exists() or not out.parent.is_dir():
        raise ValueError("new MP4 and receipt required")
    blender=shutil.which("blender")
    if not blender or not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("Blender and FFmpeg required")
    bundle=validate_bundle(collect(nadesiko_dir,tonyu_dir,approved=True,go_physics=go_physics))
    version=subprocess.check_output([blender,"--version"],text=True,timeout=20).splitlines()[0]
    with tempfile.TemporaryDirectory(prefix="pen-workforce-",dir=out.parent) as temp:
        root=Path(temp)
        source=root/"workers.json"
        raw=json.dumps(bundle,sort_keys=True,allow_nan=False).encode()
        source.write_bytes(raw)
        guide=root/"guide.mp4"
        args=[blender,"-b","--factory-startup","--python-exit-code","1","--python",str(HERE/"workers"/"dragon_blender.py"),"--",str(source),str(root), "preview" if preview else "full"]
        subprocess.run(args,check=True,timeout=1800)
        fps=12 if preview else 24
        subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-framerate",str(fps),"-i",str(root/"frame%04d.png"),"-c:v","libx264","-pix_fmt","yuv420p","-crf","18",str(guide)],check=True,timeout=180)
        final=guide
        paint_result=None
        if paint:
            from .video_repaint import repaint
            final=root/"paint.mp4"
            paint_result=repaint(guide,final,approved=True)
        meta=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries","stream=nb_read_frames,width,height,avg_frame_rate:format=duration","-of","json",str(final)],timeout=120))
        v=meta["streams"][0]
        if int(v["nb_read_frames"])!=fps*5 or abs(float(meta["format"]["duration"])-5)>0.05:
            raise ValueError("frame count or duration mismatch")
        subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-"],check=True,timeout=120)
        data=final.read_bytes()
        result=dict(ok=True,workers=bundle["workers"],blender=version,frames=fps*5,fps=fps,width=v["width"],height=v["height"],seconds=5,sha256=hashlib.sha256(data).hexdigest(),bundle_sha256=hashlib.sha256(raw).hexdigest(),painted=paint,marks=paint_result["total_marks"] if paint_result else None,output=str(out),quality="procedural prototype; not studio qualification")
        with out.open("xb") as f:
            f.write(data)
        try:
            with receipt.open("x",encoding="utf-8") as f:
                json.dump(result,f,indent=2)
        except BaseException:
            out.unlink()
            raise
    return result

def register(actions):
    p=actions.add_parser("workforce-dragon",help="experimental native workforce 3D benchmark")
    p.add_argument("--nadesiko-dir",required=True)
    p.add_argument("--tonyu-dir",required=True)
    p.add_argument("--out",required=True)
    p.add_argument("--go-physics",action="store_true",help="require native Go dynamics and detailed materials")
    p.add_argument("--paint",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--approve-write",action="store_true")
    def handle(args):
        try:
            print(json.dumps(run(args.out,args.nadesiko_dir,args.tonyu_dir,approved=args.approve_write,paint=args.paint,preview=args.preview,go_physics=args.go_physics)))
            return 0
        except PermissionError as e:
            print(json.dumps({"ok":False,"error":str(e)}))
            return 3
        except (OSError,ValueError,RuntimeError,KeyError,ImportError,subprocess.SubprocessError) as e:
            print(json.dumps({"ok":False,"error":str(e)}))
            return 1
    p.set_defaults(ext_func=handle)
