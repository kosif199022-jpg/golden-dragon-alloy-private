"""Bounded native language lessons. No runtime installation or silent fallback."""
import argparse
import hashlib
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
}
# Fixed templates and integer substitution only: never execute receipt-supplied commands.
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
    program = template.replace("N", str(count))
    with tempfile.TemporaryDirectory(prefix="living-pen-lesson-") as tmp:
        p = Path(tmp)/filename
        p.write_text(program, encoding="utf-8")
        args = [runtime, "run", str(p)] if exe == "go" else [runtime, str(p)]
        completed = subprocess.run(args, cwd=tmp, capture_output=True, text=True,
                                   encoding="utf-8", errors="strict", timeout=90, check=True)
        if len(completed.stdout) > 100000:
            raise ValueError("native output too large")
        values = validate([float(v) for v in completed.stdout.splitlines() if v.strip()], count, lo, hi)
    payload = {"schema":"living-pen.native-lesson.v1", "lesson":name, "language":language,
               "channel":channel, "frames":count, "values":values, "reference":source,
               "program_sha256":_sha(program.encode()), "runtime_sha256":_sha(Path(runtime).read_bytes()),
               "native_execution":True, "fallback":False}
    payload["curve_sha256"] = _sha(json.dumps(values, separators=(",",":")).encode())
    return payload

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
                from .receipts import write_json_receipt
                write_json_receipt(args.out,result,"pen.language-lesson",indent=2,lesson=args.lesson,
                                   language=result.get("language") if isinstance(result,dict) else None)
            else:print(content)
            return 0
        except (ValueError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
            print(json.dumps({"ok":False,"error":str(exc)}))
            return 1
    p.set_defaults(ext_func=handle)

if __name__=="__main__":
    main()
