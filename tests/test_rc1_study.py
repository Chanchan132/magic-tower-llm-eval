"""Check the publication without inferring missing model paths from solver witnesses."""
import csv
from pathlib import Path
import unittest

from scripts.rc1_study import LABELS, STUDY, load_report, structures, verify_astra

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / STUDY


class FaultlinePublicationTests(unittest.TestCase):
    def test_report_totals_and_coverage(self):
        table = load_report(FOLDER)
        verify_astra(FOLDER, table)

        def total(track, metric):
            pairs = [map(int, table[m, track][metric].split("/")) for m in LABELS]
            return tuple(map(sum, zip(*pairs)))

        self.assertEqual(total("handoff", "wins"), (48, 48))
        self.assertEqual(total("handoff", "minimum_win"), (36, 36))
        self.assertEqual(total("handoff", "unnecessary"), (0, 12))
        for field in ("valid", "joint"):
            self.assertEqual(total("diagnosis", field), (46, 48))
        self.assertEqual(total("diagnosis", "localized"), (34, 36))
        self.assertEqual(total("diagnosis", "false_alarm"), (0, 12))
        self.assertEqual(table["claude-opus-5-5", "diagnosis"]["joint"], "6/8")
        for lang in ("", "en"):
            pages = ROOT / "docs" / lang
            board = (pages / "leaderboard/index.html").read_text(encoding="utf-8")
            for key in LABELS:
                self.assertEqual(board.count(f'data-model="{key}"'), 1)
            self.assertIn("134 / 160", board)
            self.assertIn("83.75%", board)
            home = (pages / "index.html").read_text(encoding="utf-8")
            for value in ("48/48", "36/36", "46/48"):
                self.assertIn(f"<strong>{value}</strong>", home)

    def test_distinct_prefixes_are_not_full_routes(self):
        rows = list(structures())
        self.assertEqual(len(rows), 8)
        self.assertEqual([(r["seed"], r["case"], r["two_cost_prefix_count"])
                          for r in rows if r["two_cost_prefix_count"] != 1], [(7103, "M", 2)])
        self.assertEqual(rows[0]["two_cost_full_routes"], 9)

    def test_policy_denominators(self):
        # update_archive also checks every saved row against a fresh simulation.
        with (FOLDER / "self-probe.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        public = [r for r in rows if r["group"] == "public_posthoc"]
        extra = [r for r in rows if r["group"] == "extra_0_39"]
        self.assertEqual((len(public), len(extra)), (8, 160))
        self.assertEqual(sum(r["outcome"] == "win" for r in public), 8)
        self.assertEqual(sum(r["winning_suffixes_after_7"] == "27" for r in public), 7)
        self.assertEqual(len({(int(r["seed"]), r["case"]) for r in extra}), 160)
        self.assertEqual({int(r["seed"]) for r in extra}, set(range(40)))
        self.assertEqual(sum(r["outcome"] == "win" for r in extra), 134)
        self.assertEqual(sum(all(r["outcome"] == "win" for r in extra if r["seed"] == str(s))
                             for s in range(40)), 29)
        self.assertEqual(sum(r["winning_suffixes_after_7"] == "27" for r in extra), 77)
        self.assertEqual(sum(r["winning_suffixes_after_7"] == "0" for r in extra), 16)
        partial = [r for r in extra if 0 < int(r["winning_suffixes_after_7"]) < 27]
        self.assertEqual((len(partial), sum(r["outcome"] == "win" for r in partial)), (67, 57))
