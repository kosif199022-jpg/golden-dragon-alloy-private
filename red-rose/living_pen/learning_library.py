"""Local immutable Living Pen lesson library. Cards are evidence candidates, never commands."""
import json
import re
from pathlib import Path
from . import learning_units as units

KEY = re.compile(r"[0-9a-f]{64}")

def root(path):
    p = Path(path)
    if p.is_symlink() or not p.is_dir():
        raise ValueError("existing non-symlink library directory required")
    return p

def load(path, key):
    if not isinstance(key, str) or not KEY.fullmatch(key):
        raise ValueError("invalid lesson digest")
    file = root(path) / (key + ".json")
    if file.is_symlink():
        raise ValueError("symlink lesson rejected")
    card = units.read_card(file)
    if units.digest(card) != key:
        raise ValueError("lesson digest mismatch")
    return card

def remember(path, card, approved=False):
    if not approved:
        raise PermissionError("--approve-write required")
    p = root(path)
    key = units.digest(card)
    file = p / (key + ".json")
    try:
        units.write_new(file, card, approved=True)
        added = True
    except FileExistsError:
        load(p, key)
        added = False
    return {"sha256": key, "id": card["id"], "added": added, "state": "candidate"}

def catalog(path):
    rows = []
    for file in sorted(root(path).iterdir()):
        if file.suffix != ".json" or not KEY.fullmatch(file.stem):
            continue
        if len(rows) >= 10000:
            raise ValueError("library exceeds 10000 indexed cards")
        card = load(path, file.stem)
        rows.append({"id": card["id"], "sha256": file.stem,
                     "goal": card["goal"], "source": card["source"]["title"],
                     "state": "candidate"})
    return rows

def handle(args):
    try:
        if args.learn_action == "remember":
            result = remember(args.library, units.read_card(args.card) if args.card else units.TOON,
                              args.approve_write)
        elif args.learn_action == "library":
            result = catalog(args.library)
        else:
            result = units.model(load(args.library, args.digest), args.variant)
            units.write_new(args.out, result, args.approve_write)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except PermissionError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 3
    except (ValueError, OSError, TypeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1

def register(actions):
    p = actions.add_parser("remember", help="store a reviewed lesson candidate without overwriting")
    p.add_argument("--library", required=True); p.add_argument("--card")
    p.add_argument("--approve-write", action="store_true"); p.set_defaults(ext_func=handle)
    p = actions.add_parser("library", help="list verified local lesson digests")
    p.add_argument("--library", required=True); p.set_defaults(ext_func=handle)
    p = actions.add_parser("replay-lesson", help="compile a stored lesson with an implemented native model")
    p.add_argument("--library", required=True); p.add_argument("--digest", required=True)
    p.add_argument("--variant", type=int, choices=(0,1,2), default=0)
    p.add_argument("--out", required=True); p.add_argument("--approve-write", action="store_true")
    p.set_defaults(ext_func=handle)
