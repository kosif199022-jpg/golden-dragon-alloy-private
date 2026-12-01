"""Evidence-bound learning units for Living Pen: study, practice, model, invent.

A source is interpreted by a reviewer/agent into an original lesson card; this
module validates and stores the card, not an autonomous PDF or AI trainer.
Models are bounded native scene recipes. An idea is not proof of mastery.
"""
import argparse
import hashlib
import json
from pathlib import Path

FIELDS = ("id", "source", "goal", "lesson", "directions", "exercise", "ink",
          "animation", "model", "acceptance", "innovations")
SOURCE_FIELDS = ("title", "locator", "rights")
TOON = {
    "id": "toon-ink-01",
    "source": {"title": "TOON Guide, owner-provided 2026-12-01",
               "locator": "pp. 3-5: line, finish, animation and reproducibility",
               "rights": "Original summary and original procedural demonstration; no source art"},
    "goal": "رسم حبر مرن ثابت الهوية أثناء الحركة",
    "lesson": "سمك الخط يتغير مع الضغط؛ تثبيت بذرة كل ضربة يقلل الوميض العشوائي.",
    "directions": ["اعزل الأجزاء على طبقات", "أعد استعمال هوية الضربة أثناء الحركة",
                   "اختبر لقطة قصيرة قبل إنتاج العمل"],
    "exercise": "ارسم منحنى بحبر متغير السمك ثم حركه وقارن الإطار الأول بالأخير.",
    "ink": "toon",
    "animation": "translation; fixed stroke identity",
    "model": "toon-study",
    "acceptance": ["same frame and seed yield identical pixels",
                   "motion changes successive poses", "independent visual review"],
    "innovations": ["warm-paper ink study", "cool-night ink study", "two-layer parallax study"]
}

def _string(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise ValueError("expected nonempty bounded text")
    return value

def validate(card):
    if not isinstance(card, dict) or set(card) != set(FIELDS):
        raise ValueError("learning unit fields mismatch")
    ident = _string(card["id"])
    if len(ident)>64 or not all(c.isascii() and (c.isalnum() or c in "-_") for c in ident):
        raise ValueError("invalid unit ID")
    source = card["source"]
    if not isinstance(source, dict) or set(source) != set(SOURCE_FIELDS):
        raise ValueError("source title, locator and rights required")
    for v in source.values():
        _string(v)
    for k in ("goal", "lesson", "exercise", "ink", "animation", "model"):
        _string(card[k])
    for k in ("directions", "acceptance", "innovations"):
        v = card[k]
        if not isinstance(v, list) or not 1 <= len(v) <= 32:
            raise ValueError("nonempty bounded list required: "+k)
        for item in v:
            _string(item)
    return card

def digest(card):
    return hashlib.sha256(json.dumps(validate(card),ensure_ascii=False,
        sort_keys=True,separators=(",",":")).encode()).hexdigest()

def read_card(path):
    p = Path(path)
    if not p.is_file() or p.stat().st_size > 128000:
        raise ValueError("bounded local JSON card required")
    return validate(json.loads(p.read_text(encoding="utf-8-sig")))

def write_new(path, value, approved=False):
    if not approved:
        raise PermissionError("--approve-write required")
    p = Path(path)
    if p.suffix.lower() != ".json":
        raise ValueError("JSON output required")
    raw = json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)
    with p.open("x",encoding="utf-8") as out:
        out.write(raw+"\n")
    return str(p)

def study(card):
    validate(card)
    return {"unit":card,"sha256":digest(card),"state":"candidate",
            "mastery":"not assessed","native_model_available":card["model"]=="toon-study"}

def model(card, variant=0):
    validate(card)
    if card["model"]!="toon-study" or card["ink"]!="toon":
        raise ValueError("no native demonstration implemented for this unit")
    if type(variant) is not int or variant not in (0,1,2):
        raise ValueError("variant must be 0, 1 or 2")
    palettes=[([246,233,208],[46,27,21]),([22,33,53],[220,173,139]),([227,235,224],[64,83,77])]
    bg,ink=palettes[variant]
    strokes=[{"id":"arc","points":[[14,24],[32,12],[58,30],[82,18],[104,35]],
              "medium":"toon","radius":3,"color":ink,"travel":[0,16]}]
    layers=[{"id":"foreground","strokes":strokes,"depth":1}]
    if variant==2:
        layers.insert(0,{"id":"background","depth":0,"strokes":[{"id":"second",
             "points":[[10,62],[44,52],[84,66],[110,50]],"color":[132,153,140],
             "medium":"toon","radius":2,"travel":[4,0]}]})
    return {"version":1,"width":120,"height":96,"fps":12,"frames":24,"seed":17,
            "background":bg,"layers":layers,"toon_finish":0.15}

def handle(args):
    try:
        card=read_card(args.card) if args.card else TOON
        if args.learn_action=="study":
            result=study(card)
            if args.out:
                write_new(args.out,result,args.approve_write)
        else:
            result=model(card,args.variant)
            write_new(args.out,result,args.approve_write)
        print(json.dumps(result,ensure_ascii=False));return 0
    except PermissionError as exc:
        print(json.dumps({"ok":False,"error":str(exc)}));return 3
    except (ValueError,OSError,TypeError) as exc:
        print(json.dumps({"ok":False,"error":str(exc)}));return 1

def register(actions):
    p=actions.add_parser("study",help="validate a source-derived lesson, exercise, goal and invention card")
    p.add_argument("--card");p.add_argument("--out");p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
    p=actions.add_parser("model",help="compile a learning unit into an original native animated exercise")
    p.add_argument("--card");p.add_argument("--variant",type=int,choices=(0,1,2),default=0)
    p.add_argument("--out",required=True);p.add_argument("--approve-write",action="store_true")
    p.set_defaults(ext_func=handle)
    from .learning_library import register as register_library
    register_library(actions)
