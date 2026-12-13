"""Approved, non-overwriting PNG export with a machine-readable receipt."""
import hashlib
import json
from pathlib import Path


def handle(args):
    if not args.approve_write:
        print(json.dumps({"ok":False,"error":"--approve-write required"}))
        return 3
    try:
        from .render import render_spec, png_bytes
        out = Path(args.out)
        if out.suffix.lower() != ".png":
            raise ValueError("output extension must be .png")
        if out.exists():
            raise FileExistsError(str(out))
        action = getattr(args, "pen_action", "stroke")
        if action == "story":
            from PIL import Image
            from .story_painter import paint_reference
            with Image.open(args.image) as reference:
                image, _, _ = paint_reference(reference, max_side=args.max_side)
        elif action == "lesson":
            if getattr(args, "topic", "eye") == "eye":
                from .academy import eye_spec
                spec = eye_spec(args.step, args.gaze)
            elif args.topic in ("figure", "hand", "two-point"):
                from .figure_school import figure_spec
                spec = figure_spec(args.topic, args.step)
            else:
                from .construction_school import construction_spec
                spec = construction_spec(args.topic, args.step)
        elif action == "science":
            from .science_school import science_plan
            from .description_plan import compile_plan
            spec = compile_plan(**science_plan(args.topic))
        elif action == "exercise":
            if args.topic in ("perspective-box","value-scale"):
                from .optics_school import optics_spec
                spec = optics_spec(args.topic)
            else:
                from .training_school import exercise_spec
                spec = exercise_spec(args.topic)
        elif action == "trace":
            from PIL import Image
            from .trace_school import trace_spec
            with Image.open(args.image) as source:
                spec = trace_spec(source, threshold=args.threshold, spacing=args.spacing)
        elif action == "delta":
            from .delta_school import delta_plan
            from .description_plan import compile_plan
            source = Path(args.spec)
            if source.stat().st_size > 2_000_000:
                raise ValueError("delta file exceeds 2 MB")
            spec = compile_plan(**delta_plan(**json.loads(source.read_text(encoding="utf-8-sig"))))
        elif action in ("motion", "japan"):
            if action == "japan":
                from .japanese_school import japanese_plan as motion_plan
            else:
                from .motion_school import motion_plan
            from .description_plan import compile_plan
            source = Path(args.spec)
            if source.stat().st_size > 2_000_000:
                raise ValueError("motion file exceeds 2 MB")
            spec = compile_plan(**motion_plan(**json.loads(source.read_text(encoding="utf-8-sig"))))
        elif action == "teacher":
            from .description_plan import compile_plan
            source = Path(args.spec)
            if source.stat().st_size > 2_000_000:
                raise ValueError("plan exceeds 2 MB")
            plan = json.loads(source.read_text(encoding="utf-8-sig"))
            spec = compile_plan(**plan)
        else:
            source = Path(args.spec)
            if source.stat().st_size > 2_000_000:
                raise ValueError("spec exceeds 2 MB")
            spec = json.loads(source.read_text(encoding="utf-8-sig"))
        if action == "media":
            from .global_media import render_media
            image = render_media(spec)
        elif action != "story":
            image = render_spec(spec)
        data = png_bytes(image)
        with out.open("xb") as f:
            f.write(data)
        print(json.dumps({"ok":True,"output":str(out),"width":image.shape[1],
                          "height":image.shape[0],"sha256":hashlib.sha256(data).hexdigest()},
                         ensure_ascii=False))
        return 0
    except (ValueError, OSError, ImportError, TypeError) as exc:
        print(json.dumps({"ok":False,"error":str(exc)},ensure_ascii=False))
        return 1


def register(sub):
    p = sub.add_parser("pen", help="Living Pen: native drawing, academy and story painting")
    actions = p.add_subparsers(dest="pen_action", required=True)
    from .scene import register as register_scene
    register_scene(actions)
    from .story_commands import register as register_story
    register_story(actions)
    from .magic_ink import register as register_magic_ink
    register_magic_ink(actions)
    from .japanese_art import register as register_japanese_art
    register_japanese_art(actions)
    from .student_commands import register as register_student
    register_student(actions)
    media = actions.add_parser("media", help="experimental local mixed-media renderer")
    media.add_argument("spec")
    media.add_argument("--out", required=True)
    media.add_argument("--approve-write", action="store_true")
    media.set_defaults(ext_func=handle)
    stroke = actions.add_parser("stroke", help="render stroke JSON to PNG")
    stroke.add_argument("spec")
    stroke.add_argument("--out", required=True)
    stroke.add_argument("--approve-write", action="store_true")
    stroke.set_defaults(ext_func=handle)
    lesson = actions.add_parser("lesson", help="render an Academy lesson")
    lesson.add_argument("topic", choices=["eye","nose","mouth","ear","face","figure","hand","two-point"])
    lesson.add_argument("--step", type=int, default=6, choices=range(1,7))
    lesson.add_argument("--gaze", type=float, default=0.0)
    lesson.add_argument("--out", required=True)
    lesson.add_argument("--approve-write", action="store_true")
    lesson.set_defaults(ext_func=handle)
    trace = actions.add_parser("trace", help="trace contours of a local approved image")
    trace.add_argument("image")
    trace.add_argument("--threshold",type=int,default=128)
    trace.add_argument("--spacing",type=int,default=4)
    teacher = actions.add_parser("teacher", help="render a structured teacher plan")
    teacher.add_argument("spec")
    exercise = actions.add_parser("exercise", help="render a native drawing exercise")
    exercise.add_argument("topic",choices=["box","gesture","line-control","perspective-box","value-scale"])
    science = actions.add_parser("science", help="render geometry and physics exercises")
    science.add_argument("topic", choices=["adaptive-curve","joint-chain","gravity-arc","spring-follow"])
    science.add_argument("--out", required=True)
    science.add_argument("--approve-write", action="store_true")
    science.set_defaults(ext_func=handle)
    motion = actions.add_parser("motion", help="render relative pen commands")
    motion.add_argument("spec")
    delta = actions.add_parser("delta", help="render relative dx,dy,pen triples")
    delta.add_argument("spec")
    japan = actions.add_parser("japan", help="compile Japanese/Arabic bounded pen notation")
    japan.add_argument("spec")
    story = actions.add_parser("story", help="paint a local reference with multiscale soft brush marks")
    story.add_argument("image")
    story.add_argument("--max-side",type=int,default=640)
    for command in (trace,teacher,exercise,motion,delta,japan,story):
        command.add_argument("--out",required=True)
        command.add_argument("--approve-write",action="store_true")
        command.set_defaults(ext_func=handle)

    from .video_repaint import register as register_video_repaint
    register_video_repaint(actions)
    from .fusion_runtime import register as register_fusion
    register_fusion(actions)
    from .language_workers import register as register_language_workers
    register_language_workers(actions)
    from .nadesiko_worker import register as register_nadesiko_worker
    register_nadesiko_worker(actions)
    from .workforce_director import register as register_workforce
    register_workforce(actions)
    from .workforce_catalog import register as register_workforce_catalog
    register_workforce_catalog(actions)
    from .five_books.upgrade_cli import register_v2_extensions
    register_v2_extensions(actions)
    from .compiled_curve import register as register_compiled_curve
    register_compiled_curve(actions)
    from .global_drawing import register as register_global_drawing
    register_global_drawing(actions)
    from .bootstrap import register as register_bootstrap
    register_bootstrap(p, actions)
    from .device_preflight import register as register_device_preflight
    register_device_preflight(actions)
    from .language_lab import register as register_language_lab
    register_language_lab(actions)
    from .channel_scene import register as register_channel_scene
    register_channel_scene(actions)
    from .dua_constellation import register as register_dua_constellation
    register_dua_constellation(actions)
    from .cartoon_school import register as register_cartoon_school
    register_cartoon_school(actions)
    from .animation_academy import register as register_animation_academy
    register_animation_academy(actions)
    from .disney_study import register as register_disney_study
    register_disney_study(actions)
    from .disney_acting import register as register_disney_acting
    register_disney_acting(actions)
