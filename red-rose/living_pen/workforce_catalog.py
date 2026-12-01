"""Global graphics inventory; availability is not an execution claim."""
import json
import shutil
from pathlib import Path

# Derived research leads from GLOBAL_LANGUAGE_LEDGER and the Japanese constitution.
# Group requirements are preliminary; never auto-install a research candidate.
GROUPS=(
 ("geometry and procedural art","language or DSL; verified compiler/interpreter and vector export",
  "SATySFi,OCaml,METAFONT,MetaPost,Asymptote,Typst,CeTZ,CFDG,EisenScript,Curv,HyperFun,Penrose,CindyScript,Pa++ern,Logo,Design By Numbers,Punctual,XL,cpfg,lpfg,L+C"),
 ("Japanese and regional drawing","official runtime; headless and license validation",
  "Nadesiko,Tonyu,Dolittle,HSP,OpenHSP,Kuin,Produire,PEN,DNCL,WaPEN,Viscuit,Pictogramming,TTSneo,Sumire,Wa,Wenyan,Ezhil,Kojo,Saesark,Yaksok,Hong-ik,ChavaScript,PascalABC.NET,Kumir,UnigineScript"),
 ("native computation and control","toolchain, JSON or ABI contract",
  "Python,Ruby,mruby,JavaScript,TypeScript,C,C++,Rust,Go,Zig,D,Nim,Odin,Java,Kotlin,C#,Lua,Haxe,Fennel,Janet,MoonScript,Vala,Modula-3,Forth,Factor,Raku,CoffeeScript,LiveScript,Swift,Dart,Scala,Julia,Racket,Clojure"),
 ("array and simulation","numeric runtime, deterministic CPU baseline",
  "J,APL,Dyalog APL,BQN,Uiua,VEX,SeExpr,Taichi,Halide,Futhark,PolyMage,Neon DSL"),
 ("shader and materials","compatible shader compiler and rendering backend; GPU optional only after proof",
  "GLSL,HLSL,WGSL,Slang,OSL,UUSL,Metal,LuisaCompute DSL"),
 ("2D drawing and animation frameworks","library, display/export backend and language dependencies",
  "Siv3D,DXRuby,DXOpal,Ruby2D,AnimeEffects,Effekseer,Pyxel,Skia,Processing,LÖVE,resvg,FFmpeg,p5.js,OPENRNDR,Paper.js,Rough.js,Perfect Freehand,Atrament,DiffVG,libmypaint,OpenToonz,OpenFrameworks,Cinder,Anti-Grain Geometry,NodeBox,Pencil Code,Vuo,Cables,Tooll3,Fugu,Fresco,Sketching,ExtOpenSCAD,GroIMP,AnimCJK,Shan Shui,Computer Grass,LineDraw,FishDraw,AR Language,BASIC-256,PICO-8,TIC-80,turtleSpaces,lambda-2D"),
 ("3D and geometry engines","headless exporter, asset and license verification",
  "Blender,Grease Pencil,Godot,GDScript,Unity,Spine,Houdini,LuisaRender,Pymo,libfive,Spiro,Geogram,CGAL,Geometry Central,OpenCascade,Gaffer,Enoki,Dr.Jit,NVIDIA Warp,Genesis,PhysX,Bullet,Excalidraw,tldraw"),
 ("research methods","paper and implementation provenance; no runtime assumed",
  "JoSTC,LayerInbetween,SketchiMo,Meander"),
)
EXE={"Python":"python","Ruby":"ruby","mruby":"mruby","JavaScript":"node","TypeScript":"tsc","C":"cc","C++":"g++","Rust":"rustc","Go":"go","Zig":"zig","D":"dmd","Nim":"nim","Odin":"odin","Java":"java","Kotlin":"kotlinc","C#":"dotnet","Lua":"lua","Haxe":"haxe","Julia":"julia","Swift":"swift","Dart":"dart","OCaml":"ocaml","SATySFi":"satysfi","METAFONT":"mf","MetaPost":"mpost","Asymptote":"asy","Typst":"typst","GLSL":"glslangValidator","Slang":"slangc","OSL":"oslc","Blender":"blender","Godot":"godot","HSP":"hspcmp","Kuin":"kuin","Racket":"racket","Clojure":"clojure","Futhark":"futhark"}
NATIVE={"Python":("core rendering and planning","https://www.python.org/"),
        "Ruby":("bounded radial geometry","https://www.ruby-lang.org/"),
        "JavaScript":("bounded radial geometry","https://nodejs.org/"),
        "Nadesiko":("bounded spiral geometry","https://github.com/kujirahand/nadesiko3"),
        "Go":("bounded cape and particle physics","https://go.dev/"),
        "Tonyu":("bounded gait probe","https://github.com/hoge1e3/tonyu2-compiler")}
def inventory(nadesiko_dir=None,tonyu_dir=None):
    rows=[];seen=set()
    for job,requirements,names in GROUPS:
        for name in names.split(","):
            if name in seen:continue
            seen.add(name)
            exe=EXE.get(name)
            present=bool(shutil.which(exe)) if exe else None
            if name=="Nadesiko" and nadesiko_dir:
                present=(Path(nadesiko_dir)/"node_modules/nadesiko3/src/cnako3.mjs").is_file() and bool(shutil.which("node"))
            if name=="Tonyu" and tonyu_dir:
                present=(Path(tonyu_dir)/"index.js").is_file() and (Path(tonyu_dir)/"node_modules").is_dir() and bool(shutil.which("node"))
            row=dict(name=name,proposed_job=job,requirements=requirements,executable=exe,present=present,status="research-only")
            if name in NATIVE:
                row.update(status="bounded-native-adapter",implemented_job=NATIVE[name][0],upstream=NATIVE[name][1])
            elif name in ("C","C++"):
                row.update(status="bounded-compiled-geometry",implemented_job="fixed Bezier via Zig WASM and Node",present=bool(shutil.which("zig") and shutil.which("node")),executable="zig + node")
            elif name in ("Wenyan","Lua","HSP","Paper.js"):
                from .global_drawing import PROFILES, root_default
                key={"Wenyan":"wenyan","Lua":"lua","HSP":"hsp","Paper.js":"paper"}[name]
                profile,job=PROFILES[key]
                row.update(status="bounded-global-geometry",implemented_job=job,
                           profile=profile,profile_present=(root_default()/profile).is_dir(),
                           command="global-draw --worker "+key)
            elif name=="Blender":
                row.update(status="experimental-scene-bridge",upstream="https://www.blender.org/")
            rows.append(row)
    return dict(schema="living-pen.workforce-inventory.v1",count=len(rows),entries=rows,warning="Executable presence is not runtime qualification; research rows are not a verified exhaustive survey or install instructions.")
def register(actions):
    p=actions.add_parser("workforce-doctor",help="read-only global candidate and runtime inventory")
    p.add_argument("--nadesiko-dir")
    p.add_argument("--tonyu-dir")
    def handle(args):
        print(json.dumps(inventory(args.nadesiko_dir,args.tonyu_dir),ensure_ascii=False))
        return 0
    p.set_defaults(ext_func=handle)
