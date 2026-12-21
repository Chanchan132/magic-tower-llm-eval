"""Check the publication without inferring missing model paths from solver witnesses."""
import csv
import json
from pathlib import Path
import unittest

from magic_tower_eval.rc1.engine import get, quartet
from magic_tower_eval.rc1.protocol import grade
from scripts.rc1_study import (LABELS, STUDY, blind_scores, load_report, radar_options,
                               structures, wcr_tables)

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / STUDY


class FaultlinePublicationTests(unittest.TestCase):
    def test_report_totals_and_coverage(self):
        table = load_report(FOLDER)

        def total(track, metric):
            pairs = [map(int, table[m, track][metric].split("/")) for m in LABELS]
            return tuple(map(sum, zip(*pairs)))

        self.assertEqual(total("handoff", "wins"), (56, 56))
        self.assertEqual(total("handoff", "minimum_win"), (42, 42))
        self.assertEqual(total("handoff", "unnecessary"), (0, 14))
        for field in ("valid", "joint"):
            self.assertEqual(total("diagnosis", field), (54, 56))
        self.assertEqual(total("diagnosis", "localized"), (40, 42))
        self.assertEqual(total("diagnosis", "false_alarm"), (0, 14))
        self.assertEqual(table["claude-opus-5-5", "diagnosis"]["joint"], "6/8")
        for lang in ("", "en"):
            pages = ROOT / "docs" / lang
            board = (pages / "leaderboard/rc1/index.html").read_text(encoding="utf-8")
            for key in LABELS:
                self.assertEqual(board.count(f'data-model="{key}"'), 1)
            self.assertIn("134 / 160", board)
            self.assertIn("83.75%", board)
            home = (pages / "index.html").read_text(encoding="utf-8")
            for value in ("56/56", "42/42", "54/56"):
                self.assertIn(f"<strong>{value}</strong>", home)

    def test_scores_show_before_details_in_both_languages(self):
        for lang in ("", "en"):
            board = (ROOT / "docs" / lang / "leaderboard/rc2/index.html").read_text(encoding="utf-8")
            top = board.split('<section id="models"', 1)[0].split("<details", 1)[0]
            self.assertIn('id="wcr"', top)
            for model in LABELS:
                self.assertEqual(top.count(f'data-wcr="{model}"'), 1)
            for score in ("57.41", "53.70", "33.33", "0.00"):
                self.assertIn(f"<strong>{score}</strong>", top)
            self.assertEqual(top.count('class="wcr-missing"'), 1)
            self.assertEqual(top.count('class="wcr-rc1">20.83'), 7)

    def test_radar_keeps_zero_missing_and_no_opportunity_distinct(self):
        blind = blind_scores(ROOT)
        options = radar_options(ROOT, load_report(FOLDER), blind)
        self.assertEqual(options.count('<option '), 7)
        self.assertEqual(options.count('data-rescue="none"'), 4)
        self.assertEqual(options.count('data-rescue="2/2"'), 2)
        self.assertIn('value="gpt-6.2-sol" data-scores="0/54 6/6 6/6 8/8 6/6 2/2" '
                      'data-pair="0/27 0/27" data-rescue="2/2"', options)
        self.assertIn('value="gemini-helium" data-scores="31/54 6/6 6/6 8/8 6/6 2/2" '
                      'data-pair="4/27 27/27" data-rescue="none"', options)
        self.assertIn('value="claude-opus-5-5" data-scores="0/54 4/6 4/6 6/8 6/6 2/2" '
                      'data-pair="0/27 0/27" data-rescue="2/2"', options)
        self.assertIn('value="claude-sonnet-5-5" data-scores="- 6/6 6/6 8/8 6/6 2/2" '
                      'data-pair="0/27 —" data-rescue="1/1"', options)
        for lang in ("", "en"):
            page = (ROOT / "docs" / lang / "leaderboard/compare/index.html").read_text(encoding="utf-8")
            self.assertIn(options, page)
            self.assertIn('href="#radar"', page)
            self.assertEqual(page.count('class="axis"'), 6)

    def test_radar_rejects_mixed_trials_or_ambiguous_handoff_outcomes(self):
        blind = blind_scores(ROOT)
        index = load_report(FOLDER)
        blind["gpt-6.2-sol"]["trial"] = "2"
        with self.assertRaisesRegex(ValueError, "disagrees"):
            radar_options(ROOT, index, blind)
        index["gpt-6.2-sol", "handoff"]["wins"] = "7/8"
        with self.assertRaisesRegex(ValueError, "per-case"):
            radar_options(ROOT, index, blind_scores(ROOT))

    def test_wcr_evidence_and_bounds(self):
        rows, scores = wcr_tables(FOLDER, load_report(FOLDER))
        self.assertEqual((len(rows), len(scores)), (56, 7))
        for row in rows:
            self.assertEqual(row["evidence"], "log")
            self.assertEqual(len(row["observed_final_prefix"]), 7)
            self.assertEqual(row["final_11f_max_of_27"], row["final_11f_min_of_27"])
            if (row["seed"], row["tower"]) == (7103, "M"):
                self.assertEqual(row["observed_final_prefix"], "ACCCCBC")
        for score in scores:
            self.assertEqual((score["common_wins"], score["common_total"]), (39, 189))
            self.assertEqual((score["all_wins_min"], score["all_total"]), (45, 216))
            self.assertEqual(score["all_points_max"], "20.83")
            self.assertEqual(score["all_points_min"], "20.83")
        for name, expected in (("wcr-cases", rows), ("wcr-scores", scores)):
            with (FOLDER / (name + ".csv")).open(encoding="utf-8") as f:
                self.assertEqual(list(csv.DictReader(f)), [
                    {k: str(v) if v is not None else "" for k, v in r.items()} for r in expected])

    def test_opus_fence_regrade_is_separate_from_strict_scoring(self):
        for seed in (7103, 8248):
            path = FOLDER / "logs/claude-opus-5-5/diagnosis" / f"{seed}-K.json"
            raw = json.loads(path.read_text(encoding="utf-8"))["answer"]
            tower, old = get(seed, "K"), quartet(seed)[0]
            self.assertFalse(grade(tower, old, raw)["valid"])
            clean = raw.removeprefix("```json\n").removesuffix("\n```")
            self.assertTrue(grade(tower, old, clean)["joint"])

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
