"""Bounded native-language geometry workers for Living Pen (no arbitrary code)."""
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .description_plan import compile_plan

# Identical fixed geometry job in two genuine native runtimes. No caller code.
RUBY = """require 'json'
n = JSON.parse(STDIN.read).fetch('petals')
pts = (0...(2*n)).map do |i|
  a = Math::PI*i/n
  r = i.even? ? 0.42 : 0.21
  [0.5+r*Math.cos(a), 0.5+r*Math.sin(a)]
end
puts JSON.generate(pts + [pts[0]])
"""
JS = """const n=JSON.parse(require('fs').readFileSync(0,'utf8')).petals;
const p=Array.from({length:2*n},(_,i)=>{
  const a=Math.PI*i/n, r=i%2===0?0.42:0.21;
  return [0.5+r*Math.cos(a),0.5+r*Math.sin(a)];
});
process.stdout.write(JSON.stringify([...p,p[0]]));
"""
WORKERS = {"ruby": ("ruby", "-e", RUBY), "javascript": ("node", "-e", JS)}


def native_points(n):
    p = [[0.5+r*math.cos(math.pi*i/n), 0.5+r*math.sin(math.pi*i/n)]
         for i in range(2*n) for r in (0.42 if i%2==0 else 0.21,)]
    return p+[p[0]]


def _environment():
    # Retain only basic system paths/locale, excluding runtime injection settings.
    return {k:v for k,v in os.environ.items() if k.upper() in
            {"PATH","SYSTEMROOT","WINDIR","LANG","LC_ALL","TMP","TEMP"}}


def _execute(worker, n):
    exe, flag, script = WORKERS[worker]
    path = shutil.which(exe)
    if path is None:
        raise FileNotFoundError(exe)
    path = str(Path(path).resolve())
    with tempfile.TemporaryDirectory() as cwd:
        common = dict(cwd=cwd, env=_environment(), timeout=20,
                      capture_output=True, text=True, encoding="utf-8", check=True)
        version = subprocess.run([path,"--version"], **common).stdout.strip()
        result = subprocess.run([path,flag,script],
                                input=json.dumps({"petals":n}), **common).stdout
    if len(result)>8192 or len(version)>256:
        raise ValueError("worker output exceeds limits")
    pts = json.loads(result)
    expected = native_points(n)
    if not isinstance(pts,list) or len(pts)!=len(expected):
        raise ValueError("worker point count mismatch")
    for actual, target in zip(pts,expected):
        if (not isinstance(actual,list) or len(actual)!=2 or
            any(type(x) not in (int,float) or not math.isfinite(x)
                or abs(x-y)>1e-10 for x,y in zip(actual,target))):
            raise ValueError("worker geometry validation failed")
    return pts, version, path


def plan(petals=8, worker="auto", size=512):
    if type(petals) is not int or not 3<=petals<=32:
        raise ValueError("petals must be 3..32")
    if type(size) is not int or not 32<=size<=1024:
        raise ValueError("size must be 32..1024")
    if worker not in ("auto","python",*WORKERS):
        raise ValueError("unknown worker")
    errors=[]
    actual="python"
    pts=native_points(petals)
    version=path=None
    candidates=list(WORKERS) if worker=="auto" else ([] if worker=="python" else [worker])
    for candidate in candidates:
        try:
            pts,version,path=_execute(candidate,petals)
            actual=candidate
            break
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            errors.append({"worker":candidate,"reason":type(exc).__name__})
    spec=compile_plan(size,size,{},[dict(points=pts,width=3,rgb=[133,32,62])])
    receipt=dict(requested=worker,executed=actual,version=version,executable=path,
                 fallback=bool(errors),failures=errors,
                 input_sha256=hashlib.sha256(json.dumps({"petals":petals,"size":size},sort_keys=True).encode()).hexdigest(),
                 geometry_sha256=hashlib.sha256(json.dumps(pts,separators=(",",":")).encode()).hexdigest())
    return spec,receipt


def handle(args):
    if not args.approve_write:
        print(json.dumps({"ok":False,"error":"--approve-write required"}))
        return 3
    try:
        from .render import render_spec,png_bytes
        out=Path(args.out)
        if out.suffix.lower()!=".png" or out.exists():
            raise ValueError("new PNG output required")
        spec,receipt=plan(args.petals,args.worker,args.size)
        data=png_bytes(render_spec(spec))
        with out.open("xb") as f:
            f.write(data)
        print(json.dumps(dict(ok=True,output=str(out),sha256=hashlib.sha256(data).hexdigest(),**receipt)))
        return 0
    except (OSError,ValueError,ImportError,TypeError) as exc:
        print(json.dumps({"ok":False,"error":str(exc)}))
        return 1


def register(actions):
    p=actions.add_parser("language-pattern",help="native Ruby/JavaScript geometry with Python fallback")
    p.add_argument("--worker",choices=["auto","ruby","javascript","python"],default="auto")
    p.add_argument("--petals",type=int,default=8)
    p.add_argument("--size",type=int,default=512)
    p.add_argument("--out",required=True)
    p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
