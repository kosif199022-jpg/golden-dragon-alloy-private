import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from living_pen import continuous_learning as cl

HERE = Path(__file__).resolve().parent


class JournalTests(unittest.TestCase):
    def test_leitner_cycle(self):
        j = cl.empty_journal()
        j = cl.record(j, "وقفة", ["FIG-07"], "pass", date="2026-11-30")
        self.assertEqual(j["mastery"]["FIG-07"]["box"], 1)
        self.assertEqual(j["mastery"]["FIG-07"]["due_job"], 1 + 2)
        j = cl.record(j, "وقفة", ["FIG-07"], "pass", date="2026-11-30")
        self.assertEqual(j["mastery"]["FIG-07"]["box"], 2)
        j = cl.record(j, "وقفة", ["FIG-07"], "fail", date="2026-11-30")
        m = j["mastery"]["FIG-07"]
        self.assertEqual((m["box"], m["fails"], m["due_job"]), (0, 1, 4))
        self.assertIn("FIG-07", cl.due_reviews(j))
        for _ in range(9):
            j = cl.record(j, "x", ["FIG-07"], "pass", date="2026-11-30")
        self.assertEqual(j["mastery"]["FIG-07"]["box"], cl.MAX_BOX)

    def test_record_is_pure(self):
        j = cl.empty_journal()
        cl.record(j, "t", ["OBS-01"], "pass")
        self.assertEqual(j, cl.empty_journal())

    def test_mistake_becomes_rule_and_returns_in_brief(self):
        j = cl.record(cl.empty_journal(), "بنت واقفة", ["FIG-07"], "fail",
                      [{"mistake": "الكتف والحوض متوازيين", "rule": "ميّل الحوض عكس الكتف", "triggers": ["وقفة"]}])
        j = cl.record(j, "راجل واقف", ["FIG-07"], "revise",
                      [{"mistake": "تاني", "rule": "ميّل الحوض عكس الكتف"}])
        self.assertEqual(len(j["rules"]), 1); self.assertEqual(j["rules"][0]["count"], 2)
        b = cl.brief("ارسم وقفة لولد", j)
        self.assertEqual(b["rules"][0]["rule"], "ميّل الحوض عكس الكتف")
        self.assertEqual(len(b["protocol"]), 4); self.assertIn("line", b["scorecard"])
        self.assertEqual(cl.brief("منظر طبيعي بحر", cl.empty_journal())["rules"], [])

    def test_next_lessons_respects_prereqs(self):
        j = cl.empty_journal()
        nxt = cl.next_lessons(j, 5)
        from living_pen.book_school import LESSON_BY_ID
        self.assertTrue(all(not LESSON_BY_ID[x]["prereq"] for x in nxt))

    def test_validation(self):
        j = cl.empty_journal()
        for bad in (lambda: cl.record(j, "t", [], "pass"), lambda: cl.record(j, "t", ["NOPE"], "pass"),
                    lambda: cl.record(j, "t", ["OBS-01"], "great"), lambda: cl.record(j, "", ["OBS-01"], "pass"),
                    lambda: cl.record(j, "t", ["OBS-01"], "pass", date="30/11/2026"),
                    lambda: cl.record(j, "t", ["OBS-01"], "pass", [{"mistake": "m"}])):
            with self.assertRaises(ValueError):
                bad()
        with self.assertRaises(ValueError):
            cl.validate_journal(dict(j, extra=1))

    def test_save_needs_approval_and_keeps_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "j.json"
            j = cl.record(cl.empty_journal(), "t", ["OBS-01"], "pass")
            with self.assertRaises(PermissionError):
                cl.save_journal(j, p)
            self.assertFalse(p.exists())
            cl.save_journal(j, p, approve_write=True)
            cl.save_journal(cl.record(j, "t2", ["OBS-01"], "pass"), p, approve_write=True)
            self.assertEqual(cl.load_journal(p)["jobs"], 2)
            self.assertEqual(json.loads((Path(d) / "j.json.bak").read_text())["jobs"], 1)

    def test_default_path_is_private(self):
        old = os.environ.pop("LIVING_PEN_JOURNAL", None)
        try:
            self.assertIn(".red-rose", str(cl.default_path()))
        finally:
            if old is not None:
                os.environ["LIVING_PEN_JOURNAL"] = old


class LearnCliTests(unittest.TestCase):
    def test_brief_record_status(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, LIVING_PEN_JOURNAL=os.path.join(d, "j.json"))
            def run(*a):
                p = subprocess.run([sys.executable, str(HERE / "rose.py"), "pen", "learn", *a], cwd=HERE,
                                   capture_output=True, text=True, env=env, timeout=120)
                return p.returncode, json.loads(p.stdout)
            code, b = run("brief", "ظلل كورة")
            self.assertEqual(code, 0); self.assertEqual(b["lessons"][0]["id"], "VAL-01")
            rec = ("record", "--task", "كورة", "--lessons", "VAL-01", "--outcome", "pass")
            code, _ = run(*rec)
            self.assertEqual(code, 3); self.assertFalse(os.path.exists(env["LIVING_PEN_JOURNAL"]))
            code, r = run(*rec, "--approve-write")
            self.assertEqual(code, 0); self.assertEqual(r["mastery"]["VAL-01"]["box"], 1)
            code, s = run("status")
            self.assertEqual((s["jobs"], s["lessons_practised"]), (1, 1))
            code, r = run("record", "--task", "x", "--lessons", "VAL-01", "--outcome", "pass",
                          "--mistake", "m", "--approve-write")
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()


class ScorecardTests(unittest.TestCase):
    def test_outcomes(self):
        self.assertEqual(cl.scorecard_outcome({"line": 9, "value": 8}), ("pass", []))
        self.assertEqual(cl.scorecard_outcome({"line": 9, "value": 7}), ("revise", ["value"]))
        self.assertEqual(cl.scorecard_outcome({"line": 5, "value": 9})[0], "fail")
        for bad in ({}, {"vibes": 9}, {"line": 11}, {"line": "9"}):
            with self.assertRaises(ValueError):
                cl.scorecard_outcome(bad)

    def test_parse(self):
        self.assertEqual(cl.parse_scores("line=8, value=7"), {"line": 8, "value": 7})
        with self.assertRaises(ValueError):
            cl.parse_scores("line:8")

    def test_cli_scores_set_outcome(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, LIVING_PEN_JOURNAL=os.path.join(d, "j.json"))
            p = subprocess.run([sys.executable, str(HERE / "rose.py"), "pen", "learn", "record", "--task", "t",
                                "--lessons", "STY-03", "--scores", "style=9,composition=7", "--approve-write"],
                               cwd=HERE, capture_output=True, text=True, env=env, timeout=120)
            r = json.loads(p.stdout)
            self.assertEqual((r["outcome"], r["weakest"]), ("revise", ["composition"]))
            p = subprocess.run([sys.executable, str(HERE / "rose.py"), "pen", "learn", "record", "--task", "t",
                                "--lessons", "STY-03", "--scores", "style=9", "--outcome", "fail", "--approve-write"],
                               cwd=HERE, capture_output=True, text=True, env=env, timeout=120)
            self.assertEqual(p.returncode, 1)
