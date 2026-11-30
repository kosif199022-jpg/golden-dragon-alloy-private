"""Living Pen student journal: continuous learning while working.

The pen is a student. Before a drawing job it receives a brief: the book
lessons that apply, the reviews that are due and the mistake rules it must not
repeat. After the job the director records which lessons were applied and how
the examiner judged the result. Mastery moves through Leitner boxes 0..5, so a
lesson that keeps passing is reviewed less often and a failed lesson returns.

"Learning" here is an evidence-tied record kept in a private local JSON file.
It is never model retraining, never an automatic code change and never an
upload. Writing the journal needs explicit approval (approve_write=True), like
every other Red Rose write.
"""
import copy
import datetime
import json
import os
import re
from pathlib import Path

from .book_school import LESSONS, LESSON_BY_ID, lessons_for, normalize, syllabus

VERSION = "living-pen/student-journal-v1"
OUTCOMES = ("pass", "revise", "fail")
MAX_BOX = 5
MAX_HISTORY = 500
MAX_RULES = 300
MAX_TEXT = 400
MAX_JOURNAL_BYTES = 2_000_000


def default_path():
    env = os.environ.get("LIVING_PEN_JOURNAL")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".red-rose" / "living_pen" / "student_journal.json"


def empty_journal():
    return {"version": VERSION, "jobs": 0, "mastery": {}, "rules": [], "history": []}


def _text(value, name, limit=MAX_TEXT, allow_empty=False):
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text")
    value = " ".join(value.split())
    if not value and not allow_empty:
        raise ValueError(f"{name} must not be empty")
    if len(value) > limit:
        raise ValueError(f"{name} longer than {limit} characters")
    return value


def _count(value, name, hi=10**9):
    if type(value) is not int or not 0 <= value <= hi:
        raise ValueError(f"invalid {name}")
    return value


def validate_journal(journal):
    if not isinstance(journal, dict) or journal.get("version") != VERSION:
        raise ValueError("not a Living Pen student journal")
    if set(journal) != {"version", "jobs", "mastery", "rules", "history"}:
        raise ValueError("unexpected journal fields")
    jobs = _count(journal["jobs"], "jobs")
    if not isinstance(journal["mastery"], dict):
        raise ValueError("invalid mastery")
    for lid, m in journal["mastery"].items():
        if lid not in LESSON_BY_ID:
            raise ValueError(f"unknown lesson in journal: {lid}")
        if not isinstance(m, dict) or set(m) != {"box", "seen", "passes", "fails", "last_job", "due_job"}:
            raise ValueError("invalid mastery entry")
        _count(m["box"], "box", MAX_BOX)
        for k in ("seen", "passes", "fails"):
            _count(m[k], k)
        if _count(m["last_job"], "last_job") > jobs:
            raise ValueError("lesson used after last job")
        _count(m["due_job"], "due_job")
    if not isinstance(journal["rules"], list) or len(journal["rules"]) > MAX_RULES:
        raise ValueError("invalid rules")
    for r in journal["rules"]:
        if not isinstance(r, dict) or set(r) != {"mistake", "rule", "triggers", "lessons", "count", "first_job"}:
            raise ValueError("invalid rule")
        _text(r["mistake"], "mistake"); _text(r["rule"], "rule")
        if not isinstance(r["triggers"], list) or not all(isinstance(t, str) for t in r["triggers"]):
            raise ValueError("invalid triggers")
        if not isinstance(r["lessons"], list) or any(x not in LESSON_BY_ID for x in r["lessons"]):
            raise ValueError("invalid rule lessons")
        _count(r["count"], "count"); _count(r["first_job"], "first_job")
    if not isinstance(journal["history"], list) or len(journal["history"]) > MAX_HISTORY:
        raise ValueError("invalid history")
    return journal


def load_journal(path=None):
    path = Path(path) if path is not None else default_path()
    if not path.exists():
        return empty_journal()
    if path.stat().st_size > MAX_JOURNAL_BYTES:
        raise ValueError("journal exceeds 2 MB")
    return validate_journal(json.loads(path.read_text(encoding="utf-8-sig")))


def save_journal(journal, path=None, approve_write=False):
    """Atomic write of the private journal; keeps the previous copy as .bak."""
    if approve_write is not True:
        raise PermissionError("--approve-write required to update the student journal")
    validate_journal(journal)
    path = Path(path) if path is not None else default_path()
    data = json.dumps(journal, ensure_ascii=False, indent=1, sort_keys=True)
    if len(data.encode("utf-8")) > MAX_JOURNAL_BYTES:
        raise ValueError("journal exceeds 2 MB")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        f.write(data)
    if path.exists():
        os.replace(path, path.with_name(path.name + ".bak"))
    os.replace(tmp, path)
    return str(path)


def _entry(journal, lid):
    return journal["mastery"].get(lid) or {"box": 0, "seen": 0, "passes": 0, "fails": 0,
                                           "last_job": 0, "due_job": 0}


def _triggers(values):
    out = []
    for t in values or ():
        t = normalize(_text(t, "trigger", 60))
        if t and t not in out:
            out.append(t)
    if len(out) > 12:
        raise ValueError("at most 12 triggers per rule")
    return out


def record(journal, task, lessons, outcome, mistakes=(), note="", date=None):
    """Return a new journal with one finished job recorded (pure; no I/O).

    lessons: ids of the book lessons that were applied in the job.
    outcome: examiner verdict, one of pass / revise / fail.
    mistakes: iterable of {"mistake","rule","triggers"(optional list)}; each
    becomes a standing rule surfaced in later briefs whose task matches a trigger.
    """
    validate_journal(journal)
    task = _text(task, "task", 300)
    if outcome not in OUTCOMES:
        raise ValueError("outcome must be pass, revise or fail")
    if not isinstance(lessons, (list, tuple)) or not 1 <= len(lessons) <= 12:
        raise ValueError("record 1..12 applied lessons")
    ids = []
    for lid in lessons:
        if lid not in LESSON_BY_ID:
            raise ValueError(f"unknown lesson: {lid}")
        if lid not in ids:
            ids.append(lid)
    note = _text(note, "note", MAX_TEXT, allow_empty=True)
    if date is None:
        date = datetime.date.today().isoformat()
    if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise ValueError("date must be YYYY-MM-DD")
    new = copy.deepcopy(journal)
    new["jobs"] += 1
    job = new["jobs"]
    for lid in ids:
        m = _entry(new, lid)
        m["seen"] += 1
        m["last_job"] = job
        if outcome == "pass":
            m["passes"] += 1
            m["box"] = min(MAX_BOX, m["box"] + 1)
            m["due_job"] = job + 2 ** m["box"]
        elif outcome == "revise":
            m["due_job"] = job + 1
        else:
            m["fails"] += 1
            m["box"] = max(0, m["box"] - 2)
            m["due_job"] = job + 1
        new["mastery"][lid] = m
    for item in mistakes or ():
        if not isinstance(item, dict) or set(item) - {"mistake", "rule", "triggers"}:
            raise ValueError("mistake must be {mistake, rule, triggers}")
        text = _text(item.get("mistake", ""), "mistake")
        rule = _text(item.get("rule", ""), "rule")
        trig = _triggers(item.get("triggers"))
        for lid in ids:
            for t in _triggers(LESSON_BY_ID[lid]["keywords"][:2]):
                if t not in trig and len(trig) < 12:
                    trig.append(t)
        same = next((r for r in new["rules"] if r["rule"] == rule), None)
        if same:
            same["count"] += 1
            same["triggers"] = list(dict.fromkeys(same["triggers"] + trig))[:12]
            same["lessons"] = list(dict.fromkeys(same["lessons"] + ids))[:12]
        else:
            if len(new["rules"]) >= MAX_RULES:
                raise ValueError("rule book full; review and merge rules first")
            new["rules"].append({"mistake": text, "rule": rule, "triggers": trig,
                                 "lessons": ids, "count": 1, "first_job": job})
    new["history"].append({"job": job, "date": date, "task": task, "lessons": ids,
                           "outcome": outcome, "note": note,
                           "mistakes": len(list(mistakes or ()))})
    new["history"] = new["history"][-MAX_HISTORY:]
    return validate_journal(new)


# HAB-04: the examiner scores the rendered result, never the code (from the owner's motion-reel kit).
CRITERIA = {
    "observation": "النسب والزوايا مطابقة للمرجع أو للبناء",
    "value": "القيم الخمسة موجودة والشكل مقروء بالنور والضل",
    "line": "الخط واثق ومدبب ومفيش شخبطة",
    "composition": "التكوين متصمم للمقاس ومفيش منطقة ميتة",
    "readability": "مقروء على عرض الموبايل (360 بكسل)",
    "style": "ستايل واحد ودستور الألوان محترم",
    "motion": "حركة بسوستة ووزن ومتابعة، مفيش ظهور فجأة",
    "polish": "مفيش فريم فاضي ولا أثر غلط ولا حرف مقطوع",
}


def scorecard_outcome(scores):
    """Return (outcome, reasons) from 1..10 scores: pass if every score >= 8, fail if any < 6."""
    if not isinstance(scores, dict) or not scores:
        raise ValueError("scores must be a non-empty {criterion: 1..10}")
    for k, v in scores.items():
        if k not in CRITERIA:
            raise ValueError(f"unknown criterion: {k} (use {', '.join(CRITERIA)})")
        if type(v) is not int or not 1 <= v <= 10:
            raise ValueError(f"score for {k} must be 1..10")
    low = sorted((v, k) for k, v in scores.items())
    if low[0][0] < 6:
        return "fail", [k for v, k in low if v < 6]
    if low[0][0] < 8:
        return "revise", [k for v, k in low if v < 8][:3]
    return "pass", []


def parse_scores(text):
    """'observation=8,value=7' -> {'observation': 8, 'value': 7}."""
    out = {}
    for part in (text or "").split(","):
        if not part.strip():
            continue
        if "=" not in part:
            raise ValueError("scores look like observation=8,value=7")
        k, v = (x.strip() for x in part.split("=", 1))
        if not v.isdigit():
            raise ValueError(f"score for {k} must be a whole number")
        out[k] = int(v)
    return out


def due_reviews(journal):
    jobs = journal["jobs"]
    rows = [(m["box"], m["due_job"], lid) for lid, m in journal["mastery"].items()
            if m["due_job"] <= jobs + 1]
    return [lid for _, _, lid in sorted(rows)]


def next_lessons(journal, k=3):
    """Due reviews first, then unseen lessons whose prerequisites were practised."""
    validate_journal(journal)
    if type(k) is not int or not 1 <= k <= 20:
        raise ValueError("k must be 1..20")
    out = due_reviews(journal)[:k]
    seen = set(journal["mastery"])
    for lid in syllabus():
        if len(out) >= k:
            break
        if lid in seen or lid in out:
            continue
        if all(p in seen for p in LESSON_BY_ID[lid]["prereq"]):
            out.append(lid)
    return out


def _lesson_card(lid, journal, why=None):
    L = LESSON_BY_ID[lid]
    m = journal["mastery"].get(lid)
    card = {"id": lid, "title_ar": L["title_ar"], "track": L["track"],
            "box": m["box"] if m else None, "check_ar": L["check_ar"],
            "critic_ar": L["critic_ar"], "exercise": L["exercise"],
            "sources": [s["book"] + " p." + s["pages"] for s in L["sources"]]}
    if why:
        card["why"] = why
    return card


def brief(task, journal=None, limit=6):
    """Read-only pre-job brief: lessons to apply, due reviews and standing rules."""
    task = _text(task, "task", 300)
    journal = validate_journal(journal if journal is not None else empty_journal())
    if type(limit) is not int or not 1 <= limit <= 12:
        raise ValueError("limit must be 1..12")
    hits = lessons_for(task, limit=limit)
    norm = normalize(task)
    rules = [r for r in journal["rules"]
             if any(t and t in norm for t in r["triggers"])
             or any(h["id"] in r["lessons"] for h in hits)]
    rules.sort(key=lambda r: (-r["count"], r["first_job"]))
    picked = {h["id"] for h in hits}
    due = [lid for lid in due_reviews(journal) if lid not in picked][:3]
    weakest = sorted((journal["mastery"][h["id"]]["box"] if h["id"] in journal["mastery"] else -1, h["id"])
                     for h in hits)
    return {"task": task, "jobs_so_far": journal["jobs"],
            "lessons": [_lesson_card(h["id"], journal, h["why"]) for h in hits],
            "focus_lesson": weakest[0][1] if weakest else None,
            "rules": [{"rule": r["rule"], "mistake": r["mistake"], "count": r["count"]} for r in rules[:8]],
            "due_reviews": [_lesson_card(lid, journal) for lid in due],
            "next_new": next_lessons(journal, 3),
            "protocol": ["قبل الشغل: اقرا الدروس والقواعد اللي فوق وطبّقها في الخطة.",
                         "أثناء الشغل: جاوب سؤال الناقد لكل درس بدليل من الرسم نفسه.",
                         "قبل التسليم: قيّم الرسم نفسه بكارت الناقد (1..10 لكل معيار)، ومفيش تسليم إلا لما الكل يبقى 8 أو أكتر.",
                         "بعد الشغل: سجّل الدروس اللي اتطبقت والدرجات وأي غلطة بقاعدتها (pen learn record --scores ...)."],
            "scorecard": CRITERIA}


def status(journal):
    validate_journal(journal)
    rows = []
    for lid in syllabus():
        m = journal["mastery"].get(lid)
        rows.append({"id": lid, "title_ar": LESSON_BY_ID[lid]["title_ar"],
                     "box": m["box"] if m else None, "seen": m["seen"] if m else 0,
                     "due": bool(m and m["due_job"] <= journal["jobs"] + 1)})
    practised = [r for r in rows if r["box"] is not None]
    return {"jobs": journal["jobs"], "lessons_total": len(LESSONS),
            "lessons_practised": len(practised),
            "lessons_mastered": sum(1 for r in practised if r["box"] >= 4),
            "rules": len(journal["rules"]), "due": due_reviews(journal),
            "next": next_lessons(journal, 3), "table": rows}
