"""CLI for the book school and the student journal.

pen school list [--track T]          syllabus of book lessons
pen school show <LESSON-ID>          one lesson card with book page refs
pen school draw <exercise> --out x.png --approve-write
pen school analyze value-map|palette|hatching|balance <image> [--out x.png --approve-write]
pen learn brief "<task>"             read-only pre-job brief
pen learn record --task ... --lessons A,B (--outcome pass|revise|fail | --scores line=8,value=7)
                 [--mistake ... --rule ... --trigger ...] --approve-write
pen learn status | next              progress of the student
"""
import hashlib
import json
from pathlib import Path


def _out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def _school(args):
    from . import book_school as bs
    if args.school_action == "list":
        rows = []
        for lid in bs.syllabus():
            L = bs.LESSON_BY_ID[lid]
            if args.track and L["track"] != args.track:
                continue
            rows.append({"id": lid, "level": L["level"], "track": L["track"], "title_ar": L["title_ar"],
                         "exercise": L["exercise"]})
        _out({"ok": True, "books": {k: v["title"] for k, v in bs.BOOKS.items()}, "lessons": rows})
        return 0
    if args.school_action == "show":
        if args.lesson not in bs.LESSON_BY_ID:
            raise ValueError(f"unknown lesson: {args.lesson}")
        _out({"ok": True, "lesson": bs.LESSON_BY_ID[args.lesson]})
        return 0
    if args.school_action == "analyze":
        return _analyze(args)
    # draw
    if not args.approve_write:
        _out({"ok": False, "error": "--approve-write required"})
        return 3
    from .book_exercises import exercise
    from .render import render_spec, png_bytes
    out = Path(args.out)
    if out.suffix.lower() != ".png":
        raise ValueError("PNG output required")
    spec, report = exercise(args.exercise)
    image = spec["raster"] if isinstance(spec, dict) and "raster" in spec else render_spec(spec)
    data = png_bytes(image)
    with out.open("xb") as f:
        f.write(data)
    _out({"ok": True, "output": str(out), "sha256": hashlib.sha256(data).hexdigest(), "report": report})
    return 0


def _analyze(args):
    """Read-only analysis of an approved local reference; writing a PNG needs --approve-write."""
    from PIL import Image
    from .book_exercises import palette, value_map
    src = Path(args.image)
    if src.stat().st_size > 40_000_000:
        raise ValueError("image exceeds 40 MB")
    with Image.open(src) as im:
        im.thumbnail((1024, 1024))
        rgb = im.convert("RGB")
    if args.kind == "hatching":
        if not (args.out and args.approve_write):
            _out({"ok": False, "error": "hatching renders a PNG: give --out x.png --approve-write"})
            return 3
        from .book_algorithms import reference_hatching
        from .render import render_spec, png_bytes
        out = Path(args.out)
        if out.suffix.lower() != ".png":
            raise ValueError("PNG output required")
        import numpy as np
        spec, report = reference_hatching(np.asarray(rgb.resize((min(rgb.width, 320), max(8, round(rgb.height * min(rgb.width, 320) / rgb.width))))))
        data = png_bytes(render_spec(spec))
        with out.open("xb") as f:
            f.write(data)
        _out({"ok": True, "output": str(out), "sha256": hashlib.sha256(data).hexdigest(), **report})
        return 0
    if args.kind == "balance":
        from .book_algorithms import quadrant_mass
        _out({"ok": True, **quadrant_mass(rgb)})
        return 0
    if args.kind == "palette":
        _out({"ok": True, **palette(rgb, args.count)})
        return 0
    arr, report = value_map(rgb, args.count)
    if args.out:
        if not args.approve_write:
            _out({"ok": False, "error": "--approve-write required"})
            return 3
        out = Path(args.out)
        if out.suffix.lower() != ".png":
            raise ValueError("PNG output required")
        from .render import png_bytes
        data = png_bytes(arr)
        with out.open("xb") as f:
            f.write(data)
        report["output"] = str(out); report["sha256"] = hashlib.sha256(data).hexdigest()
    _out({"ok": True, **report})
    return 0


def _learn(args):
    from . import continuous_learning as cl
    path = Path(args.journal) if args.journal else None
    journal = cl.load_journal(path)
    if args.learn_action == "brief":
        _out({"ok": True, **cl.brief(args.task, journal, args.limit)})
        return 0
    if args.learn_action == "status":
        st = cl.status(journal)
        if not args.table:
            st.pop("table")
        _out({"ok": True, **st})
        return 0
    if args.learn_action == "next":
        _out({"ok": True, "next": [cl._lesson_card(lid, journal) for lid in cl.next_lessons(journal, args.k)]})
        return 0
    # record
    reasons = []
    if args.scores:
        outcome, reasons = cl.scorecard_outcome(cl.parse_scores(args.scores))
        if args.outcome and args.outcome != outcome:
            raise ValueError(f"--outcome {args.outcome} contradicts the scorecard ({outcome})")
        args.outcome = outcome
    if not args.outcome:
        raise ValueError("give --outcome or --scores")
    if not args.approve_write:
        _out({"ok": False, "error": "--approve-write required to update the student journal"})
        return 3
    mistakes = []
    if args.mistake or args.rule:
        if not (args.mistake and args.rule):
            raise ValueError("--mistake and --rule go together")
        mistakes.append({"mistake": args.mistake, "rule": args.rule, "triggers": args.trigger or []})
    lessons = [x.strip() for x in args.lessons.split(",") if x.strip()]
    new = cl.record(journal, args.task, lessons, args.outcome, mistakes, args.note or "")
    saved = cl.save_journal(new, path, approve_write=True)
    _out({"ok": True, "journal": saved, "jobs": new["jobs"],
          "mastery": {lid: new["mastery"][lid] for lid in dict.fromkeys(lessons)},
          "outcome": args.outcome, "weakest": reasons,
          "rules": len(new["rules"]), "next": cl.next_lessons(new, 3)})
    return 0


def handle(args):
    try:
        return _school(args) if args.pen_action == "school" else _learn(args)
    except (ValueError, OSError, PermissionError, KeyError) as exc:
        _out({"ok": False, "error": str(exc)})
        return 1


def register(actions):
    from .book_exercises import all_exercises
    from .book_school import TRACKS
    school = actions.add_parser("school", help="book school: lessons extracted from the drawing books")
    ss = school.add_subparsers(dest="school_action", required=True)
    ls = ss.add_parser("list"); ls.add_argument("--track", choices=sorted(TRACKS))
    sh = ss.add_parser("show"); sh.add_argument("lesson")
    dr = ss.add_parser("draw"); dr.add_argument("exercise", choices=sorted(all_exercises()))
    dr.add_argument("--out", required=True); dr.add_argument("--approve-write", action="store_true")
    an = ss.add_parser("analyze"); an.add_argument("kind", choices=["value-map", "palette", "hatching", "balance"])
    an.add_argument("image"); an.add_argument("--count", type=int, default=5)
    an.add_argument("--out"); an.add_argument("--approve-write", action="store_true")
    for p in (ls, sh, dr, an):
        p.set_defaults(ext_func=handle)

    learn = actions.add_parser("learn", help="student journal: brief before a job, record after it")
    ll = learn.add_subparsers(dest="learn_action", required=True)
    from .learning_units import register as register_units
    register_units(ll)
    br = ll.add_parser("brief"); br.add_argument("task"); br.add_argument("--limit", type=int, default=6)
    rc = ll.add_parser("record")
    rc.add_argument("--task", required=True)
    rc.add_argument("--lessons", required=True, help="comma separated lesson ids, e.g. FIG-07,VAL-01")
    rc.add_argument("--outcome", choices=["pass", "revise", "fail"])
    rc.add_argument("--scores", help="critic scorecard 1..10, e.g. observation=8,value=7,line=9 (sets the outcome)")
    rc.add_argument("--mistake"); rc.add_argument("--rule")
    rc.add_argument("--trigger", action="append")
    rc.add_argument("--note")
    rc.add_argument("--approve-write", action="store_true")
    st = ll.add_parser("status"); st.add_argument("--table", action="store_true")
    nx = ll.add_parser("next"); nx.add_argument("--k", type=int, default=3)
    for p in (br, rc, st, nx):
        p.add_argument("--journal", help="journal path (default ~/.red-rose/living_pen/student_journal.json)")
        p.set_defaults(ext_func=handle)
