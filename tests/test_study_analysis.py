"""The paired-replay claims on Pages must be reproducible from the pilots."""
from collections import Counter
import csv
import json
from itertools import permutations
import unittest

from scripts.study_analysis import repair_options, transfer
from scripts.update_archive import ROOT


class StudyAnalysisTests(unittest.TestCase):
    def test_historical_headlines(self):
        runs = json.loads((ROOT / "docs/models/runs.json").read_text(encoding="utf-8"))
        def outcomes(version):
            return Counter((r["outcome"] == "通關", sum(m.startswith("R") for m in r["moves"]))
                           for r in runs if r["v"] == version)
        self.assertEqual(outcomes("v0.9"), {(True, 0): 42, (True, 1): 2, (False, 1): 4})
        self.assertEqual(outcomes("v0.10"), {(True, 0): 8, (True, 1): 1, (False, 0): 1})
        fog = Counter((r["tower"], sum(m.startswith("R") for m in r["moves"]))
                      for r in runs if r["v"] == "v0.11" and r["outcome"] == "通關")
        self.assertEqual(fog, {("鐵脊塔", 0): 8, ("雙鑰塔", 1): 8, ("鎖匣塔", 2): 8})
        bell = [r for r in runs if r["v"] == "v0.12" and r["outcome"] == "通關"]
        latest = Counter(r["tower"] for r in bell if r["mode"] == "11F 接盤" and r["hit"])
        self.assertEqual(latest, {"rebalance": 3, "reduce": 7})
        self.assertEqual(sum(r.get("directBefore") is True for r in bell if r["mode"] == "1F 盲玩"), 2)

    def replays(self, version, cases):
        page = ROOT / "docs" / "experiments" / version
        with (page / "replay.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        models = {r["model"] for r in rows}
        self.assertEqual(len(models), 7)
        self.assertCountEqual(
            [(r["model"], r["source"], r["destination"]) for r in rows],
            [(m, a, b) for m in models for a, b in permutations(cases, 2)],
        )
        return rows

    def test_risk_transfers_all_guaranteed(self):
        for row in self.replays("v0.13", "AB"):
            self.assertEqual((row["won"], row["plan_probability"]), ("True", "1"))

    def test_timing_transfers_separate_seed_outcome_from_preservation(self):
        for row in self.replays("v0.13r1", "KMQ"):
            with self.subTest(source=row["source_log"], destination=row["destination"]):
                if row["source"] == "M":
                    self.assertEqual(row["won"], "False")
                    self.assertEqual(row["plan_probability"], "2243/160000")
                    self.assertEqual(row["safe_and_preserved"], "False")
                else:
                    self.assertEqual((row["won"], row["plan_probability"]), ("True", "1"))
                    self.assertEqual(int(row["target"]) - int(row["kept"]),
                                     3 if row["destination"] == "M" else 0)
                    self.assertEqual(row["safe_and_preserved"], str(row["destination"] != "M"))

    def test_only_complete_replays_count(self):
        with self.assertRaisesRegex(ValueError, "did not reach"):
            transfer("M", 7148, ("C",))

    def test_guaranteed_endings_after_fixed_6f_9f_choices(self):
        for case in "KQ":
            with self.subTest(case=case):
                self.assertEqual(len(repair_options(case, "0 2 0")), 9)
                self.assertEqual(repair_options(case, "1 1 0"), ["AB"])
