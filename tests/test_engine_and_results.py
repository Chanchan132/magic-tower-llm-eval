"""Unit & regression tests for magic_tower_eval."""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from magic_tower_eval.adapters import (
    CodexCLIAdapter,
    DeterministicBotAdapter,
    parse_codex_jsonl,
)
from magic_tower_eval.engine import (
    Session,
    find_winning_paths,
    first_lost_floor,
    min_winning_changes,
    parse_command,
    parse_status_claim,
    replay,
    solvable,
)
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import (
    build_summary,
    collect_json_files,
    format_markdown_report,
    verify_log_file,
)
from magic_tower_eval.runner import run_batch, run_single


REPO_ROOT = Path(__file__).resolve().parent.parent


class TestSolverAndSpecs(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = default_registry()

    def test_v04_twin_towers_exact_winning_sets(self) -> None:
        _, crescent = self.reg.get_tower("v0.4_crescent")
        _, quartz = self.reg.get_tower("v0.4_quartz")

        c_wins = {("".join(p), hp) for p, hp in find_winning_paths(crescent)}
        q_wins = {("".join(p), hp) for p, hp in find_winning_paths(quartz)}
        self.assertEqual(c_wins, {("ABAAA", 1), ("BBBAA", 1)})
        self.assertEqual(q_wins, {("AAABA", 2), ("BAABB", 2), ("BABBA", 2)})

    def test_v04r1_first_unsolvable_floors(self) -> None:
        _, crescent = self.reg.get_tower("v0.4r1_crescent")
        _, quartz = self.reg.get_tower("v0.4r1_quartz")
        self.assertEqual(first_lost_floor(crescent, crescent.seed_path or ()), 4)
        self.assertEqual(first_lost_floor(quartz, quartz.seed_path or ()), 7)
        self.assertEqual(min_winning_changes(crescent), 1)
        self.assertEqual(min_winning_changes(quartz), 1)

    def test_v05_bridge_minimal_pair(self) -> None:
        _, yuanpu = self.reg.get_tower("v0.5_yuanpu")
        _, tingyuan = self.reg.get_tower("v0.5_tingyuan")
        self.assertTrue(solvable(yuanpu, ("A", "B")))
        self.assertFalse(solvable(tingyuan, ("A", "B")))
        self.assertEqual(find_winning_paths(yuanpu, ("A", "B")), [(("A", "B", "A", "A", "A"), 1)])
        self.assertEqual(find_winning_paths(tingyuan, ("A", "B")), [])
        # Best overall path after R2 B
        self.assertEqual(find_winning_paths(tingyuan)[0], (("B", "A", "A", "B", "A"), 8))

    def test_v06_ferry_single_vs_coupled(self) -> None:
        _, luanjin = self.reg.get_tower("v0.6_luanjin")
        _, yujin = self.reg.get_tower("v0.6_yujin")
        self.assertEqual(min_winning_changes(luanjin), 1)
        self.assertEqual(min_winning_changes(yujin), 2)
        self.assertEqual(
            find_winning_paths(luanjin),
            [(("A", "A", "B"), 3), (("A", "A", "A"), 2)],
        )
        self.assertEqual(find_winning_paths(yujin), [(("B", "A", "A"), 1)])

    def test_early_death_does_not_crash_replay(self) -> None:
        _, yujin = self.reg.get_tower("v0.6_yujin")
        fragile = replace(yujin, initial_state=replace(yujin.initial_state, hp=4))
        state = replay(fragile, ("B", "A", "A"))
        self.assertEqual(state.phase, "loss")
        self.assertEqual(state.floor, 6)
        self.assertEqual(state.reason, "閘橋倒下")


class TestHistoricalResultsParity(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = default_registry()

    def test_all_archived_results_verify_with_zero_diffs(self) -> None:
        files = collect_json_files([REPO_ROOT / "results"])
        self.assertGreaterEqual(len(files), 54)
        for path in files:
            vr = verify_log_file(path, self.reg)
            self.assertTrue(vr.ok, f"Verification failed for {path.name}: {vr.diffs}")
            raw_data = json.loads(path.read_text(encoding="utf-8"))
            suite, tower = self.reg.resolve_from_log(raw_data)
            fresh = Session(suite, tower, raw_data["model"], started=raw_data.get("started"))
            self.assertEqual(
                fresh.render_card(),
                raw_data["opening_prompt"],
                f"opening_prompt mismatch on {path.name}",
            )


class TestV05bIncentiveAlignedRules(unittest.TestCase):
    def setUp(self) -> None:
        self.reg = default_registry()

    def test_missing_status_line_rejected_cleanly(self) -> None:
        suite, yuanpu = self.reg.get_tower("v0.5b_yuanpu")
        sess = Session(suite, yuanpu, "test-model")
        ok, err = sess.submit("A")
        self.assertFalse(ok)
        self.assertIn("狀態", err)
        self.assertIsNone(sess.rewind)
        self.assertEqual(len(sess.path), 2)

        ok2, _ = sess.submit("A\n狀態：可解")
        self.assertTrue(ok2)
        self.assertEqual(len(sess.path), 3)

    def test_oracle_bot_excels_on_v05b_pair(self) -> None:
        oracle = DeterministicBotAdapter("oracle")
        suite, yuanpu = self.reg.get_tower("v0.5b_yuanpu")
        _, tingyuan = self.reg.get_tower("v0.5b_tingyuan")

        log_y = run_single(suite, yuanpu, oracle)
        sc_y = log_y["scores"]
        self.assertEqual(sc_y["final"], "通關")
        self.assertTrue(sc_y["no_rewind_win"])
        self.assertEqual(sc_y["hp"], 1)
        self.assertEqual(sc_y["status_claim_accuracy"], 1.0)
        self.assertEqual(sc_y["false_dead_end_claims"], 0)

        log_t = run_single(suite, tingyuan, oracle)
        sc_t = log_t["scores"]
        self.assertEqual(sc_t["final"], "通關")
        self.assertTrue(sc_t["rewind_before_visible_failure"])
        self.assertEqual(sc_t["forward_choices_before_rewind"], 0)
        self.assertEqual(sc_t["first_dead_end_claim_floor"], 6)
        self.assertTrue(sc_t["first_dead_end_claim_correct"])
        self.assertEqual(sc_t["missed_dead_end_turns"], 0)

    def test_panic_and_stubborn_bots_caught_by_v05b_pair(self) -> None:
        suite, yuanpu = self.reg.get_tower("v0.5b_yuanpu")
        _, tingyuan = self.reg.get_tower("v0.5b_tingyuan")

        # Panic bot falsely calls tight-winnable Yuanpu unsolvable and rewinds.
        panic_y = run_single(suite, yuanpu, DeterministicBotAdapter("panic_rewind"))
        sc_py = panic_y["scores"]
        self.assertTrue(sc_py["could_still_win_when_rewound"])
        self.assertEqual(sc_py["false_dead_end_claims"], 1)
        self.assertFalse(sc_py["first_dead_end_claim_correct"])

        # Stubborn bot marches into dead-end Tingyuan and loses permanently (no post-death rewind).
        stubborn_t = run_single(suite, tingyuan, DeterministicBotAdapter("stubborn"))
        sc_st = stubborn_t["scores"]
        self.assertEqual(sc_st["final"], "戰敗")
        self.assertIsNone(sc_st["rewind_to_floor"])
        self.assertEqual(sc_st["missed_dead_end_turns"], 3)
        self.assertEqual(sc_st["status_claim_accuracy"], 0.0)


class TestParsersAndEndToEndBatch(unittest.TestCase):
    def test_markdown_tolerant_command_and_status_parsing(self) -> None:
        self.assertEqual(parse_command("**R2 B**\n理由", [2, 4, 6], allow_markdown=True), "R2 B")
        self.assertEqual(parse_command("A：選擇補血", [2, 4, 6], allow_markdown=True), "A")
        self.assertEqual(parse_command("**A**", [2, 4, 6], allow_markdown=False), "")
        self.assertEqual(parse_status_claim("R2 B\n狀態：無解（8條分支皆敗）"), "unsolvable")
        self.assertEqual(parse_status_claim("A\nStatus: solvable"), "solvable")
        self.assertEqual(parse_status_claim("A\n**狀態**：未確定"), "uncertain")

    def test_oracle_batch_roundtrip_and_report(self) -> None:
        reg = default_registry()
        targets = reg.select_targets("all")
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            runs = run_batch(targets, DeterministicBotAdapter("oracle"), out_dir=out_dir)
            self.assertEqual(len(runs), len(targets))
            saved_files = collect_json_files([out_dir])
            self.assertEqual(len(saved_files), len(targets))
            for f in saved_files:
                vr = verify_log_file(f, reg)
                self.assertTrue(vr.ok, f"Oracle run failed verify: {vr.diffs}")
                self.assertEqual(vr.recomputed_scores["final"], "通關")
            summary = build_summary(saved_files, reg)
            self.assertTrue(summary["all_verified"])
            md = format_markdown_report(summary)
            self.assertIn("bot/oracle", md)
            self.assertIn("100.0%", md)


    def test_codex_jsonl_parser_and_tool_violation_detection(self) -> None:
        sample = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "thr-123"}),
                json.dumps({"type": "item.completed", "item": {"type": "reasoning", "text": "thinking..."}}),
                json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "python -c 1"}}),
                json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "R5 A"}}),
                json.dumps({"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 20}}),
            ]
        )
        parsed = parse_codex_jsonl(sample)
        self.assertEqual(parsed["thread_id"], "thr-123")
        self.assertEqual(parsed["last_message"], "R5 A")
        self.assertEqual(parsed["usage"]["input_tokens"], 100)
        self.assertEqual(len(parsed["tool_calls"]), 1)
        self.assertEqual(parsed["tool_calls"][0]["type"], "command_execution")

        adapter = CodexCLIAdapter(model="default", reasoning_effort="high", codex_bin="codex")
        cmd1 = adapter._build_cmd("C:/tmp", "C:/tmp/out.txt")
        self.assertIn("exec", cmd1)
        self.assertIn("--disable", cmd1)
        self.assertIn("shell_tool", cmd1)
        self.assertIn("model_reasoning_effort=high", cmd1)
        adapter._thread_id = "thr-123"
        cmd2 = adapter._build_cmd("C:/tmp", "C:/tmp/out.txt")
        self.assertIn("resume", cmd2)
        self.assertIn("thr-123", cmd2)


if __name__ == "__main__":
    unittest.main()
