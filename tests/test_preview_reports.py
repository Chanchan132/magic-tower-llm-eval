"""The preview referees use cleared/final_hp instead of final/hp."""

import json
from pathlib import Path
import tempfile
import unittest

from magic_tower_eval.bell_p2 import load_spec, run_bell_p2
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import build_summary, format_markdown_report

ROOT = Path(__file__).resolve().parents[1]


class PreviewReports(unittest.TestCase):
    def test_pilot_summaries_use_the_replayed_scores(self):
        fog = default_registry(ROOT / "tests/fixtures/fog_handcrafted")
        for folder, registry in [("v0.11-fog-preview", fog), ("bell-tower-p2", default_registry())]:
            with self.subTest(folder=folder):
                logs = list((ROOT / "benchmarks" / folder / "pilot").glob("*.json"))
                self.assertTrue(logs)
                summary = build_summary(logs, registry)
                self.assertTrue(summary["all_verified"])
                rows = summary["runs"]
                self.assertEqual(len(rows), len(logs))
                self.assertEqual(sum(m["wins"] for m in summary["models"]),
                                 sum(row["scores"]["cleared"] for row in rows))
                for row in rows:
                    self.assertEqual(row["hp"], row["scores"]["final_hp"])
                    self.assertEqual(row["final"] == "通關", row["scores"]["cleared"])
                    self.assertNotIn("死局", row["note"])
                self.assertIn("回溯", format_markdown_report(summary))

    def test_failed_repair_preserves_zero_hp(self):
        moves = iter(("R5 C", "C", "C", "C", "C"))
        log = run_bell_p2(load_spec(), "reduce", handoff=True, model="bot",
                          choose=lambda _: next(moves), adapter_kind="bot")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "loss.json"
            path.write_text(json.dumps(log), encoding="utf-8")
            summary = build_summary([path], default_registry())
        self.assertTrue(summary["all_verified"])
        self.assertEqual(summary["models"][0]["wins"], 0)
        self.assertIn("| 戰敗 | 0 |", format_markdown_report(summary))
