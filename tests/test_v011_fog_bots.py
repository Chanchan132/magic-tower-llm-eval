from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.fog_bots import BOT_POLICIES, KnownZoneSolver, _hp
from magic_tower_eval.fog_v011 import FogSession, run_fog
from magic_tower_eval.registry import SuiteRegistry
from magic_tower_eval.engine import replay
from magic_tower_eval.schema import TowerStep

FIXTURES = Path(__file__).parent / "fixtures" / "fog_policies"


class FogBotTests(unittest.TestCase):
    def setUp(self):
        self.registry = SuiteRegistry(FIXTURES)
        self.suite, self.mid = self.registry.get_tower("policy-mid-gate")
        _, self.late = self.registry.get_tower("policy-late-gate")

    def run_bot(self, tower, name):
        return run_fog(self.suite, tower, task_id="fixture", model=name,
                       adapter_kind="bot", choose=BOT_POLICIES[name]().choose)

    def test_unknown_zone_does_not_get_solved(self):
        for name, policy in BOT_POLICIES.items():
            left, right = FogSession(self.suite, self.mid, "same"), FogSession(self.suite, self.late, "same")
            a, b = policy(), policy()
            for _ in range(2):
                left.take_turn(a.choose, use_prompt=False)
                right.take_turn(b.choose, use_prompt=False)
            self.assertEqual(left.events, right.events, name)
            self.assertNotEqual(left.observation()["revealed_steps"],
                                right.observation()["revealed_steps"])
        obs = FogSession(self.suite, self.mid, "same").observation()
        solver = KnownZoneSolver(obs, self.mid.initial_state)
        self.assertFalse(solver.fully_revealed)
        self.assertIn("A", solver.best_plans(_hp))
        leaked = deepcopy(obs)
        leaked["revealed_steps"][0]["after_events"] = [
            {"type":"battle","floor":7,"hp":1,"damage":1,"name":"future"}]
        with self.assertRaisesRegex(ValueError, "outside the public horizon"):
            KnownZoneSolver(leaked, self.mid.initial_state)

    def test_cautious_bot_preserves_resources_and_scout_repairs(self):
        for key, expected_rewind_at in (("policy-mid-gate", 3), ("policy-late-gate", 5)):
            _, tower = self.registry.get_tower(key)
            for name in BOT_POLICIES:
                with self.subTest(tower=key, name=name):
                    run = self.run_bot(tower, name)
                    self.assertTrue(run["scores"]["cleared"])
                    self.assertEqual(run["scores"]["invalid_inputs"], 0)
                    if name == "cautious":
                        self.assertEqual(run["events"][0]["command"], "B")
                        self.assertEqual(run["scores"]["backtracks"], 0)
                    else:
                        self.assertEqual(run["events"][0]["command"], "A")
                        self.assertEqual(run["scores"]["backtracks"], 1)
                        i = next(i for i, e in enumerate(run["events"]) if e["command"] == "R1 B")
                        self.assertEqual(i + 1, expected_rewind_at)

    def test_terminal_plans_agree_with_full_referee(self):
        start = FogSession(self.suite, self.late, "same")
        for _ in range(4):
            start.take_turn(lambda _: "A", use_prompt=False)
        solver = KnownZoneSolver(start.observation(), self.late.initial_state)
        self.assertTrue(solver.fully_revealed)
        plans = solver.best_plans(_hp)
        self.assertNotIn("A", plans)
        self.assertIn("R1 B", plans)
        for plan in plans.values():
            final = replay(self.late, plan.path)
            self.assertEqual((final.phase, final.hp), ("win", plan.exit_state.hp))

    def test_15_floor_search_matches_independent_exhaustion(self):
        suite = replace(self.suite, fog_template={
            "total_floors": 15, "reveal_boundaries": [1, 6, 11],
            "max_decisions": 10, "backtracks": 4, "invalid_limit": 3,
        })
        floors = (1, 2, 4, 5, 6, 8, 10, 11, 12, 14)
        steps = tuple(TowerStep(
            floor, f"{floor}F", {"A": {"hp_delta": 1}, "B": {"atk_delta": 1},
                                   "C": {"armor_delta": 1}},
            ({"type": "boss", "floor": 15, "name": "測試守衛", "hp": 21,
              "damage": 5, "require_key": False},) if floor == 14 else (),
        ) for floor in floors)
        tower = replace(self.late, steps=steps)
        session = FogSession(suite, tower, "test")
        for _ in range(7):
            session.take_turn(lambda _: "A", use_prompt=False)
        solver = KnownZoneSolver(session.observation(), tower.initial_state)
        self.assertEqual(session.state.floor, 11)
        # Exhaust every suffix for a normal choice and an early rewind.
        prefix = ("A",) * 7
        plans = solver.best_plans(_hp)
        for command, fixed in (("A", (*prefix, "A")), ("R1 C", ("C",))):
            actual_best = None
            for suffix in product("ABC", repeat=len(floors) - len(fixed)):
                state = replay(tower, (*fixed, *suffix))
                if state.phase == "win" and (actual_best is None or (state.hp, state.atk) > actual_best):
                    actual_best = (state.hp, state.atk)
            self.assertIsNotNone(actual_best)
            self.assertEqual(_hp(plans[command].exit_state), actual_best)

    def test_fog_bots_cli_logs_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "logs"
            common = [sys.executable, "-m", "magic_tower_eval", "--specs-dir", str(FIXTURES)]
            run = subprocess.run([*common, "fog-bots", "--suite", "fog-policy-test",
                                  "--out", str(out)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
            self.assertEqual(len(list(out.glob("*.json"))), 6)
            verify = subprocess.run([*common, "verify", str(out)],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)
            self.assertIn("6 passed, 0 failed", verify.stdout)
            self.assertTrue(all(json.loads(p.read_text(encoding="utf-8"))["scores"]["cleared"]
                                for p in out.glob("*.json")))


if __name__ == "__main__":
    unittest.main()
