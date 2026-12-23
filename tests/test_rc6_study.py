"""Check the redacted RC6 release without installing the prototype branch."""
import csv
import json
import unittest
from collections import Counter
from pathlib import Path

from scripts import rc6_study

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'reports/rc6-4259'


def table(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return row["model"], row["tower"], row["condition"]


class RC6Study(unittest.TestCase):
    def test_redacted_trace_and_questions(self):
        cases = {key(r): r for r in table("cases.csv")}
        runs = json.loads((DATA / "runs.json").read_text(encoding="utf-8"))
        traces = table("traces.csv")
        self.assertEqual((len(cases), len(runs), len(traces)), (20, 20, 375))
        self.assertEqual(sum(t["accepted"] == "0" for t in traces), 4)
        for run in runs:
            case = cases[key(run)]
            trace = [r for r in traces if key(r) == key(run)]
            self.assertEqual([r["command"] for r in trace], run["commands"])
            self.assertEqual([int(r["step"]) for r in trace], list(range(1, len(trace)+1)))
            self.assertEqual((case["result"], case["hp"]), (trace[-1]["status"], trace[-1]["hp"]))
            for r in trace:
                self.assertEqual(r["command"] == "INVALID", r["accepted"] == "0")
            queries = [r["slot"] + " " + r["command"] for r in trace if r["command"].startswith("ASK ")]
            self.assertEqual(queries, case["questions"].split("|"))
            self.assertEqual(len(queries), 3)
            self.assertEqual(run["commands"].count("ASK BOSS"), 1)

    def test_first_questions_in_the_public_summary(self):
        first = Counter(case["questions"].split("|")[0].split(" ", 1)[1]
                        for case in table("cases.csv"))
        self.assertEqual(first, {"ASK BOSS": 13, "ASK DRUG WHEN": 6, "ASK BARRIER WHEN": 1})

    def test_paired_outcomes_and_repair_costs(self):
        for group, results, asked in [
            ("Menu-3", (7, 5, 2), (19, 6, 4, 7)),
            ("Effect", (10, 7, 3), (25, 9, 2, 8)),
        ]:
            cases = [r for r in table("cases.csv") if r["condition"] == group]
            self.assertEqual((sum(r["result"] == "win" for r in cases),
                              sum(r["optimal"] == "True" for r in cases),
                              sum(r["direct"] == "True" for r in cases)), results)
            q = [s.split(" ", 1) for r in cases for s in r["questions"].split("|")]
            counts = Counter(x[1] for x in q)
            self.assertEqual((sum(x[0] == "1" for x in q), counts["ASK DRUG WHEN"],
                              counts["ASK PRAYER WHEN"], counts["ASK BARRIER WHEN"]), asked)
            self.assertEqual(sum(r["optimal"] == "True" and r["tower"] == "B" for r in cases), 5)
        effect = [r for r in table("cases.csv") if r["condition"] == "Effect" and r["tower"] == "A"]
        self.assertEqual(len({r["final"] for r in effect}), 1)
        self.assertEqual({(r["hp"], r["ability"]) for r in effect}, {("1", "Drug")})
        costs = sorted(tuple(int(r[f]) for f in ("edits", "minimum_edits", "replay", "minimum_replay"))
                       for r in effect)
        self.assertEqual(costs, [(0, 0, 0, 0), (1, 1, 2, 2), (2, 2, 7, 6), (3, 3, 7, 6), (4, 3, 7, 6)])

    def test_one_shared_fight_and_five_repair_probes(self):
        probes = table("counterfactuals.csv")
        self.assertEqual(len(probes), 10)
        for name, expected in [("base", (19, 3, 11, 1, 100, 1, 99)),
                               ("boss_hit_plus_1", (20, 4, 9, 0, 20, 0, 20))]:
            rows = [r for r in probes if r["scenario"] == name]
            self.assertEqual({r["model"] for r in rows}, set(rc6_study.MODELS))
            for r in rows:
                self.assertEqual(tuple(int(r[f]) for f in ("boss_hit", "damage", "counters_taken",
                                 "fixed_hp", "tower_wins", "drug_wins", "prayer_wins")), expected)
                if name != "base":
                    self.assertTrue(r["witness"].startswith("R2 "))
                    self.assertEqual(r["witness_ex"], "Prayer")
                    self.assertGreater(int(r["witness_hp"]), 0)

    def test_both_pages_show_all_pairs(self):
        for locale in ("", "en"):
            page = (ROOT / "docs" / locale / "leaderboard/rc6/index.html").read_text(encoding="utf-8")
            for anchor in ("pairs", "repair-cost", "plus-one", "census", "queries"):
                self.assertEqual(page.count(f'id="{anchor}"'), 1)
            self.assertEqual(page.count('class="p-case"'), 10)
            self.assertIn(rc6_study.costs(ROOT), page)
            if not locale:
                self.assertIn(rc6_study.pairs(ROOT), page)
