"""CLI Registration & Explicit Capability Runtime Adapters for Living Pen V75.

Follows ``red-rose/AGENTS.md`` strictly:
- Separates read-only inspection from write actions.
- Every file-writing command requires ``--approve-write``.
- Never overwrites existing files; returns deterministic UTF-8 JSON receipts
  including dimensions and SHA-256 checksums.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

# Parser metadata intentionally dependency-free; handlers load art modules lazily.
from .cli_metadata import MEDIA_NAMES, JAW_NAMES, AGE_NAMES, CLIP_NAMES, EMOTIONS

# Explicit capability registry descriptors ready for red-rose/capability_runtime.py
CAPABILITY_ADAPTERS: dict[str, dict[str, Any]] = {
    "pen.shade": {"mode": "write", "requires_approve_write": True, "module": "living_pen.five_books.shading_media_school"},
    "pen.manga": {"mode": "write", "requires_approve_write": True, "module": "living_pen.five_books.manga_planning_school"},
    "pen.anatomy": {"mode": "write", "requires_approve_write": True, "module": "living_pen.five_books.life_anatomy_school"},
    "pen.cartoon": {"mode": "write", "requires_approve_write": True, "module": "living_pen.five_books.cartoon_cinematography_school"},
    "pen.practice": {"mode": "read_or_write", "requires_approve_write": True, "module": "living_pen.five_books.daily_practice_curriculum"},
    "pen.magic-ink-v2": {"mode": "write", "requires_approve_write": True, "module": "living_pen.five_books.enhanced_magic_ink"},
}


for _name in ('puzzle','speed-lines','analyze-ref','master-stage'):
    CAPABILITY_ADAPTERS['pen.'+_name]={'mode':'write','requires_approve_write':True,'module':'living_pen.five_books.upgrade_cli'}


def _emit(payload: dict[str, Any]) -> dict[str, Any]:
    return payload


def _handle_shade(args: argparse.Namespace) -> int:
    from .shading_media_school import FiveElementsShader, graphing_grid_plan, hammond_feature_plan
    from .core_compat import render_plan_cpu, safe_write_png
    if args.topic == "five-elements-sphere":
        shader = FiveElementsShader()
        img, report = shader.render_sphere_study(size=args.size, media=args.media, paper_type=getattr(args,"paper","bristol_smooth"))
        receipt = safe_write_png(Path(args.out), img, approve_write=args.approve_write)
        return _emit({"capability": "pen.shade", "report": report, "receipt": receipt})
    if args.topic in ('surface-metal','surface-glass'):
        from .shading_media_school import SurfaceTextureShader
        img,report=SurfaceTextureShader.render_reflective_cylinder(size=args.size,material=args.topic.split('-')[1])
        return _emit({'capability':'pen.shade','report':report,'receipt':safe_write_png(Path(args.out),img,args.approve_write)})
    plan = graphing_grid_plan(width=args.size, height=args.size) if args.topic == "graphing-grid" else hammond_feature_plan(args.topic, width=args.size, height=args.size)
    img = render_plan_cpu(plan, max_stage=5)
    receipt = safe_write_png(Path(args.out), img, approve_write=args.approve_write)
    return _emit({"capability": "pen.shade", "metadata": plan["metadata"], "receipt": receipt})


def _handle_manga(args: argparse.Namespace) -> int:
    from .manga_planning_school import circle_and_x_head
    from .core_compat import render_plan_cpu, safe_write_png
    from .manga_planning_school import perspective_box_figure
    plan = perspective_box_figure(width=args.size,height=min(768,int(args.size*1.25))) if getattr(args,"box_only",False) else circle_and_x_head(
        width=args.size,
        height=args.size,
        yaw_deg=args.yaw,
        pitch_deg=args.pitch,
        jaw_type=args.jaw,
        stylization=args.stylization,
        emotion=getattr(args,"emotion","neutral"),
        include_seeking=not args.no_seeking,
    )
    img = render_plan_cpu(plan, max_stage=args.stage)
    receipt = safe_write_png(Path(args.out), img, approve_write=args.approve_write)
    return _emit({"capability": "pen.manga", "metadata": plan["metadata"], "receipt": receipt})


def _handle_anatomy(args: argparse.Namespace) -> int:
    from .life_anatomy_school import contrapposto_rig
    from .core_compat import render_plan_cpu, safe_write_png
    from .life_anatomy_school import bammes_geometric_blocks,bammes_profile_canon
    mode=getattr(args,'mode','contrapposto')
    if mode in ('blocks','profile'):
        plan=bammes_geometric_blocks(profile=args.profile) if mode=='blocks' else bammes_profile_canon()
        return _emit({'capability':'pen.anatomy','metadata':plan['metadata'],'receipt':safe_write_png(Path(args.out),render_plan_cpu(plan),args.approve_write)})
    rig_data, plan = contrapposto_rig(
        support_leg=args.support_leg,
        weight_shift=args.weight_shift,
        profile=args.profile,arm_abduction_deg=getattr(args,"arm_abduction",24.),
    )
    img = render_plan_cpu(plan, max_stage=5)
    receipt = safe_write_png(Path(args.out), img, approve_write=args.approve_write)
    return _emit({"capability": "pen.anatomy", "rig": rig_data, "receipt": receipt})


def _handle_cartoon(args: argparse.Namespace) -> int:
    from .cartoon_cinematography_school import gag_storyboard_plan
    from .core_compat import render_plan_cpu, safe_write_png
    meta, plan = gag_storyboard_plan(
        premise=args.premise,
        setup_line=args.setup,
        punchline=args.punchline,
    )
    img = render_plan_cpu(plan, max_stage=5)
    receipt = safe_write_png(Path(args.out), img, approve_write=args.approve_write)
    return _emit({"capability": "pen.cartoon", "storyboard": meta, "receipt": receipt})


def _handle_practice(args: argparse.Namespace) -> int:
    from .daily_practice_curriculum import get_daily_exercise
    exercise = get_daily_exercise(args.day)
    if not args.out:
        return _emit({"capability":"pen.practice", "mode":"read", "exercise":exercise})
    from .native_bridge import practice_image
    from .core_compat import safe_write_png, safe_write_json
    if Path(args.out).suffix.lower()==".json":
        receipt=safe_write_json(Path(args.out),exercise,args.approve_write)
    else:
        img=practice_image(exercise)
        receipt=safe_write_png(Path(args.out),img,args.approve_write)
    return _emit({"capability":"pen.practice", "exercise":exercise, "receipt":receipt})


def _handle_magic_ink_v2(args: argparse.Namespace) -> int:
    from .motion_bridge import motion_plan, demo_scene
    from .core_compat import safe_write_json
    if Path(args.out).suffix.lower()==".mp4":
        from ..unified_scene import LivingPenScene, export
        scene=LivingPenScene(demo_scene(args.clip,args.seconds,args.fps))
        receipt=export(scene,args.out,approved=args.approve_write)
        return _emit({"capability":"pen.magic-ink-v2", "clip":args.clip, "receipt":receipt})
    plan=motion_plan(args.clip,args.seconds,args.fps)
    receipt=safe_write_json(Path(args.out),plan,args.approve_write)
    return _emit({"capability":"pen.magic-ink-v2", "clip":args.clip, "frames":len(plan["frames"]), "receipt":receipt})


def _reference(path):
    from PIL import Image
    with Image.open(path) as src:
        if src.width*src.height>16_000_000:raise ValueError('reference pixel budget')
        im=src.convert('RGB');im.thumbnail((768,768));return im

def _handle_puzzle(args):
    from .shading_media_school import PuzzlePieceTrainer
    from .core_compat import safe_write_png
    im,meta=PuzzlePieceTrainer.build_puzzle_sheet(_reference(args.reference),cols=args.cols,rows=args.rows,upside_down=not args.upright,scramble=args.scramble)
    return {'capability':'pen.puzzle','metadata':meta,'receipt':safe_write_png(Path(args.out),im,args.approve_write)}

def _handle_speed_lines(args):
    from .manga_planning_school import action_speed_lines
    from .core_compat import render_plan_cpu,safe_write_png
    plan=action_speed_lines(width=args.size,height=args.size,mode=args.mode,count=args.count)
    return {'capability':'pen.speed-lines','metadata':plan['metadata'],'receipt':safe_write_png(Path(args.out),render_plan_cpu(plan),args.approve_write)}

def _handle_analyze_ref(args):
    from .master_pipeline import FiveBooksMasterPipeline
    from .core_compat import safe_write_png
    result=FiveBooksMasterPipeline.analyze_reference_image(_reference(args.reference))
    return {'capability':'pen.analyze-ref','report':result['report'],'receipt':safe_write_png(Path(args.out),result['value_map_image'],args.approve_write)}

def _handle_master_stage(args):
    from .master_pipeline import FiveBooksMasterPipeline
    from .core_compat import safe_write_png
    image,meta=FiveBooksMasterPipeline.render_five_stage_progression(emotion=args.emotion,jaw_type=args.jaw,tile_size=args.tile_size)
    return {'capability':'pen.master-stage','metadata':meta,'receipt':safe_write_png(Path(args.out),image,args.approve_write)}

def preflight(args):
    target=getattr(args,"out",None)
    if target:
        if getattr(args,"approve_write",False) is not True:
            raise PermissionError("--approve-write required")
        p=Path(target)
        if p.exists() or p.is_symlink() or not p.parent.is_dir():
            raise ValueError("new output in existing directory required")
    for field,lo,hi in [('cols',3,12),('rows',3,10),('count',1,128),('tile_size',64,384)]:
        value=getattr(args,field,None)
        if value is not None and (type(value) is not int or not lo<=value<=hi):raise ValueError('invalid '+field)
    size=getattr(args,"size",None)
    if size is not None and (type(size) is not int or not 128<=size<=768):
        raise ValueError("size must be 128..768")


def _guard(handler):
    def run(args):
        try:
            preflight(args)
            payload=handler(args)
            print(json.dumps(payload,ensure_ascii=False,allow_nan=False,indent=2))
            return 0
        except PermissionError as exc:
            print(json.dumps({"ok":False,"error":str(exc)}));return 3
        except (OSError,ValueError,TypeError,ImportError,RuntimeError,subprocess.SubprocessError) as exc:
            print(json.dumps({"ok":False,"error":str(exc)}));return 1
    return run


def register_v2_extensions(actions: argparse._SubParsersAction) -> None:
    """Attach Five-Books V75 subcommands under ``rose.py pen ...``."""
    p_shade = actions.add_parser("shade", help="Lee Hammond 5-element shading, media profiles & graphing")
    p_shade.add_argument("topic", choices=("five-elements-sphere", "surface-metal", "surface-glass", "surface-fur", "graphing-grid", "nose-3sphere", "lips-m", "eye-catchlight", "hair-band"))
    p_shade.add_argument("--media", default="graphite_2b", choices=MEDIA_NAMES)
    p_shade.add_argument("--paper",choices=("bristol_smooth","velour_suede"),default="bristol_smooth")
    p_shade.add_argument("--size", type=int, default=384)
    p_shade.add_argument("--out", required=True)
    p_shade.add_argument("--approve-write", action="store_true")
    p_shade.set_defaults(ext_func=_guard(_handle_shade))

    p_manga = actions.add_parser("manga", help="Sketching in Manga Circle-and-X, stylization & seeking lines")
    p_manga.add_argument("--jaw", default="oval", choices=JAW_NAMES)
    p_manga.add_argument("--emotion",choices=EMOTIONS,default="neutral")
    p_manga.add_argument("--box-only",action="store_true")
    p_manga.add_argument("--yaw", type=float, default=18.0)
    p_manga.add_argument("--pitch", type=float, default=-6.0)
    p_manga.add_argument("--stylization", type=int, default=1, choices=(0, 1, 2, 3))
    p_manga.add_argument("--stage", type=int, default=5, choices=(1, 2, 3, 4, 5))
    p_manga.add_argument("--size", type=int, default=384)
    p_manga.add_argument("--no-seeking", action="store_true")
    p_manga.add_argument("--out", required=True)
    p_manga.add_argument("--approve-write", action="store_true")
    p_manga.set_defaults(ext_func=_guard(_handle_manga))

    p_anat = actions.add_parser("anatomy", help="Gottfried Bammes proportion canons & contrapposto rig")
    p_anat.add_argument("--mode",choices=("contrapposto","blocks","profile"),default="contrapposto")
    p_anat.add_argument("--arm-abduction",type=float,default=24.)
    p_anat.add_argument("--profile", default="adult_male", choices=AGE_NAMES)
    p_anat.add_argument("--support-leg", default="right", choices=("left", "right"))
    p_anat.add_argument("--weight-shift", type=float, default=0.78)
    p_anat.add_argument("--out", required=True)
    p_anat.add_argument("--approve-write", action="store_true")
    p_anat.set_defaults(ext_func=_guard(_handle_anatomy))

    p_cart = actions.add_parser("cartoon", help="Christopher Hart 4-panel gag storyboard & black-mass layout")
    p_cart.add_argument("--premise", default="Two characters misunderstand a simple sign")
    p_cart.add_argument("--setup", default="Wait, did you read the small print?")
    p_cart.add_argument("--punchline", default="It says push, not pull!")
    p_cart.add_argument("--out", required=True)
    p_cart.add_argument("--approve-write", action="store_true")
    p_cart.set_defaults(ext_func=_guard(_handle_cartoon))

    p_prac = actions.add_parser("practice", help="Lorna Scobie 365-day drawing curriculum & drills")
    p_prac.add_argument("--day", type=int, default=1)
    p_prac.add_argument("--out", default="")
    p_prac.add_argument("--approve-write", action="store_true")
    p_prac.set_defaults(ext_func=_guard(_handle_practice))

    p_mi = actions.add_parser("magic-ink-v2", help="Enhanced Magic Ink clips: native JSON motion or MP4")
    p_mi.add_argument("clip", choices=CLIP_NAMES)
    p_mi.add_argument("--seconds", type=float, default=4.0)
    p_mi.add_argument("--fps", type=int, default=24)
    p_mi.add_argument("--out", required=True, help="new .json or .mp4")
    p_mi.add_argument("--approve-write", action="store_true")
    p_mi.set_defaults(ext_func=_guard(_handle_magic_ink_v2))


    for name,handler in [('puzzle',_handle_puzzle),('speed-lines',_handle_speed_lines),('analyze-ref',_handle_analyze_ref),('master-stage',_handle_master_stage)]:
        parser=actions.add_parser(name)
        if name in ('puzzle','analyze-ref'):parser.add_argument('reference')
        if name=='puzzle':
            parser.add_argument('--cols',type=int,default=10);parser.add_argument('--rows',type=int,default=7)
            parser.add_argument('--upright',action='store_true');parser.add_argument('--scramble',action='store_true')
        if name=='speed-lines':
            parser.add_argument('--mode',choices=('radial_focus','parallel_motion'),default='radial_focus')
            parser.add_argument('--size',type=int,default=384);parser.add_argument('--count',type=int,default=44)
        if name=='master-stage':
            parser.add_argument('--emotion',choices=EMOTIONS,default='determination');parser.add_argument('--jaw',choices=JAW_NAMES,default='home_base')
            parser.add_argument('--tile-size',type=int,default=220)
        parser.add_argument('--out',required=True);parser.add_argument('--approve-write',action='store_true');parser.set_defaults(ext_func=_guard(handler))


def build_standalone_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="living-pen-v75", description="Living Pen V75 Five-Books Upgrade CLI")
    actions = parser.add_subparsers(dest="command", required=True)
    register_v2_extensions(actions)
    return parser


if __name__ == "__main__":
    p = build_standalone_parser()
    ns = p.parse_args()
    raise SystemExit(ns.ext_func(ns))
