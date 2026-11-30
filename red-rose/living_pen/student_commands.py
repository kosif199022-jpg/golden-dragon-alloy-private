"""CLI for the book school and the student journal.

pen school list [--track T]          syllabus of book lessons
pen school show <LESSON-ID>          one lesson card with book page refs
pen school draw <exercise> --out x.png --approve-write
pen learn brief "<task>"             read-only pre-job brief
pen learn record --task ... --lessons A,B --outcome pass|revise|fail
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
    image = render_spec(spec)
    data = png_bytes(image)
    with out.open("xb") as f:
        f.write(data)
    _out({"ok": True, "output": str(out), "sha256": hashlib.sha256(data).hexdigest(), "report": report})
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
          "rules": len(new["rules"]), "next": cl.next_lessons(new, 3)})
    return 0


def handle(args):
    try:
        return _school(args) if args.pen_action == "school" else _learn(args)
    except (ValueError, OSError, PermissionError, KeyError) as exc:
        _out({"ok": False, "error": str(exc)})
        return 1


def register(actions):
    from .book_exercises import NATIVE
    from .book_school import TRACKS
    school = actions.add_parser("school", help="book school: lessons extracted from the drawing books")
    ss = school.add_subparsers(dest="school_action", required=True)
    ls = ss.add_parser("list"); ls.add_argument("--track", choices=sorted(TRACKS))
    sh = ss.add_parser("show"); sh.add_argument("lesson")
    dr = ss.add_parser("draw"); dr.add_argument("exercise", choices=sorted(NATIVE))
    dr.add_argument("--out", required=True); dr.add_argument("--approve-write", action="store_true")
    for p in (ls, sh, dr):
        p.set_defaults(ext_func=handle)

    learn = actions.add_parser("learn", help="student journal: brief before a job, record after it")
    ll = learn.add_subparsers(dest="learn_action", required=True)
    br = ll.add_parser("brief"); br.add_argument("task"); br.add_argument("--limit", type=int, default=6)
    rc = ll.add_parser("record")
    rc.add_argument("--task", required=True)
    rc.add_argument("--lessons", required=True, help="comma separated lesson ids, e.g. FIG-07,VAL-01")
    rc.add_argument("--outcome", required=True, choices=["pass", "revise", "fail"])
    rc.add_argument("--mistake"); rc.add_argument("--rule")
    rc.add_argument("--trigger", action="append")
    rc.add_argument("--note")
    rc.add_argument("--approve-write", action="store_true")
    st = ll.add_parser("status"); st.add_argument("--table", action="store_true")
    nx = ll.add_parser("next"); nx.add_argument("--k", type=int, default=3)
    for p in (br, rc, st, nx):
        p.add_argument("--journal", help="journal path (default ~/.red-rose/living_pen/student_journal.json)")
        p.set_defaults(ext_func=handle)
