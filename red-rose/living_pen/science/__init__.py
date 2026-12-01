"""Living Pen Science Library (V77): math & physics turned into executable, measured pen modules.

Each module is original code (numpy only) built from the *theory* in public/free or standard references;
no book text is copied or redistributed. `selftest()` in every module measures its guarantees, and
LESSONS.json records what the pen learned: equation, source, function, use in the pen and the critic
question to answer before delivery. CLI: `rose.py pen-science selftest|lessons|lesson <id>`.
"""
from __future__ import annotations
import importlib
import json
from pathlib import Path

MODULES = ("integrators", "verlet_rope", "ik", "gait", "rain", "optics", "curves", "randomness",
           "ink_fluid", "space3d")
LESSONS_PATH = Path(__file__).with_name("LESSONS.json")


def lessons():
    return json.loads(LESSONS_PATH.read_text(encoding="utf-8"))


def selftest():
    report, ok = {}, True
    for name in MODULES:
        r = importlib.import_module(f"{__name__}.{name}").selftest()
        report[name] = r
        ok = ok and bool(r["ok"])
    data = lessons()
    missing = [l["id"] for l in data["lessons"] if l["module"] not in MODULES]
    report["lessons"] = {"count": len(data["lessons"]), "unknown_module": missing}
    report["all_ok"] = ok and not missing
    return report
