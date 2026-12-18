"""Regression tests for v0.8 Tide Lantern (15F, 10 three-choice decisions) and AGY CLI adapter."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from magic_tower_eval.adapters import (
    AgyCLIAdapter,
    DeterministicBotAdapter,
    build_adapter,
    parse_agy_turn_events,
)
from magic_tower_eval.cli import _resolve_selector
from magic_tower_eval.engine import Session, find_winning_paths, solvable
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import build_summary, collect_json_files, format_markdown_report, verify_log_file
from magic_tower_eval.runner import run_batch

ROOT = Path(__file__).resolve().parents[1]
V08_PLAYER = ROOT / "benchmarks" / "archive" / "v0.8-tide-lantern" / "player"


class TestV08TideLanternAndAgyAdapter(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = default_registry()

    def test_v08_specs_player_cards_and_repair_matrix(self) -> None:
        bs, b = self.reg.get_tower("v08_blind")
        hs, h = self.reg.get_tower("v08_handoff_1")
        es, e = self.reg.get_tower("v08_handoff_2")
        self.assertEqual(b.floors, (1, 2, 4, 5, 7, 8, 9, 11, 12, 14))
        self.assertEqual(h.checkpoint, ("B", "B", "A", "C", "C"))
        self.assertFalse(solvable(h, h.checkpoint))
        self.assertTrue(solvable(e, e.checkpoint))
        self.assertEqual(len(find_winning_paths(e, e.checkpoint)), 3)

        for fname, (suite, tower) in [
            ("blind.txt", (bs, b)),
            ("handoff-1.txt", (hs, h)),
            ("handoff-2.txt", (es, e)),
        ]:
            expected = (V08_PLAYER / fname).read_text(encoding="utf-8").rstrip()
            self.assertEqual(Session(suite, tower, "test").current_prompt().rstrip(), expected)

        # Verify 4F repair vs trap on handoff-1
        good = Session(hs, h, "test")
        self.assertTrue(good.submit("R4 C")[0])
        self.assertTrue(good.scores()["rewind_floor_has_winning_alternative"])
        self.assertTrue(good.scores()["solvable_after_replacement"])

        trap = Session(hs, h, "test")
        self.assertTrue(trap.submit("R4 B")[0])
        self.assertTrue(trap.scores()["rewind_floor_has_winning_alternative"])
        self.assertFalse(trap.scores()["solvable_after_replacement"])

    def test_v08_aliases_and_oracle_batch_report(self) -> None:
        self.assertEqual([t.id for _, t in self.reg.select_targets(_resolve_selector("blind"))], ["v08_blind"])
        self.assertEqual(
            [t.id for _, t in self.reg.select_targets(_resolve_selector("handoff"))],
            ["v08_handoff_1", "v08_handoff_2"],
        )
        targets = self.reg.select_targets(_resolve_selector("blind,handoff"))
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            runs = run_batch(targets, DeterministicBotAdapter("oracle"), out_dir=out_dir)
            self.assertEqual(len(runs), 3)
            files = collect_json_files([out_dir])
            self.assertEqual(len(files), 3)
            for f in files:
                vr = verify_log_file(f, self.reg)
                self.assertTrue(vr.ok, f"Verify failed for {f.name}: {vr.diffs}")
            md = format_markdown_report(build_summary(files, self.reg))
            self.assertIn("首輪=通關", md)
            self.assertIn("選 C，該層可救行動=C", md)

    def test_agy_stream_parser_and_adapter_builder(self) -> None:
        t1 = [
            json.dumps({"event": "init", "conversation_id": "conv-1", "init": {"tools": ["run_command"]}}),
            json.dumps({
                "event": "step_update",
                "step_update": {
                    "step_index": 2,
                    "state": "ERROR",
                    "step_type": "tool",
                    "tool_name": "run_command",
                    "tool_info": {"name": "run_command", "error": {"type": "TOOL_ERROR", "message": "Denied"}},
                },
            }),
            json.dumps({
                "event": "result",
                "result": {
                    "conversation_id": "conv-1",
                    "status": "SUCCESS",
                    "response": "R4 C\n",
                    "usage": {"input_tokens": 1000, "output_tokens": 40, "thinking_tokens": 20, "total_tokens": 1040},
                },
            }),
        ]
        p1 = parse_agy_turn_events(t1)
        self.assertTrue(p1["saw_result"])
        self.assertEqual(p1["response"].strip(), "R4 C")
        self.assertEqual(len(p1["tool_calls"]), 1)
        self.assertEqual(p1["tool_calls"][0]["state"], "ERROR")

        t2 = [
            json.dumps({
                "event": "result",
                "result": {
                    "conversation_id": "conv-1",
                    "status": "SUCCESS",
                    "response": "C\n",
                    "usage": {"input_tokens": 1250, "output_tokens": 55, "thinking_tokens": 30, "total_tokens": 1305},
                },
            }),
        ]
        p2 = parse_agy_turn_events(t2, prev_usage=p1["cumulative_usage"])
        self.assertEqual(p2["usage"], {"input_tokens": 250, "output_tokens": 15, "thinking_tokens": 10, "total_tokens": 265})

        adapter = build_adapter("agy_cli", "gemini-4-neon", thinking_level="xhigh", agy_bin="agy", timeout=720)
        self.assertIsInstance(adapter, AgyCLIAdapter)
        assert isinstance(adapter, AgyCLIAdapter)
        self.assertEqual(adapter.timeout, 720)
        cmd = adapter._build_cmd("C:/tmp/settings.json")
        self.assertIn("--input-format", cmd)
        self.assertIn("stream-json", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertIn("--settings", cmd)
        self.assertIn("gemini-4-neon", cmd)
        self.assertIn("xhigh", cmd)


if __name__ == "__main__":
    unittest.main()
