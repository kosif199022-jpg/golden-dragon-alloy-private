"""Living Pen startup: bounded dependency probes and approved venv-only setup."""
import importlib
import importlib.util
import json
import shutil
import subprocess
import sys

# Distribution specs are compatibility ranges, not a reproducibility lockfile.
PACKAGES = {
    'numpy': 'numpy>=1.26,<3', 'PIL': 'Pillow>=10.1,<13',
    'scipy': 'scipy>=1.11,<2', 'cv2': 'opencv-python-headless>=4.8,<5',
    'cairosvg': 'CairoSVG>=2.7,<3', 'svgpathtools': 'svgpathtools>=1.6,<2',
    'skia': 'skia-python>=87,<200', 'shapely': 'shapely>=2,<3',
    'taichi': 'taichi>=1.7,<2', 'numba': 'numba>=0.61,<1',
}
PROFILES = {
    'core': ('numpy', 'PIL'), 'motion': ('numpy', 'PIL', 'scipy', 'cv2'),
    'video': ('numpy', 'PIL', 'scipy', 'cv2'),
    'repaint': ('numpy', 'PIL', 'cv2', 'numba'),
    'vector': ('numpy', 'PIL', 'cairosvg', 'svgpathtools', 'skia', 'shapely'),
    'physics': ('numpy', 'PIL', 'taichi'),
}
TOOLS = {
    'ffmpeg': ('ffmpeg',), 'ffprobe': ('ffprobe',), 'Ruby': ('ruby',),
    'C/C++': ('c++', 'g++', 'clang++', 'cl'), 'Rust': ('rustc',),
    'JavaScript': ('node',), 'Java': ('java',), 'Kotlin': ('kotlinc',),
    'Julia': ('julia',), 'Lua': ('lua',), 'Haxe': ('haxe',),
    'OCaml': ('ocaml',), 'SATySFi': ('satysfi',), 'Asymptote': ('asy',),
    'MetaPost': ('mpost',), 'METAFONT': ('mf',), 'Typst': ('typst',),
    'Slang': ('slangc',), 'GLSL': ('glslangValidator',), 'OSL': ('oslc',),
    'Blender': ('blender',), 'Godot': ('godot', 'godot4'),
}


def probe(name):
    try:
        if importlib.util.find_spec(name) is None:
            return 'missing'
        importlib.import_module(name)
        return 'available'
    except Exception:
        # A present but broken binary/ABI is not safe to overwrite automatically.
        return 'broken'


def report(profile='core', inventory=True):
    if profile not in PROFILES:
        raise ValueError('unknown dependency profile')
    modules = {n: probe(n) for n in PROFILES[profile]}
    tools = {n: any(shutil.which(p) for p in aliases) for n, aliases in TOOLS.items()} if inventory or profile in ('video', 'repaint') else {}
    missing_tools = [n for n in ('ffmpeg', 'ffprobe') if not tools.get(n)] if profile in ('video', 'repaint') else []
    return dict(profile=profile, python=sys.version.split()[0],
                isolated=sys.prefix != sys.base_prefix, modules=modules,
                optional_tools=tools, missing_required_tools=missing_tools,
                ready=all(v=='available' for v in modules.values()) and not missing_tools)


def prepare(profile='core', install=False, approved=False, inventory=True):
    state=report(profile, inventory)
    if not install:
        return state
    if not approved:
        raise PermissionError('--approve-install required')
    if any(v=='broken' for v in state['modules'].values()):
        raise ValueError('broken dependency; repair the isolated environment manually')
    missing=[PACKAGES[n] for n,v in state['modules'].items() if v=='missing']
    if not missing:
        return state
    if not state['isolated']:
        raise PermissionError('activate a dedicated virtual environment before installing')
    if profile=='physics' and PACKAGES['taichi'] in missing and sys.version_info >= (3,13):
        raise ValueError('verify Taichi wheel support or use a separate Python 3.12 environment')
    subprocess.run([sys.executable,'-m','pip','--isolated','install',
                    '--disable-pip-version-check','--only-binary=:all:',
                    '--index-url','https://pypi.org/simple',*missing],
                   check=True,timeout=600,stdout=sys.stderr)
    importlib.invalidate_caches()
    return report(profile, inventory)


def guarded(handler):
    def run(args):
        # Preserve the existing action approval behavior before dependency work.
        if not getattr(args,'approve_write',False):
            return handler(args)
        try:
            profile='repaint' if (getattr(args,'pen_action',None)=='video-repaint' or (getattr(args,'pen_action',None)=='fusion' and getattr(args,'mode',None) in ('scene','reference-video'))) else 'core'
            state=prepare(profile,getattr(args,'install_missing',False),
                          getattr(args,'approve_install',False),False)
            if not state['ready']:
                print(json.dumps(dict(ok=False,error='Living Pen dependencies unavailable; run pen bootstrap',**state)))
                return 4
        except (ValueError, OSError, subprocess.SubprocessError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 4
        return handler(args)
    return run


def register(p, actions):
    p.add_argument('--install-missing',action='store_true',help='install missing core packages before an approved drawing action (venv only)')
    p.add_argument('--approve-install',action='store_true',help='authorize wheel installation for this invocation')
    for command in actions.choices.values():
        handler=command.get_default('ext_func')
        if handler: command.set_defaults(ext_func=guarded(handler))
    doctor=actions.add_parser('bootstrap',help='check drawing dependencies and optionally install approved wheels')
    doctor.add_argument('--profile',choices=tuple(PROFILES),default='core')
    doctor.add_argument('--install',action='store_true')
    doctor.add_argument('--approve-install',dest='bootstrap_approve',action='store_true')
    def handle(args):
        try:
            state=prepare(args.profile,args.install,args.bootstrap_approve)
            print(json.dumps(state,ensure_ascii=False));return 0 if state['ready'] else 4
        except (ValueError,OSError,subprocess.SubprocessError) as e:
            print(json.dumps({'ok':False,'error':str(e)}));return 4
    doctor.set_defaults(ext_func=handle)
