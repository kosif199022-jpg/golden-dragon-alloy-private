"""V77 `rose.py pen-science`: the Living Pen science library (math & physics as measured modules).

selftest        run every module's measured guarantees (exit 1 if any fails)
lessons         list the lessons the pen learned (id, branch, module, use)
lesson <id>     one lesson in full: equation, source, function, pen use, critic question, how it is measured
find <words>    lessons whose text matches the words (Arabic or English)
Read-only; prints JSON."""
from __future__ import annotations
import json


def handle(a):
    from living_pen import science
    if a.action == "selftest":
        r = science.selftest()
        print(json.dumps(r, ensure_ascii=False, indent=1 if a.pretty else None, default=float))
        return 0 if r["all_ok"] else 1
    data = science.lessons()
    rows = data["lessons"]
    if a.action == "lessons":
        out = [{k: l[k] for k in ("id", "branch", "module", "pen_use")} for l in rows]
    elif a.action == "lesson":
        out = next((l for l in rows if l["id"] == a.query or l["id"].split("_")[0] == a.query), None)
        if out is None:
            print(json.dumps({"error": "unknown lesson", "query": a.query}, ensure_ascii=False))
            return 2
    else:
        words = [w.lower() for w in (a.query or "").split()]
        out = [l for l in rows if words and all(w in json.dumps(l, ensure_ascii=False).lower() for w in words)]
    print(json.dumps(out, ensure_ascii=False, indent=1 if a.pretty else None))
    return 0


def register(sub):
    p = sub.add_parser("pen-science", help="V77 Living Pen science library: math/physics lessons as measured modules (read-only)")
    p.add_argument("action", choices=["selftest", "lessons", "lesson", "find"])
    p.add_argument("query", nargs="?", default="")
    p.add_argument("--pretty", action="store_true")
    p.set_defaults(ext_func=handle)
