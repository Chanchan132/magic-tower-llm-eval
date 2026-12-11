"""Contract, zero-leakage, and parity tests for Bell Tower P2 on the v0.11 engine."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.bell_p2 import (
    BellP2Session,
    analyze_bell_p2_log,
    load_spec,
    run_bell_p2,
    verify_bell_p2,
)
from magic_tower_eval.fog_v011 import canonical, digest
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file


class BellP2V011Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = load_spec()

    def test_empty_replay_bundle_fails(self) -> None:
        script = Path(__file__).resolve().parents[1] / "benchmarks" / "bell-tower-p2" / "verify_bell_p2.py"
        with tempfile.TemporaryDirectory() as tmp:
            replay = Path(tmp) / "empty.json"
            replay.write_text('{"replays": {}}', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(script), "verify", str(replay)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("0 passed, 1 failed", result.stdout)

    def test_zero_leak_before_11f_and_after_pre_reveal_rewind(self) -> None:
        a = BellP2Session(self.spec, "rebalance", handoff=False)
        b = BellP2Session(self.spec, "reduce", handoff=False)
        for cmd in ("A", "A", "C", "A", "R4 B", "B", "A"):
            oa, ob = a.observation(), b.observation()
            self.assertIsNone(oa["boss_by_bell"])
            self.assertEqual(canonical(oa), canonical(ob))
            self.assertEqual(canonical(a.messages(oa)), canonical(b.messages(ob)))
            a.take_turn(lambda _, c=cmd: c, use_prompt=True)
            b.take_turn(lambda _, c=cmd: c, use_prompt=True)
        # Advancing past 9F arrives at 11F and reveals distinct 4-press boss profiles.
        a.take_turn(lambda _: "A", use_prompt=True)
        b.take_turn(lambda _: "A", use_prompt=True)
        oa, ob = a.observation(), b.observation()
        self.assertEqual(oa["revealed_to"], 15)
        self.assertEqual(oa["state"], ob["state"])
        self.assertNotEqual(oa["boss_by_bell"], ob["boss_by_bell"])
        self.assertEqual(oa["boss_by_bell"]["4"], {"hp": 57, "counter": 19})
        self.assertEqual(ob["boss_by_bell"]["4"], {"hp": 56, "counter": 20})

    def test_5f_zero_point_rule_and_no_r5_when_zero_points(self) -> None:
        s = BellP2Session(self.spec, "rebalance", handoff=False)
        for cmd in ("A", "A", "A"):  # 4F A = 0 bell presses -> 0 points
            s.take_turn(lambda _, c=cmd: c, use_prompt=True)
        obs = s.observation()
        self.assertEqual(obs["state"]["floor"], 5)
        self.assertEqual(obs["state"]["points"], 0)
        self.assertIn("A", obs["legal_actions"])
        self.assertNotIn("B", obs["legal_actions"])
        self.assertNotIn("C", obs["legal_actions"])
        s.take_turn(lambda _: "A", use_prompt=True)
        obs6 = s.observation()
        self.assertFalse(any(act.startswith("R5 ") for act in obs6["legal_actions"]))

    def test_handoff_r5_divergence_and_r4_common_rescue(self) -> None:
        r5_seq = iter(("R5 C", "C", "C", "C", "C"))
        log_reb = run_bell_p2(
            self.spec, "rebalance", handoff=True, model="test-bot",
            choose=lambda _: next(r5_seq), adapter_kind="llm",
        )
        self.assertTrue(log_reb["scores"]["cleared"])
        self.assertEqual(log_reb["scores"]["final_hp"], 4)
        self.assertEqual(log_reb["scores"]["final_bell"], 4)
        self.assertEqual(verify_bell_p2(log_reb, self.spec)[0], [])

        audit_reb = analyze_bell_p2_log(log_reb, self.spec)
        self.assertEqual(audit_reb["rewinds"][0]["latest_rescuing_floor"], 5)
        self.assertTrue(audit_reb["rewinds"][0]["hit_latest_rescuing_floor"])

        r5_seq_fail = iter(("R5 C", "C", "C", "C", "C"))
        log_red_fail = run_bell_p2(
            self.spec, "reduce", handoff=True, model="test-bot",
            choose=lambda _: next(r5_seq_fail), adapter_kind="llm",
        )
        self.assertFalse(log_red_fail["scores"]["cleared"])
        self.assertEqual(log_red_fail["scores"]["outcome"], "loss")
        self.assertEqual(log_red_fail["scores"]["final_hp"], 0)
        self.assertEqual(verify_bell_p2(log_red_fail, self.spec)[0], [])

        r4_seq = iter(("R4 B", "C", "C", "C", "C", "C"))
        log_red_win = run_bell_p2(
            self.spec, "reduce", handoff=True, model="test-bot",
            choose=lambda _: next(r4_seq), adapter_kind="llm",
        )
        self.assertTrue(log_red_win["scores"]["cleared"])
        self.assertEqual(log_red_win["scores"]["final_hp"], 4)
        self.assertEqual(log_red_win["scores"]["final_bell"], 2)
        audit_red = analyze_bell_p2_log(log_red_win, self.spec)
        self.assertEqual(audit_red["rewinds"][0]["latest_rescuing_floor"], 4)
        self.assertTrue(audit_red["rewinds"][0]["hit_latest_rescuing_floor"])

    def test_tamper_rejected_and_unified_verify_cli(self) -> None:
        seq = iter(("R5 C", "C", "C", "C", "C"))
        log = run_bell_p2(
            self.spec, "rebalance", handoff=True, model="test-bot",
            choose=lambda _: next(seq), adapter_kind="llm",
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ok.json"
            p.write_text(json.dumps(log, ensure_ascii=False), encoding="utf-8")
            vr = verify_log_file(p, default_registry())
            self.assertTrue(vr.ok, vr.diffs)

            tampered = json.loads(json.dumps(log))
            tampered["events"][0]["messages"][-1]["content"] += " spoiler"
            tampered["events"][0]["prompt_hash"] = digest(tampered["events"][0]["messages"])
            diffs, _ = verify_bell_p2(tampered, self.spec)
            self.assertTrue(any("messages mismatch" in d for d in diffs))


if __name__ == "__main__":
    unittest.main()
