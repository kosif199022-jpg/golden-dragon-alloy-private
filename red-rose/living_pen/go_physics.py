"""Offline, fixed native Go physics worker; independently validated Python oracle."""
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

SOURCE=Path(__file__).resolve().parent/"workers"/"physics.go"
FPS=24
FRAMES=120
COUNT=48

def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def reference():
    rows=[]
    cape=vel=0.
    dt=1/FPS
    for i in range(FRAMES):
        t=i*dt
        breath=smooth((t-.35)/.28)*(1-smooth((t-1.65)/.45))
        attack=smooth((t-1.4)/1.15)
        strike=smooth((t-2.65)/.32)
        recover=smooth((t-3.2)/1.1)
        target=-.32*math.sin(math.pi*attack)+.12*strike*(1-recover)
        for _ in range(4):
            h=dt/4
            vel+=(64*(target-cape)-13*vel)*h
            cape+=vel*h
        particles=[]
        for j in range(COUNT):
            age=(t+j/COUNT*.72)%.72
            angle=j*2.399963229728653
            strength=breath if j<36 else strike*(1-recover)
            particles.append(dict(x=-.1-3.6*age,y=.70*math.cos(angle)*age,
                z=2.4+(.35+.45*math.sin(angle))*age-1.25*age*age,
                radius=strength*(.035+.06*(1-age/.72))))
        rows.append(dict(frame=i,cape=cape,light=1600*breath+500*strike*(1-recover),particles=particles))
    return dict(fps=FPS,frames=rows)

def validate(value):
    expected=reference()
    def compare(a,b):
        if isinstance(b,dict):
            if not isinstance(a,dict) or set(a)!=set(b):raise ValueError("physics keys mismatch")
            for key in b:compare(a[key],b[key])
        elif isinstance(b,list):
            if not isinstance(a,list) or len(a)!=len(b):raise ValueError("physics length mismatch")
            for x,y in zip(a,b):compare(x,y)
        elif type(b) is int:
            if type(a) is not int or a!=b:raise ValueError("physics index mismatch")
        elif type(a) not in (float,int) or not math.isfinite(a) or abs(a-b)>1e-9:
            raise ValueError("physics sample outside reference tolerance")
    compare(value,expected)
    return value

def native(*,approved=False):
    if approved is not True:raise PermissionError("native Go execution requires approval")
    go=shutil.which("go")
    if not go:raise RuntimeError("Go compiler unavailable")
    go=str(Path(go).resolve())
    from .language_workers import _environment
    env=_environment()
    # Disable downloads, workspace resolution and user Go environment settings.
    env.update(GOTOOLCHAIN="local",GOPROXY="off",GOSUMDB="off",GOENV="off",
               GOWORK="off",GO111MODULE="off",CGO_ENABLED="0",GOFLAGS="")
    with tempfile.TemporaryDirectory(prefix="pen-go-") as tmp:
        root=Path(tmp)
        env["GOCACHE"]=str(root/"cache")
        env["GOPATH"]=str(root/"gopath")
        env["HOME"]=env["USERPROFILE"]=str(root)
        exe=root/("physics.exe" if os.name=="nt" else "physics")
        args=dict(cwd=root,env=env,check=True,capture_output=True)
        version=subprocess.run([go,"version"],timeout=20,**args).stdout.decode("utf-8").strip()
        subprocess.run([go,"build","-trimpath","-o",str(exe),str(SOURCE)],timeout=180,**args)
        raw=subprocess.run([str(exe)],timeout=10,**args).stdout
        if len(raw)>1_000_000:raise ValueError("physics output too large")
    return validate(json.loads(raw)),version
