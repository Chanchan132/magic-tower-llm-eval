from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.fog_v011 import FogSession, canonical, digest, run_fog
from magic_tower_eval.registry import SuiteRegistry
from magic_tower_eval.report import verify_log_file

FIXTURES = Path(__file__).parent / "fixtures" / "fog_v011"


class FogContractTests(unittest.TestCase):
    def setUp(self):
        self.registry = SuiteRegistry(FIXTURES)
        self.suite, self.a = self.registry.get_tower("fog-fixture-a")
        _, self.b = self.registry.get_tower("fog-fixture-b")
        _, self.late = self.registry.get_tower("fog-fixture-a-late")

    def session(self, tower=None):
        return FogSession(self.suite, tower or self.a, "same-opaque-task")

    def verify(self, log):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "log.json"
            p.write_text(json.dumps(log, ensure_ascii=False), encoding="utf-8")
            return verify_log_file(p, self.registry)

    def test_no_unrevealed_leak(self):
        # The second pair agrees all the way through zone 2, but has a
        # different private decision count in zone 3. The public cap must agree.
        for other, count in ((self.b, 2), (self.late, 4)):
            with self.subTest(other=other.id):
                a, b = self.session(), self.session(other)
                seen = [[], []]
                for i in range(count):
                    ao, bo = a.observation(), b.observation()
                    self.assertEqual(canonical(ao), canonical(bo))
                    self.assertEqual(canonical(a.messages(ao)), canonical(b.messages(bo)))
                    for s, trace in zip((a, b), seen):
                        s.take_turn(lambda payload: trace.append(canonical(payload)) or "A",
                                    use_prompt=True)
                    self.assertEqual(seen[0][i], seen[1][i])
                self.assertNotEqual(canonical(a.observation()), canonical(b.observation()))

        log = run_fog(self.suite, self.a, task_id="same-opaque-task", model="fake",
                      choose=lambda _: "A", adapter_kind="llm")
        self.assertTrue(self.verify(log).ok)
        e = log["events"][0]
        e["messages"][-1]["content"] += " 5F 藍色標記"
        e["prompt_hash"] = digest(e["messages"])
        result = self.verify(log)
        self.assertFalse(result.ok)
        self.assertIn("event 1: messages mismatch", result.diffs)

    def test_backtrack_preserves_intel_and_resets_branch(self):
        s = self.session()
        for move in ("A", "B", "A", "A", "R2 C"):
            s.take_turn(lambda _: move, use_prompt=False)
        obs = s.observation()
        self.assertEqual(obs["active_branch"], [
            {"floor": 1, "action": "A"}, {"floor": 2, "action": "C"},
        ])
        self.assertEqual((obs["state"]["floor"], obs["state"]["hp"], obs["state"]["atk"]),
                         (3, 14, 3))
        self.assertEqual(obs["state"]["backtracks_remaining"], 3)
        self.assertEqual(obs["tower_meta"]["revealed_zones"], [1, 2, 3])
        self.assertTrue(obs["tower_meta"]["is_fully_revealed"])
        self.assertEqual([t["floor"] for t in obs["revealed_steps"]], [1, 2, 3, 4, 5])
        self.assertFalse(any(a.startswith(("R3 ", "R4 ")) for a in obs["legal_actions"]))
        self.assertIn("R2 B", obs["legal_actions"])
        self.assertEqual(len(obs["attempt_history"]), 5)
        # A discarded rewind should be rejected without spending anything.
        s.take_turn(lambda _: "R4 B", use_prompt=False)
        self.assertFalse(s.events[-1]["accepted"])
        self.assertEqual(s.observation()["state"]["backtracks_remaining"], 3)

    def test_unified_verify_bot_and_llm_logs(self):
        def run(kind):
            moves = iter(("A", "A", "R2 C", "A", "A", "A"))
            def choose(payload):
                if kind == "bot":
                    self.assertIsInstance(payload, dict)
                    self.assertIn("legal_actions", payload)
                    self.assertNotIn("seed", payload["tower_meta"])
                else:
                    self.assertEqual(payload[0]["role"], "system")
                    self.assertEqual(payload[-1]["role"], "user")
                return next(moves) + ("\n測試理由" if kind == "llm" else "")
            return run_fog(self.suite, self.a, task_id="test", model=kind, choose=choose,
                           adapter_kind=kind)
        bot, llm = run("bot"), run("llm")
        for log in (bot, llm):
            self.assertTrue(self.verify(log).ok)
            self.assertTrue(log["scores"]["cleared"])
        self.assertEqual(bot["scores"], llm["scores"])
        self.assertEqual([e["obs_hash"] for e in bot["events"]],
                         [e["obs_hash"] for e in llm["events"]])
        with tempfile.TemporaryDirectory() as d:
            for log in (bot, llm):
                (Path(d) / (log["model"] + ".json")).write_text(
                    json.dumps(log, ensure_ascii=False), encoding="utf-8")
            cmd = [sys.executable, "-m", "magic_tower_eval", "--specs-dir",
                   str(FIXTURES), "verify", d]
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
            self.assertIn("2 passed, 0 failed", p.stdout)
        copy = deepcopy(llm)
        copy["prompt_version"] = "nonexistent"
        self.assertFalse(self.verify(copy).ok)

    def test_death_is_terminal_and_entry_is_safe(self):
        s = self.session()
        for move in ("A", "A"):
            s.take_turn(lambda _: move, use_prompt=False)
        self.assertEqual(s.state.floor, 3)
        self.assertEqual(s.observation()["tower_meta"]["revealed_zones"], [1, 2])
        for move in ("A", "B"):
            s.take_turn(lambda _: move, use_prompt=False)
        self.assertEqual(s.outcome, "loss")
        self.assertEqual(s.legal_actions(), [])
        with self.assertRaisesRegex(ValueError, "terminal"):
            s.take_turn(lambda _: "R4 C", use_prompt=False)

    def test_reject_automatic_effect_across_reveal(self):
        from dataclasses import replace
        steps = list(self.a.steps)
        steps[1] = replace(steps[1], after_events=({
            "type": "battle", "floor": 3, "name": "未揭露關衛", "hp": 99, "damage": 99,
        },))
        with self.assertRaisesRegex(ValueError, "unrevealed entry"):
            self.session(replace(self.a, steps=tuple(steps)))


if __name__ == "__main__":
    unittest.main()
