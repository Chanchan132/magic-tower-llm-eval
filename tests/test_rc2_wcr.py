import csv
import io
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
        self.assertEqual(len(cases), 20)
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
        self.assertEqual(len(scores), 10)
        for row in scores:
            if row["track"] == "handoff":
                self.assertEqual(row["blind_wcr_points"], "")
            elif row["model"] == "gpt-6.2-sol":
                self.assertEqual((row["blind_wcr_points"], row["final_11f_pct"]), ("0.00", "14.81"))
            elif row["model"] == "gemini-helium":
                self.assertEqual(row["blind_wcr_points"], "57.41")
