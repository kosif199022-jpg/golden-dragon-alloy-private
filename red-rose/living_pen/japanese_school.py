"""Bounded Japanese/Arabic command notation for native Living Pen motion.

Original adapter inspired by educational turtle languages, not an interpreter
for Dolittle, Nadesiko, Produire, DNCL or Tonyu.
"""
from copy import deepcopy

ALIASES = {
    "歩く": "move", "進む": "move", "前進": "move",
    "右回り": "right", "右回転": "right", "左回り": "left", "左回転": "left",
    "ペンを上げる": "up", "ペンを下ろす": "down",
    "筆圧": "pressure", "色": "color", "線幅": "width", "速度": "speed",
    "繰り返す": "repeat", "كرر": "repeat", "يمين": "right", "يسار": "left",
}
ARITY = {"move": 1, "turn": 1, "right": 1, "left": 1, "up": 0, "down": 0,
         "pressure": 1, "color": 1, "width": 1, "speed": 1}
ARABIC = {"امشي": "move", "لف": "turn", "ارفع": "up", "انزل": "down",
          "ضغط": "pressure", "لون": "color", "عرض": "width", "سرعة": "speed"}

def expand(commands):
    """Expand a strict JSON command tree; no eval, foreign runtime or I/O."""
    out = []
    def visit(block, depth):
        if depth > 6 or not isinstance(block, list) or not 1 <= len(block) <= 1024:
            raise ValueError("invalid block or nesting")
        for row in block:
            if not isinstance(row, list) or not row or not isinstance(row[0], str):
                raise ValueError("invalid command")
            op = ALIASES.get(row[0], ARABIC.get(row[0], row[0]))
            args = row[1:]
            if op == "repeat":
                if len(args) != 2 or type(args[0]) is not int or not 1 <= args[0] <= 64:
                    raise ValueError("repeat requires 1..64 and a block")
                for _ in range(args[0]):
                    visit(args[1], depth + 1)
                continue
            if op not in ARITY or len(args) != ARITY[op]:
                raise ValueError("unknown command or invalid arity")
            if len(out) >= 1024:
                raise ValueError("expanded command budget exceeded")
            if op in ("left", "right"):
                value = args[0]
                if type(value) not in (int, float) or not 0 <= value <= 3600:
                    raise ValueError("invalid rotation")
                out.append(["turn", -value if op == "left" else value])
            else:
                out.append([op, *deepcopy(args)])
    visit(commands, 0)
    return out

def japanese_plan(commands, width=512, height=512, start=None):
    from .motion_school import motion_plan
    return motion_plan(expand(commands), width, height, start)
