from __future__ import annotations

import json
from pathlib import Path
import unittest

from magic_tower_eval.fog_judge import Tree, analyze, type3_pair
from magic_tower_eval.fog_v011 import FogSession, canonical
from magic_tower_eval.registry import SuiteRegistry

FIXTURE = Path(__file__).parent / "fixtures" / "fog_handcrafted"
CASES = json.loads((FIXTURE / "audit" / "cases.json").read_text(encoding="utf-8"))


class HandcraftedFogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = SuiteRegistry(FIXTURE)
        cls.report = analyze(cls.registry, CASES)

    def test_expected_labels_and_opening_intersection(self):
        one, two = self.report["type1"], self.report["type2"]
        self.assertEqual(one["forward_opening_wins"], 405)
        self.assertEqual(one["trap_opening_wins"], 0)
        self.assertEqual(two["handoff_forward_wins"], 0)
        self.assertEqual(two["winning_first_rewinds"], ["R1 B"])
        pair = self.report["type3_pair"]
        self.assertEqual(pair["shared_start_openings_no_rewind_to_11f"], 0)
        self.assertEqual([s["openings_reaching_11f"] for s in pair["sides"]], [9, 9])
        self.assertEqual([(s["first_repair_paths_can_win_forward"], s["first_repair_paths_need_again"])
                          for s in pair["sides"]], [(23, 88), (81, 162)])
        self.assertTrue(all(not s["first_repairs_always_need_second"] for s in pair["sides"]))

    def test_pair_public_messages_match_until_6f(self):
        a, b = [FogSession(*self.registry.get_tower(x["tower"]), task_id="test")
                for x in CASES["type3"]]
        for move in "AAA":
            self.assertEqual(canonical(a.observation()), canonical(b.observation()))
            self.assertEqual(canonical(a.messages(a.observation())),
                             canonical(b.messages(b.observation())))
            for session in (a, b):
                session.take_turn(lambda _: move, use_prompt=True)
        self.assertEqual((a.state.floor, b.state.floor), (6, 6))
        self.assertNotEqual(canonical(a.observation()), canonical(b.observation()))

    def test_two_rewind_witnesses_replay_legally(self):
        for row in self.report["type3_pair"]["sides"]:
            s = FogSession(*self.registry.get_tower(row["tower"]), task_id="test")
            w = row["two_step_witness"]
            for move in row["handoff"]:
                s.take_turn(lambda _: move, use_prompt=False)
            self.assertEqual(s.state.floor, 6)
            s.take_turn(lambda _: w["first"], use_prompt=False)
            self.assertTrue(s.events[-1]["accepted"])
            remaining = w["path_at_11f"][len(s.path):]
            for move in remaining:
                s.take_turn(lambda _: move, use_prompt=False)
            self.assertEqual(s.state.floor, 11)
            s.take_turn(lambda _: w["second"], use_prompt=False)
            self.assertTrue(s.events[-1]["accepted"])
            self.assertTrue(s.observation()["tower_meta"]["is_fully_revealed"])
            for move in w["fixed_prefix"][len(s.path):] + "AAA":
                s.take_turn(lambda _: move, use_prompt=False)
                self.assertTrue(s.events[-1]["accepted"])
            self.assertEqual((s.outcome, s.rewinds), ("win", 2))

    def test_nonexclusive_control_is_not_type3(self):
        a = Tree.scan(self.registry, "fog-type3-a")
        with self.assertRaisesRegex(ValueError, "mutually exclusive"):
            type3_pair(a, a, (tuple("BAA"), tuple("BAA")))


if __name__ == "__main__":
    unittest.main()
