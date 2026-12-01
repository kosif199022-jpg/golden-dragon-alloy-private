"""Fixed C/C++ Bezier geometry via Zig and WebAssembly; no user code or fallback."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from .language_workers import _environment

SOURCE = """#ifdef __cplusplus
extern "C"
#endif
int curve(int a,int b,int c,int d,int i,int n){
    int u=n-i;
    return a*u*u*u+3*b*u*u*i+3*c*u*i*i+d*i*i*i;
}
"""
JS = """const fs=require('fs');
(async()=>{const {instance}=await WebAssembly.instantiate(fs.readFileSync(process.argv[1]));
const n=Number(process.argv[2]), f=instance.exports.curve;
const p=Array.from({length:n+1},(_,i)=>[f(1,2,8,9,i,n),f(8,0,0,8,i,n)]);
console.log(JSON.stringify(p));})().catch(e=>{console.error(e);process.exitCode=1;});
"""

def reference(n):
    return [[a*(n-i)**3+3*b*(n-i)**2*i+3*c*(n-i)*i*i+d*i**3
             for a,b,c,d in ((1,2,8,9),(8,0,0,8))]
            for i in range(n+1)]

def validate(points,n):
    expected=reference(n)
    if (not isinstance(points,list) or len(points)!=len(expected)
        or any(not isinstance(p,list) or len(p)!=2 or
               any(type(x) is not int for x in p) or p!=q
               for p,q in zip(points,expected))):
        raise ValueError("compiled geometry mismatch")
    return [[x/(10*n**3) for x in p] for p in points]

def native(worker="c",steps=32):
    if worker not in ("c","cpp") or type(steps) is not int or not 8<=steps<=64:
        raise ValueError("choose c/cpp and 8..64 steps")
    zig,node=(shutil.which(x) for x in ("zig","node"))
    if not zig or not node:
        raise FileNotFoundError("Zig and Node.js required")
    zig,node=(str(Path(x).resolve()) for x in (zig,node))
    with tempfile.TemporaryDirectory(prefix="pen-curve-") as t:
        root=Path(t)
        src=root/("curve.c" if worker=="c" else "curve.cpp")
        out=root/"curve.wasm"
        src.write_text(SOURCE,encoding="utf-8")
        kw=dict(cwd=t,env=dict(_environment(),ZIG_GLOBAL_CACHE_DIR=str(root/'global-cache'),ZIG_LOCAL_CACHE_DIR=str(root/'local-cache')),capture_output=True,text=True,
                encoding="utf-8",check=True)
        version=subprocess.run([zig,"version"],timeout=15,**kw).stdout.strip()
        subprocess.run([zig,"cc" if worker=="c" else "c++","-target",
                        "wasm32-freestanding","-O2","-nostdlib","-Wl,--no-entry",
                        "-Wl,--export=curve",str(src),"-o",str(out)],timeout=120,**kw)
        digest=hashlib.sha256(out.read_bytes()).hexdigest()
        raw=subprocess.run([node,"-e",JS,str(out),str(steps)],timeout=20,**kw).stdout
    if len(raw)>16384: raise ValueError("oversized output")
    points=validate(json.loads(raw),steps)
    return points,dict(worker=worker,backend="zig-wasm-node",version=version,
                       wasm_sha256=digest,points=len(points),fallback=False)

def register(actions):
    p=actions.add_parser("compiled-curve",help="draw a fixed Bezier via C or C++/WASM")
    p.add_argument("--worker",choices=("c","cpp"),default="c")
    p.add_argument("--steps",type=int,default=32)
    p.add_argument("--out",required=True)
    p.add_argument("--approve-write",action="store_true")
    def handle(args):
        if not args.approve_write:
            print(json.dumps({"ok":False,"error":"--approve-write required"}));return 3
        try:
            out=Path(args.out)
            if out.suffix.lower()!=".png" or out.exists(): raise ValueError("new PNG required")
            from .description_plan import compile_plan
            from .render import render_spec,png_bytes
            points,receipt=native(args.worker,args.steps)
            spec=compile_plan(512,512,{},[dict(points=points,width=4,rgb=[133,32,62])])
            data=png_bytes(render_spec(spec))
            with out.open("xb") as f: f.write(data)
            print(json.dumps(dict(ok=True,sha256=hashlib.sha256(data).hexdigest(),**receipt)))
            return 0
        except (OSError,ValueError,ImportError,subprocess.SubprocessError) as e:
            print(json.dumps({"ok":False,"error":str(e)}));return 1
    p.set_defaults(ext_func=handle)
