"""Regression checks on the published two-seed experiment and its interactive example."""
from collections import Counter
from pathlib import Path
import unittest

from magic_tower_eval.rc4 import engine as e
from scripts import rc4_study as publication

ROOT = Path(__file__).resolve().parents[1]


class PublishedRC4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.logs = publication.load(ROOT / publication.STUDY / "logs")
        cls.files, cls.rows, cls.b2 = publication.outputs(ROOT)

    def test_coverage_and_official_scores(self):
        self.assertEqual(Counter(r["seed"] for r in self.logs), {4203: 110, 4259: 110})
        self.assertEqual(len({r["checksum"] for r in self.logs}), 220)
        self.assertEqual(len(self.rows), 15)
        for row in self.rows[:5]:
            self.assertEqual(row["seed"], "all")
            astra = row["model"] == "gpt-6.3-astra"
            self.assertEqual(row["optimal"], "27/28" if astra else "28/28")
            self.assertEqual(row["both_objectives"], "3/4" if astra else "4/4")
            self.assertEqual(row["matched_towers"], "4/4")
            self.assertEqual(row["mirrors"], "4/4")
            self.assertEqual(row["diagnosis"], "8/8")
            self.assertEqual(row["simulation"], "7/8" if row["model"] == "gemini-4-hydrogen" else "8/8")

    def test_blind_and_repair_opportunities(self):
        games = [r["scores"] for r in self.logs if r["track"] == "self"]
        repairs = [s for s in games if not s["profile"]["forward"]]
        self.assertEqual((len(games), len(repairs)), (20, 17))
        self.assertTrue(all(s["optimal_win"] for s in games))
        self.assertTrue(all(s["first_valid_11"].startswith("R") and
                            s["intervening_actions"] == 0 for s in repairs))
        self.assertEqual(sum(s["direct_win"] for s in games), 3)

    def test_rewind_does_not_guarantee_execution(self):
        pick = [r for r in self.logs if r["seed"] == 4203 and r["tower"] == "B2"
                and r["track"] == "handoff"]
        for goal, first in (("edits", "R1 B"), ("replay", "R4 B")):
            group = [r for r in pick if r["objective"] == goal]
            self.assertEqual(len(group), 5)
            self.assertTrue(all(r["scores"]["first_valid_11"] == first and
                                r["scores"]["rewind_kept_optimum"] for r in group))
        self.assertEqual([p for p in e.rc1.winners(e.get(4203, "B")) if p.startswith("CBB")],
                         ["CBBBABBCBB"])
        self.assertEqual([(r["hp"], r["damage"], r["final_hp"], r["observed"]) for r in self.b2],
                         [(16, 24, 0, 1), (24, 25, 0, 0), (21, 26, 0, 0), (29, 27, 2, 4)])

    def test_published_tables_are_current(self):
        for path, data in self.files.items():
            self.assertEqual(data, path.read_text(encoding="utf-8"), str(path))
        for lang in ("", "en"):
            html = (ROOT / "docs" / lang / "leaderboard/rc4/index.html").read_text(encoding="utf-8")
            self.assertIn("\n".join(publication.replay_buttons(self.b2)), html)
            for seed in ("all", "4203", "4259"):
                self.assertEqual(html.count(f'data-scope="{seed}"'), 1)
