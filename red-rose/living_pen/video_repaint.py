"""Native Magic Ink video repaint: reference motion, five swept-nib passes.
No generation, external models, remote uploads or implicit installation.
"""
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from fractions import Fraction

MAX_SIDE = 1920
MAX_PIXELS = 1_200_000
MAX_FRAMES = 1800

def _dependencies():
    import numpy as np
    import cv2
    from numba import njit
    return np, cv2, njit

def _stroke_pass(canvas,target,filtered,gx,gy,order,radius,step,threshold):
    h,w=target.shape[:2]; nw=(w+step-1)//step; count=0
    for k in order:
        x=(k%nw)*step; y=(k//nw)*step
        delta=0.
        for c in range(3):
            delta+=abs(canvas[y,x,c]-filtered[y,x,c])
        if delta/3<threshold:
            continue
        strength=math.hypot(gx[y,x],gy[y,x])
        theta=math.atan2(gy[y,x],gx[y,x])+math.pi/2 if strength>.8 else .3
        half=radius*(.9 if strength<4 else .5 if strength<12 else .23) if radius>1 else .12
        dx=round(math.cos(theta)*half,5); dy=round(math.sin(theta)*half,5)
        r=radius if radius>1 else .55; opacity=1. if radius<=2 else .92
        x0=max(0,math.floor(x-abs(dx)-r-1)); x1=min(w,math.ceil(x+abs(dx)+r+2))
        y0=max(0,math.floor(y-abs(dy)-r-1)); y1=min(h,math.ceil(y+abs(dy)+r+2))
        denom=max(dx*dx+dy*dy,1e-12); ramp=max(.9,r*.65)
        for yy in range(y0,y1):
            for xx in range(x0,x1):
                q=min(1.,max(-1.,((xx-x)*dx+(yy-y)*dy)/denom))
                dist=math.hypot(xx-x-q*dx,yy-y-q*dy)
                alpha=min(1.,max(0.,(r+.5-dist)/ramp))**1.2*opacity
                if alpha<=0:
                    continue
                for c in range(3):
                    col=target[y,x,c] if radius==1 else round(filtered[y,x,c])
                    canvas[yy,xx,c]+=(col-canvas[yy,xx,c])*alpha
        count+=1
    return count

class VideoPainter:
    """Seeded order reused across frames; no original pixel layer is composited."""
    def __init__(self,width,height,seed=17):
        if not (2<=width<=MAX_SIDE and 2<=height<=MAX_SIDE and width*height<=MAX_PIXELS):
            raise ValueError("frame dimensions exceed local budget")
        from .story_painter import PASSES, BACKGROUND
        self.np,self.cv2,njit=_dependencies()
        self.passes=PASSES; self.background=BACKGROUND
        self.width,self.height=width,height
        rng=self.np.random.default_rng(seed)
        self.orders=[rng.permutation(((width+s-1)//s)*((height+s-1)//s)).astype(self.np.int32) for _,s,_ in PASSES]
        self.stroke=njit(cache=False,fastmath=True)(_stroke_pass)
    def paint(self,rgb,collect=False):
        np,cv2=self.np,self.cv2
        if rgb.shape!=(self.height,self.width,3) or rgb.dtype!=np.uint8:
            raise ValueError("expected fixed-size uint8 RGB")
        target=rgb.astype(np.float32); canvas=np.empty_like(target); canvas[:]=self.background
        marks=0; stages=[]
        for (radius,step,threshold),order in zip(self.passes,self.orders):
            filtered=cv2.GaussianBlur(target,(0,0),radius*.32)
            gy,gx=np.gradient(cv2.cvtColor(filtered,cv2.COLOR_RGB2GRAY))
            marks+=self.stroke(canvas,target,filtered,gx,gy,order,radius,step,threshold)
            if collect:
                stages.append(np.rint(canvas).clip(0,255).astype(np.uint8))
        return np.rint(canvas).clip(0,255).astype(np.uint8),marks,float(np.abs(canvas-target).mean()),stages

def _probe(path,count=False):
    cmd=["ffprobe","-v","error"]
    if count:
        cmd+=["-count_frames"]
    cmd+=["-show_streams","-show_format","-of","json",str(path)]
    return json.loads(subprocess.check_output(cmd,timeout=120))

def _run(cmd):
    subprocess.run(cmd,check=True,timeout=900)

def repaint(source,output,*,approved=False,seed=17):
    if not approved:
        raise PermissionError("--approve-write required")
    source=Path(source).resolve(); output=Path(output).absolute()
    if not source.is_file() or output.suffix.lower()!=".mp4" or output.exists() or output.is_symlink():
        raise ValueError("local source and unused .mp4 destination required")
    if not output.parent.is_dir():
        raise ValueError("output parent must exist")
    if not all(shutil.which(x) for x in ("ffmpeg","ffprobe")):
        raise ImportError("ffmpeg and ffprobe required")
    meta=_probe(source,True)
    stream=next(s for s in meta["streams"] if s["codec_type"]=="video")
    w,h=int(stream["width"]),int(stream["height"])
    fps=Fraction(stream["avg_frame_rate"]); expected=int(stream["nb_read_frames"])
    if not 1<=fps<=60 or not 1<=expected<=MAX_FRAMES or w%2 or h%2:
        raise ValueError("requires even dimensions, 1..60 FPS and 1..1800 frames")
    if Fraction(stream["r_frame_rate"])!=fps:
        raise ValueError("variable frame rate is not supported")
    painter=VideoPainter(w,h,seed); cv2=painter.cv2
    cap=cv2.VideoCapture(str(source))
    total=0; errors=[]; published=False
    try:
        if not cap.isOpened():
            raise ValueError("cannot decode source")
        with tempfile.TemporaryDirectory(prefix="pen-repaint-",dir=output.parent) as temp:
            silent=Path(temp)/"silent.mp4"; final=Path(temp)/"final.mp4"
            cmd=["ffmpeg","-v","error","-nostdin","-n","-f","rawvideo","-pix_fmt","rgb24","-s",f"{w}x{h}","-r",str(fps),"-i","pipe:0","-an","-c:v","libx264","-preset","fast","-crf","17","-pix_fmt","yuv420p",str(silent)]
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
            try:
                while True:
                    ok,bgr=cap.read()
                    if not ok:
                        break
                    if len(errors)>=expected:
                        raise ValueError("decoder exceeded expected frame count")
                    frame,n,error,_=painter.paint(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
                    proc.stdin.write(frame.tobytes()); total+=n; errors.append(error)
                proc.stdin.close()
                if proc.wait(timeout=120)!=0 or len(errors)!=expected:
                    raise ValueError("render or source frame count mismatch")
            finally:
                if proc.poll() is None:
                    proc.kill();proc.wait()
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            audio=any(s["codec_type"]=="audio" for s in meta["streams"])
            # Separate mux prevents -shortest from truncating the painted video.
            if audio:
                _run(["ffmpeg","-v","error","-nostdin","-n","-i",str(silent),"-i",str(source),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-af","apad","-t",f"{expected/float(fps):.9f}","-movflags","+faststart",str(final)])
            else:
                final=silent
            checked=_probe(final,True)
            v=next(s for s in checked["streams"] if s["codec_type"]=="video")
            if (int(v["nb_read_frames"]),int(v["width"]),int(v["height"]))!=(expected,w,h):
                raise ValueError("output frame or dimension mismatch")
            if audio and not any(s["codec_type"]=="audio" for s in checked["streams"]):
                raise ValueError("output audio missing")
            _run(["ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-"])
            with output.open("xb") as f:
                published=True
                with final.open("rb") as src:
                    shutil.copyfileobj(src,f)
    except BaseException:
        if published:
            output.unlink(missing_ok=True)
        raise
    finally:
        cap.release()
    return dict(ok=True,mode="reference-video-repaint",frames=expected,fps=str(fps),width=w,height=h,
                total_marks=int(total),mean_mae=sum(errors)/len(errors),audio=audio,output=str(output))

def handle(args):
    try:
        result=repaint(args.video,args.out,approved=args.approve_write,seed=args.seed)
        print(json.dumps(result));return 0
    except PermissionError as exc:
        print(json.dumps(dict(ok=False,error=str(exc))));return 3
    except (ValueError,OSError,ImportError,KeyError,StopIteration,ZeroDivisionError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(ok=False,error=str(exc))));return 1

def register(actions):
    p=actions.add_parser("video-repaint",help="Magic Ink: repaint a local reference video")
    p.add_argument("video");p.add_argument("--out",required=True)
    p.add_argument("--seed",type=int,default=17);p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
