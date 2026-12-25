"""Cross-check the numbers surfaced on the EX pages against published CSVs."""
import csv
import json
from pathlib import Path
from statistics import mean
import unittest

ROOT = Path(__file__).resolve().parents[1]


def records(name):
    with (ROOT / "reports" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def towers(name):
    return [r for r in records("rc6-ex/" + name + ".csv") if r["group"] != "RC5_example"]


class ExStudies(unittest.TestCase):
    def test_rc5_keep_rewind_and_keep_route_are_distinct(self):
        cases = records("rc5-4259/ex/cases.csv")
        winners = [r for r in cases if r["result"] == "win"]
        self.assertEqual(len({(r["tower"], r["final"]) for r in winners}), 13)
        self.assertEqual(sum(int(r["minus1_hp"]) for r in winners), 21)
        weak = records("rc5-4259/ex/weaker.csv")
        self.assertEqual(len(weak), 28)
        for tower, size, still_live in (("A", 11, 11), ("B", 17, 13)):
            group = [r for r in weak if r["tower"] == tower]
            self.assertEqual(len(group), size)
            self.assertEqual(sum(int(r["weak_wins_same_rewind"]) > 0 for r in group), still_live)
        lost = {(r["model"], r["condition"]): int(r["weak_wins_same_floor"]) for r in weak
                if r["weak_wins_same_rewind"] == "0"}
        self.assertEqual(lost, {("gpt-6.1-terra", "Hint+"): 12, ("gpt-6.2-sol", "Hint+"): 16,
                                ("gemini-4-hydrogen", "Full"): 0, ("gpt-6.1-terra", "Full"): 0})
        data = (ROOT / "docs/leaderboard/rc5/data.js").read_text(encoding="utf-8")
        runs = json.loads(data.split("window.RC5 = ")[1].rstrip(";\n"))["runs"]
        self.assertEqual(sum(r["weak_routes"] is None for r in runs), 8)
        self.assertEqual(sum(r["weak_routes"] == 0 for r in runs), 4)
        for i, side, count in [(5, "A", 1), (20, "B", 9)]:
            run = runs[i]
            self.assertEqual((run["model"], run["condition"], run["tower"], run["weak_routes"]),
                             ("gpt-6.2-sol", "Full", side, count))

    def test_rc6_tower_counts_exclude_rc5_and_check_selection(self):
        routes = towers("routes")
        self.assertEqual(len({(r["seed"], r["side"]) for r in routes}), 320)
        self.assertEqual([sum(r["none"] == "0" and r["side"] == side for r in routes)
                          for side in "AB"], [104, 160])
        raw = records("rc6-ex/unscreened.csv")
        ordinary = [r for r in raw if r["side"] == "B" and int(r["none"])]
        self.assertEqual((len(raw), len(ordinary), min(int(r["wins"]) for r in ordinary)),
                         (4084, 783, 4390))
        self.assertTrue(all(r["admitted"] == "0" for r in ordinary))
        flips = [r for r in towers("offers") if int(r["y_only"]) and int(r["n_only"])]
        self.assertEqual(len(flips), 83)
        self.assertEqual({(r["event"], r["side"]) for r in flips}, {("Drug", "B")})
        demo = records("rc6-ex/example.csv")
        self.assertEqual([(r["allocation"], r["drug"], r["end_hp"]) for r in demo if int(r["wins"])],
                         [("P 1 5", "Y", "3"), ("P 2 4", "N", "2")])

    def test_both_languages_report_equal_tower_weights(self):
        variants = towers("variants")
        for lang in ("", "en"):
            board = ROOT / "docs" / lang / "leaderboard"
            page = (board / "rc6/index.html").read_text(encoding="utf-8")
            self.assertIn("82.5%", page)
            for name in ("Prayer", "Drug", "Barrier", "all"):
                for side in "AB":
                    matching = [r for r in variants if r["side"] == side
                                and r["scenario"] == "minus1_" + name]
                    self.assertEqual(len(matching), 160)
                    retention = mean(int(r["kept_prefixes"]) / int(r["base_prefixes"]) for r in matching)
                    self.assertIn("100%" if retention == 1 else f"{retention:.2%}", page)
            self.assertIn("24 / 28", (board.parent / "index.html").read_text(encoding="utf-8"))
            self.assertIn('id="ex-balance"', (board / "rc5/index.html").read_text(encoding="utf-8"))
