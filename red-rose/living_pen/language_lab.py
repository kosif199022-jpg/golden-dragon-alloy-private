"""Bounded native language lessons. No runtime installation or silent fallback."""
import argparse
import hashlib
import re
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# Each original exercise teaches a distinct animation channel.
LESSONS = {
    "cast": ("JavaScript", "node", "cast.js", "rod.follow_through", 0, 1,
             "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/sin",
             "for(let i=0;i<N;i++){let q=i/(N-1);console.log(Math.sin(Math.PI*q));}"),
    "blink": ("Ruby", "ruby", "blink.rb", "face.blink", 0, 1,
              "https://ruby-doc.org/docs/ruby-doc-bundle/ProgrammingRuby/book/ref_m_math.html",
              "N.times do |i|; q=(i/(N-1.0)-0.5)/0.08; puts Math.exp(-q*q); end"),
    "gust": ("Go", "go", "gust.go", "cloth.wind", -1, 1,
             "https://pkg.go.dev/math",
             'package main\nimport ("fmt";"math")\nfunc main(){for i:=0;i<N;i++{q:=float64(i)/float64(N-1);fmt.Println(math.Sin(q*18)*math.Exp(-math.Pow((q-.5)/.23,2)))}}'),
    "splash": ("Java", "java", "Splash.java", "water.splash", 0, 1,
               "https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html",
               "class Splash {public static void main(String[] args){for(int i=0;i<N;i++){double q=(double)i/(N-1);System.out.println(4*q*(1-q));}}}"),
    "camera": ("Python", "python", "camera.py", "camera.emphasis", 0, 1,
               "https://docs.python.org/3.12/library/math.html",
               "import math\nfor i in range(N): print(math.exp(-((i/(N-1)-.5)/.18)**2))"),
    # Disney-principle lessons (2026-12-01). Each compiled runtime must agree with
    # the Python reference in REFERENCE below; that parity is the acceptance test.
    "squash": ("C", "gcc", "squash.c", "body.squash_stretch", -1, 1,
               "https://en.cppreference.com/w/c/numeric/math",
               '#include <stdio.h>\n#include <math.h>\nint main(void){for(int i=0;i<N;i++){double q=(double)i/(N-1);double u=fmod(q*3.0,1.0);double v=2.0*u-1.0;double c=exp(-pow(u/0.06,2))+exp(-pow((1.0-u)/0.06,2));printf("%.9f\\n",fabs(v)*0.85-1.85*c);}return 0;}'),
    "overlap": ("C++", "g++", "overlap.cpp", "hair.overlap", -1.5, 1.5,
                "https://en.cppreference.com/w/cpp/numeric/math/exp",
                '#include <cstdio>\n#include <cmath>\nint main(){const double w=2.0*3.14159265358979323846*1.6,z=0.18;for(int i=0;i<N;i++){double t=3.0*i/(N-1);double tc=t<0.5?0.0:t-0.5;double e=0.0;if(t>=0.5){double wd=w*std::sqrt(1.0-z*z);e=1.0-std::exp(-z*w*tc)*(std::cos(wd*tc)+z/std::sqrt(1.0-z*z)*std::sin(wd*tc));}double base=t<0.5?0.0:1.0;std::printf("%.9f\\n",e-base);}return 0;}'),
    "anticipate": ("Rust", "rustc", "anticipate.rs", "body.anticipation", -0.5, 1.2,
                   "https://doc.rust-lang.org/std/primitive.f64.html",
                   'fn s(x:f64)->f64{let x=x.clamp(0.0,1.0);x*x*x*(x*(x*6.0-15.0)+10.0)}\nfn main(){for i in 0..N{let q=i as f64/((N-1) as f64);let dip=-0.35*(std::f64::consts::PI*s(q/0.3)).sin()*(if q<0.3{1.0}else{0.0});let act=1.08*s((q-0.3)/0.35);let settle=-0.08*s((q-0.65)/0.35);println!("{:.9}",dip+act+settle);}}'),
    "ease": ("TypeScript", "bun", "ease.ts", "timing.slow_in_out", 0, 1,
             "https://www.typescriptlang.org/docs/handbook/2/everyday-types.html",
             "const n: number = N;\nfor (let i = 0; i < n; i++) { const q: number = i / (n - 1); console.log((q * q * q * (q * (q * 6 - 15) + 10)).toFixed(9)); }"),
}

def _smooth(x):
    x=min(1.0,max(0.0,x))
    return x*x*x*(x*(x*6-15)+10)

def _overlap(t,w=2*math.pi*1.6,z=.18):
    if t<.5:return 0.0
    tc=t-.5;wd=w*math.sqrt(1-z*z)
    return 1-math.exp(-z*w*tc)*(math.cos(wd*tc)+z/math.sqrt(1-z*z)*math.sin(wd*tc))-1.0

def _squash(q):
    u=math.fmod(q*3.0,1.0);v=2*u-1
    return abs(v)*.85-1.85*(math.exp(-(u/.06)**2)+math.exp(-((1-u)/.06)**2))

def _anticipate(q):
    dip=-.35*math.sin(math.pi*_smooth(q/.3))*(1.0 if q<.3 else 0.0)
    return dip+1.08*_smooth((q-.3)/.35)-.08*_smooth((q-.65)/.35)

# Independent Python references for every lesson: native output must match within PARITY_TOL.
REFERENCE = {
    "cast": lambda q: math.sin(math.pi*q),
    "blink": lambda q: math.exp(-((q-.5)/.08)**2),
    "gust": lambda q: math.sin(q*18)*math.exp(-((q-.5)/.23)**2),
    "splash": lambda q: 4*q*(1-q),
    "camera": lambda q: math.exp(-((q-.5)/.18)**2),
    "squash": _squash,
    "overlap": lambda q: _overlap(3.0*q),
    "anticipate": _anticipate,
    "ease": _smooth,
}
PARITY_TOL = 1e-6
# Compiled lessons: fixed compiler flags; the binary lives only in the temp dir.
COMPILED = {"gcc": (["-O2", "-std=c11"], ["-lm"]), "g++": (["-O2", "-std=c++17"], []), "rustc": (["-O"], [])}
DISNEY_PRINCIPLE = {"squash":"squash and stretch","overlap":"follow through and overlapping action",
                    "anticipate":"anticipation","ease":"slow in and slow out",
                    "cast":"arcs","splash":"arcs","blink":"secondary action",
                    "gust":"secondary action","camera":"staging"}
# Fixed templates and integer substitution only: never execute receipt-supplied commands.
def _instantiate(template, count):
    """Substitute the frame count for the standalone token N only.

    A plain str.replace corrupted any identifier containing a capital N
    (for example NaN, INFINITY or println in a future template)."""
    return re.sub(r"(?<![A-Za-z0-9_])N(?![A-Za-z0-9_])", str(int(count)), template)

def _sha(data):
    return hashlib.sha256(data).hexdigest()

def validate(values, count, lo, hi):
    if len(values) != count or not all(math.isfinite(v) and lo-1e-8 <= v <= hi+1e-8 for v in values):
        raise ValueError("invalid native curve")
    if max(values)-min(values) < .1:
        raise ValueError("degenerate native curve")
    return values

def run_lesson(name, count=72):
    if name not in LESSONS or type(count) is not int or not 16 <= count <= 720:
        raise ValueError("unknown lesson or frame count outside 16..720")
    language, exe, filename, channel, lo, hi, source, template = LESSONS[name]
    runtime = sys.executable if exe == "python" else shutil.which(exe)
    if not runtime:
        raise RuntimeError("native runtime unavailable: "+exe)
    program = _instantiate(template, count)
    with tempfile.TemporaryDirectory(prefix="living-pen-lesson-") as tmp:
        p = Path(tmp)/filename
        p.write_text(program, encoding="utf-8")
        if exe in COMPILED:
            binary = Path(tmp)/("lesson.exe" if sys.platform == "win32" else "lesson")
            pre, post = COMPILED[exe]
            subprocess.run([runtime, *pre, "-o", str(binary), str(p), *post], cwd=tmp,
                           capture_output=True, text=True, timeout=120, check=True)
            args = [str(binary)]
        else:
            args = [runtime, "run", str(p)] if exe == "go" else [runtime, str(p)]
        completed = subprocess.run(args, cwd=tmp, capture_output=True, text=True,
                                   encoding="utf-8", errors="strict", timeout=90, check=True)
        if len(completed.stdout) > 100000:
            raise ValueError("native output too large")
        values = validate([float(v) for v in completed.stdout.splitlines() if v.strip()], count, lo, hi)
    parity = parity_error(name, values)
    if parity > PARITY_TOL:
        raise ValueError(f"native curve disagrees with Python reference: {parity:.3g}")
    payload = {"schema":"living-pen.native-lesson.v1", "lesson":name, "language":language,
               "channel":channel, "frames":count, "values":values, "reference":source,
               "program_sha256":_sha(program.encode()), "runtime_sha256":_sha(Path(runtime).read_bytes()),
               "principle":DISNEY_PRINCIPLE[name], "parity_max_abs_error":parity,
               "native_execution":True, "fallback":False}
    payload["curve_sha256"] = _sha(json.dumps(values, separators=(",",":")).encode())
    return payload

def reference_curve(name, count):
    """Pure-Python reference used only for verification, never as a silent fallback."""
    return [REFERENCE[name](i/(count-1)) for i in range(count)]

def parity_error(name, values):
    ref = reference_curve(name, len(values))
    return max(abs(a-b) for a, b in zip(values, ref))

def sample_channel(receipt, frame, start, end, amplitude=1.0):
    """Map the native curve into a scene timeline without re-evaluating its equation."""
    if not all(type(x) is int for x in (frame,start,end)) or end <= start:
        raise ValueError("invalid scene interval")
    if not math.isfinite(amplitude):
        raise ValueError("invalid amplitude")
    if frame < start or frame > end:
        return 0.0
    values = receipt["values"]
    u = (frame-start)/(end-start)*(len(values)-1)
    i = int(u); j = min(i+1,len(values)-1)
    return amplitude*(values[i]+(values[j]-values[i])*(u-i))

def curriculum():
    return [{"lesson":k,"language":v[0],"channel":v[3],"reference":v[6],
             "principle":DISNEY_PRINCIPLE[k],"runtime":v[1],
             "status":"implemented_native_lesson"} for k,v in LESSONS.items()]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lesson",choices=["list",*LESSONS])
    p.add_argument("--frames",type=int,default=72)
    p.add_argument("--out",type=Path)
    p.add_argument("--approve-write",action="store_true")
    a=p.parse_args()
    if a.out and (not a.approve_write or a.out.suffix.lower()!=".json" or a.out.exists()):
        p.error("approved new .json output required")
    result=curriculum() if a.lesson=="list" else run_lesson(a.lesson,a.frames)
    content=json.dumps(result,ensure_ascii=False,indent=2)
    if a.out:
        with a.out.open("x",encoding="utf-8") as f:f.write(content)
    else:print(content)

def register(actions):
    p=actions.add_parser("language-lesson",help="Run bounded native language exercises")
    p.add_argument("lesson",choices=["list",*LESSONS])
    p.add_argument("--frames",type=int,default=72)
    p.add_argument("--out",type=Path)
    p.add_argument("--approve-write",action="store_true")
    def handle(args):
        try:
            if args.out and (not args.approve_write or args.out.suffix.lower()!=".json" or args.out.exists()):
                raise ValueError("approved new .json output required")
            result=curriculum() if args.lesson=="list" else run_lesson(args.lesson,args.frames)
            content=json.dumps(result,ensure_ascii=False,indent=2)
            if args.out:
                with args.out.open("x",encoding="utf-8") as f:f.write(content)
            else:print(content)
            return 0
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
            print(json.dumps({"ok":False,"error":str(exc)}))
            return 1
    p.set_defaults(ext_func=handle)

if __name__=="__main__":
    main()
