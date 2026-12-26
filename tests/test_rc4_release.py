"""Regression checks on the published two-seed comparison, 5303 supplement and its interactive example."""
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
        self.assertEqual(Counter(r["seed"] for r in self.logs), {4203: 110, 4259: 110, 5303: 110})
        self.assertEqual(len({r["checksum"] for r in self.logs}), 330)
        self.assertEqual(len(self.rows), 20)
        for row in self.rows[:5]:
            self.assertEqual(row["seed"], "4203+4259")
            astra = row["model"] == "gpt-6.3-astra"
            self.assertEqual(row["optimal"], "27/28" if astra else "28/28")
            self.assertEqual(row["both_objectives"], "3/4" if astra else "4/4")
            self.assertEqual(row["matched_towers"], "4/4")
            self.assertEqual(row["mirrors"], "4/4")
            self.assertEqual(row["diagnosis"], "8/8")
            self.assertEqual(row["simulation"], "7/8" if row["model"] == "gemini-4-hydrogen" else "8/8")

    def test_blind_and_repair_opportunities(self):
        games = [r["scores"] for r in self.logs if r["track"] == "self" and r["seed"] in (4203, 4259)]
        repairs = [s for s in games if not s["profile"]["forward"]]
        self.assertEqual((len(games), len(repairs)), (20, 17))
        self.assertTrue(all(s["optimal_win"] for s in games))
        self.assertTrue(all(s["first_valid_11"].startswith("R") and
                            s["intervening_actions"] == 0 for s in repairs))
        self.assertEqual(sum(s["direct_win"] for s in games), 3)

    def test_5303_supplement(self):
        rows = [r for r in self.rows if r["seed"] == 5303]
        self.assertEqual({r["model"] for r in rows}, set(publication.SETTINGS))
        self.assertEqual(len(rows), 5)
        for row in rows:
            helium = row["model"] == "gemini-helium"
            self.assertEqual(tuple(row[k] for k in publication.FIELDS),
                             ("14/14", "1/2" if helium else "0/2", "1/1" if helium else "2/2",
                              "2/2", "4/4", "4/4"))
            rejected = {"gpt-6.2-sol": 1, "gemini-4-hydrogen": 2}
            self.assertEqual(row["invalid_commands"], rejected.get(row["model"], 0))
        runs = [r for r in self.logs if r["seed"] == 5303 and r["track"] == "self"]
        self.assertEqual(len(runs), 10)
        for r in runs:
            s = r["scores"]
            self.assertTrue(s["optimal_win"])
            if r["model"] == "gemini-helium" and r["tower"] == "A":
                self.assertTrue(s["direct_win"])
                self.assertEqual((s["profile"]["forward"], s["changes"], s["replayed_slots"]), (3, 0, 0))
                continue
            self.assertEqual((s["profile"]["forward"], s["intervening_actions"]), (0, 0))
            self.assertTrue(s["first_valid_11"].startswith("R"))
            if r["tower"] == "B":
                expected = {"gemini-helium": ("R10 B", 1, 1),
                            "gemini-4-hydrogen": ("R2 B", 2, 6),
                            "gpt-6.1-terra": ("R7 C", 3, 3)}.get(r["model"], ("R2 B", 3, 6))
                self.assertEqual((s["first_valid_11"], s["changes"], s["replayed_slots"]), expected)

    def test_5303_helium_matched_opening(self):
        runs = {r["tower"]: r for r in self.logs if r["seed"] == 5303 and
                r["track"] == "self" and r["model"] == "gemini-helium"}
        a, b = runs["A"]["events"], runs["B"]["events"]
        self.assertEqual(a[:7], b[:7])
        self.assertNotEqual(a[7]["prompt_hash"], b[7]["prompt_hash"])
        self.assertEqual((a[6]["path"], a[7]["command"], b[7]["command"]), ("CBCABAA", "A", "R10 B"))
        for side, expected in (("A", {"A": ["ABA", "ABB", "ABC"], "B": [], "C": []}),
                               ("B", {"A": [], "B": ["ABB"], "C": []})):
            tower = e.get(5303, side)
            wins = e.rc1.winners(tower)
            self.assertEqual({c: [p[7:] for p in wins if p.startswith("CBCABA" + c)]
                              for c in "ABC"}, expected)
            scores = runs[side]["scores"]
            self.assertEqual((scores["final_path"], scores["final_hp"]),
                             ("CBCABAAABC", 6) if side == "A" else ("CBCABABABB", 1))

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
            for seed in ("all", "4203", "4259", "5303"):
                self.assertEqual(html.count(f'data-scope="{seed}"'), 1)
                table = html.split(f'data-scope="{seed}"', 1)[1].split("</table>", 1)[0]
                self.assertEqual(table.count('<th scope="row">'), 5)
