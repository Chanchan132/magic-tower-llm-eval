import csv
import io
import json
import unittest
from itertools import product

from magic_tower_eval.rc1.engine import replay
from magic_tower_eval.rc2.engine import get
from scripts.rc2_wcr import STUDY, tables


class WcrTests(unittest.TestCase):
    def test_scores_and_checkpoint_counts(self):
        output = tables()
        for name, data in output.items():
            self.assertEqual((STUDY / name).read_text(encoding="utf-8"), data)
        cases = list(csv.DictReader(io.StringIO(output["wcr-cases.csv"])))
        self.assertEqual(len(cases), 25)
        # Cross-check the prefix counts by enumerating complete suffixes directly.
        for row in cases:
            tower = get(row["tower"])
            for field, prefix in (("first_6f_of_729", row["original_prefix"][:4]),
                                  ("first_11f_of_27", row["original_prefix"]),
                                  ("final_11f_of_27", row["final_prefix"])):
                count = sum(replay(tower, prefix + "".join(s))[1] == "win"
                            for s in product("ABC", repeat=10-len(prefix)))
                self.assertEqual(int(row[field]), count)
        scores = list(csv.DictReader(io.StringIO(output["wcr-scores.csv"])))
        self.assertEqual(len(scores), 13)
        for row in scores:
            if row["track"] == "handoff":
                self.assertEqual(row["blind_wcr_points"], "")
            elif row["model"] == "gpt-6.2-sol":
                self.assertEqual((row["blind_wcr_points"], row["final_11f_pct"]), ("0.00", "14.81"))
            elif row["model"] == "gemini-helium":
                self.assertEqual(row["blind_wcr_points"], "57.41")

            elif row["model"] == "claude-opus-5-5":
                self.assertEqual((row["blind_wcr_points"], row["final_11f_pct"]), ("0.00", "24.07"))
            elif row["model"] == "claude-sonnet-5-5":
                self.assertEqual((row["N_11f_of_27"], row["V_11f_of_27"]), ("0", ""))
                for field in ("first_6f_pct", "blind_wcr_points", "first_11f_pct", "final_11f_pct"):
                    self.assertEqual(row[field], "")

    def test_pair_coverage_and_replay(self):
        output = tables()
        cases = list(csv.DictReader(io.StringIO(output["wcr-cases.csv"])))
        self.assertTrue(all(r["evidence"] == "log" and r["optimal_win"] == "True" for r in cases))
        old = list(csv.DictReader((STUDY / "reported-routes.csv").read_text().splitlines()))
        for record in old:
            self.assertEqual(sum(all(r[k] == v for k, v in record.items()) for r in cases), 1)
        blind = [r for r in cases if r["track"] == "self"]
        self.assertEqual(len(blind), 13)
        for row in cases:
            flip = (row["first_11f_of_27"] == "0") != (row["other_threshold_wins"] == "0")
            self.assertEqual(flip, row["track"] == "handoff")
        flips = list(csv.DictReader(io.StringIO(output["threshold-flips.csv"])))
        self.assertEqual(len(flips), 28)
        self.assertEqual([f["prefix"] for f in flips if f["fixed_handoff"] == "True"], ["CAACBCA"])
        repairs = list(csv.DictReader(io.StringIO(output["blind-repairs.csv"])))
        self.assertEqual(len(repairs), 5)
        self.assertEqual(sum(r["only_5F_C_wins"] != "0" for r in repairs), 3)
        opus, = [r for r in repairs if r["model"] == "claude-opus-5-5" and r["tower"] == "N"]
        self.assertEqual((opus["nearest_edits"], opus["played_edits"]), ("5", "3"))
        self.assertEqual(json.loads(opus["wins_if_one_edit_reverted"]), {"2": 0, "5": 0, "10": 0})
        partial, = [r for r in json.loads(output["rc2-report.json"]) if r["missing"]]
        self.assertEqual(partial["model"], "claude-sonnet-5-5")
        self.assertEqual(set(partial["missing"]), {"V-self", "N-handoff", "V-handoff"})
