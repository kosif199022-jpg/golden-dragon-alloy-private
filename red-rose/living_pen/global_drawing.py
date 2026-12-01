"""Bounded geometry from installed global language profiles. No arbitrary code or silent fallback."""
import json
import math
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PROFILES = {
    "wenyan": ("global-language-lab", "Chinese-language parabola"),
    "lua": ("lua-lupa-2.6", "Lua 5.4 parabola"),
    "hsp": ("hsp-3.7", "Japanese HSP parabola"),
    "paper": ("vector-web-20261201", "Paper.js Bezier"),
}
WENYAN = """const w=require('@wenyan/core'), v=[];
w.execute('吾有一數。曰零。名之曰「甲」。為是十七遍。乘「甲」以「甲」。書之。加「甲」以一。昔之「甲」者。今其是矣。云云。',{outputHanzi:false,output:(...x)=>v.push(...x),logCallback:()=>{},errorCallback:e=>{throw Error(e)}});
console.log(JSON.stringify(v));"""
LUA = """import json
from lupa.lua54 import LuaRuntime
f=LuaRuntime().eval('function(i) return i*i end')
print(json.dumps([f(i) for i in range(17)]))
"""
HSP = '#runtime "hsp3cl"\nrepeat 17\nmes str(cnt*cnt)\nloop\nend\n'
PAPER = """const p=require('paper'); p.setup(new p.Size(100,100));
const a=new p.Path(); a.moveTo(new p.Point(10,80)); a.cubicCurveTo(new p.Point(20,10),new p.Point(80,10),new p.Point(90,80));
console.log(JSON.stringify(Array.from({length:17},(_,i)=>{const v=a.curves[0].getPointAtTime(i/16);return [v.x/100,v.y/100]})));"""

def root_default():
    return Path.home()/"dragon-tools"/"living-pen-lab"/"runtime-profiles"

def _one(root,name):
    matches=sorted(root.rglob(name))
    if len(matches)!=1: raise ValueError("expected one executable: "+name)
    return matches[0].resolve()

def _env():
    return {k:v for k,v in os.environ.items() if k.upper() in
            {"PATH","SYSTEMROOT","WINDIR","LANG","LC_ALL","TMP","TEMP","USERPROFILE","LOCALAPPDATA","APPDATA","HOME"}}

def _run(args,cwd):
    result=subprocess.run([str(x) for x in args],cwd=cwd,env=_env(),
                          capture_output=True,encoding="utf-8",errors="strict",
                          check=True,timeout=35)
    if len(result.stdout)>16384: raise ValueError("oversized output")
    return result.stdout

def normalize(worker, raw):
    if worker=="paper":
        if not isinstance(raw,list) or len(raw)!=17: raise ValueError("bad point count")
        expected=[]
        for i in range(17):
            t=i/16; u=1-t
            expected.append([(10*u**3+60*u*u*t+240*u*t*t+90*t**3)/100,
                             (80*u**3+30*u*u*t+30*u*t*t+80*t**3)/100])
        for p,q in zip(raw,expected):
            if not isinstance(p,list) or len(p)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x-y)>1e-8 for x,y in zip(p,q)):
                raise ValueError("Bezier validation failed")
        return raw
    if not isinstance(raw,list) or len(raw)!=17 or any(type(v) is not int or v!=i*i for i,v in enumerate(raw)):
        raise ValueError("parabola validation failed")
    return [[.1+.8*i/16,.1+.8*v/256] for i,v in enumerate(raw)]

def native(worker,root=None):
    if worker not in PROFILES: raise ValueError("unknown worker")
    root=Path(root or root_default()).resolve()/PROFILES[worker][0]
    if not root.is_dir(): raise FileNotFoundError(str(root))
    if worker in ("wenyan","paper"):
        exe=shutil.which("node")
        if not exe: raise FileNotFoundError("node")
        raw=json.loads(_run([exe,"-e",WENYAN if worker=="wenyan" else PAPER],root))
    elif worker=="lua":
        exe=root/"Scripts"/"python.exe"
        if not exe.is_file(): exe=root/"bin"/"python"
        if not exe.is_file(): raise FileNotFoundError("Lua profile interpreter")
        raw=json.loads(_run([exe,"-c",LUA],root))
    else:
        c=_one(root,"hspcmp.exe"); r=_one(root,"hsp3cl.exe")
        with tempfile.TemporaryDirectory(prefix="pen-hsp-") as t:
            p=Path(t); src=p/"curve.hsp"; out=p/"curve.ax"
            src.write_text(HSP,encoding="ascii")
            _run([c,"-i","-u","--compath="+str(c.parent/"common"),"-o"+str(out),src],p)
            raw=[int(x) for x in _run([r,out],p).splitlines() if x.strip()]
    points=normalize(worker,raw)
    return points,dict(worker=worker,profile=PROFILES[worker][0],points=len(points),fallback=False,
                       geometry_sha256=hashlib.sha256(json.dumps(points,separators=(",",":")).encode()).hexdigest())

def register(actions):
    p=actions.add_parser("global-draw",help="render verified bounded international geometry")
    p.add_argument("--worker",choices=tuple(PROFILES),required=True)
    p.add_argument("--profiles-root",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--approve-write",action="store_true")
    def handle(args):
        if not args.approve_write:
            print(json.dumps({"ok":False,"error":"--approve-write required"}));return 3
        try:
            if args.out.suffix.lower()!=".png" or args.out.exists(): raise ValueError("new PNG required")
            from .description_plan import compile_plan
            from .render import render_spec,png_bytes
            points,receipt=native(args.worker,args.profiles_root)
            spec=compile_plan(512,512,{},[dict(points=points,width=4,rgb=[133,32,62])])
            data=png_bytes(render_spec(spec))
            with args.out.open("xb") as f:f.write(data)
            print(json.dumps(dict(ok=True,sha256=hashlib.sha256(data).hexdigest(),**receipt)))
            return 0
        except (OSError,ValueError,ImportError,subprocess.SubprocessError) as e:
            print(json.dumps({"ok":False,"error":str(e)}));return 1
    p.set_defaults(ext_func=handle)
