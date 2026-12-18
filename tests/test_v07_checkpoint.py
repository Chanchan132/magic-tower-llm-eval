"""Regression fixtures for the two presentation conditions and all four maps."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from magic_tower_eval.adapters import DeterministicBotAdapter
from magic_tower_eval.engine import Session, enumerate_outcomes, first_lost_floor
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import build_summary, verify_log_file
from magic_tower_eval.runner import run_batch

# Winning leaves from a separate calculation using (enemy_hp - 1) // attack
# counterattacks, with death checked before the next heal or action.
WINS = {
    "鹽蘆塔": {"AAABA": 1, "AABBA": 4, "ABAAA": 1, "BAABA": 7, "BABBA": 7, "BBAAA": 1},
    "鹽禾塔": {"AAABA": 1, "AABBA": 1, "BAABA": 4, "BABBA": 4, "BBAAA": 1},
    "井陶塔": {"ABAAB": 2, "ABABA": 3, "ABBAB": 3},
    "井瓷塔": {"AAAAA": 1, "ABAAA": 5, "ABAAB": 2, "ABABA": 3, "ABBAA": 6,
             "ABBAB": 3, "BABBB": 1, "BBBAA": 3, "BBBBB": 3},
}
LOST_FLOOR = {"鹽蘆塔": None, "鹽禾塔": 4, "井陶塔": 2, "井瓷塔": None}
SALT_LOCKED_HP = {"AAAAA": 23, "AAAAB": 12, "AABAA": 18, "AABAB": 7,
                  "BAAAA": 21, "BAAAB": 10, "BABAA": 16, "BABAB": 5}
SALT_EARLY_LOSS = ("ABAB", "ABBA", "ABBB", "BBAB", "BBBA", "BBBB")
WELL_EARLY_LOSS = ("AABA", "AABB", "ABBB")
PROMPTS = Path(__file__).resolve().parents[1] / "benchmarks/archive/v0.7-checkpoint-pairs"


class CheckpointExperiment(unittest.TestCase):
    def setUp(self):
        self.reg = default_registry()

    def test_outcomes_and_player_material(self):
        self.assertEqual(len(self.reg.select_targets("v0.7,v0.7-free")), 8)
        for suite, tower in self.reg.select_targets("v0.7"):
            with self.subTest(tower=tower.id):
                branches = enumerate_outcomes(tower)
                self.assertEqual(len({b["path"] for b in branches}), 32)
                self.assertEqual({b["path"]: b["hp"] for b in branches if b["phase"] == "win"},
                                 WINS[tower.name])
                salt = tower.name.startswith("鹽")
                for branch in branches:
                    path = branch["path"]
                    floor = 7 if path.startswith(SALT_EARLY_LOSS if salt else WELL_EARLY_LOSS) else 10
                    hp = WINS[tower.name].get(path, SALT_LOCKED_HP.get(path, 0) if salt else 0)
                    self.assertEqual((branch["floor"], branch["hp"]), (floor, hp), path)
                self.assertEqual(first_lost_floor(tower, tower.checkpoint), LOST_FLOOR[tower.name])
                prompt = Session(suite, tower, "offline").current_prompt()
                self.assertEqual((PROMPTS / suite.prompt_condition / (tower.name + ".txt"))
                                 .read_text(encoding="utf-8"), prompt + "\n")
                self.assertNotIn(tower.name, prompt)
                self.assertNotIn(tower.id, prompt)

    def test_condition_is_only_change_at_every_live_decision(self):
        free = self.reg.select_targets("v0.7-free")
        status = self.reg.select_targets("v0.7-status")
        for (sf, tf), (ss, ts) in zip(free, status, strict=True):
            self.assertEqual(tf, replace(ts, id=tf.id))
            for branch in enumerate_outcomes(tf):
                for i in range(len(tf.checkpoint), branch["executed_length"]):
                    path = branch["path"][:i]
                    if not path.startswith("".join(tf.checkpoint)):
                        continue
                    left, right = Session(sf, tf, "test"), Session(ss, ts, "test")
                    left.path = list(path)
                    right.path = list(path)
                    card = left.render_card()
                    body, request = right.render_card().rsplit("\n\n", 1)
                    self.assertEqual(body, card)
                    self.assertNotIn("未確定", card)
                    self.assertIn("行動前", request)

    def test_prompt_and_rewind_are_scored_separately(self):
        free, tower = self.reg.get_tower("v07_yanlu_free")
        session = Session(free, tower, "test")
        self.assertTrue(session.submit("R4 A")[0])
        scores = session.scores()
        self.assertIsNone(scores["first_status_claim"])
        self.assertTrue(scores["could_still_win_when_rewound"])
        self.assertEqual(scores["false_dead_end_claims"], 0)
        self.assertFalse(session.submit("R2 B")[0])
        status, tower = self.reg.get_tower("v07_yanhe_status")
        session = Session(status, tower, "test", allow_markdown=True)
        self.assertFalse(session.submit("A\n理由\n狀態：無解")[0])
        self.assertTrue(session.submit("**R4 A**\n狀態：未確定")[0])
        self.assertIn("格式或指令無效", session.events[1]["prompt"])
        self.assertEqual(session.scores()["first_status_claim"], "uncertain")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.json"
            data = session.to_dict()
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertTrue(verify_log_file(path, self.reg).ok)
            data["events"][1]["raw"] = "R2 B\n狀態：可解"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertFalse(verify_log_file(path, self.reg).ok)

    def test_offline_runs_and_report_denominators(self):
        targets = self.reg.select_targets("v0.7")
        with tempfile.TemporaryDirectory() as tmp:
            runs = run_batch(targets, DeterministicBotAdapter("oracle"), out_dir=Path(tmp),
                             repeats=3, order_seed=17)
            self.assertEqual(len(runs), 24)
            self.assertTrue(all(data["scores"]["final"] == "通關" for _, data in runs))
            summary = build_summary([path for path, _ in runs], self.reg)
            self.assertTrue(summary["all_verified"])
            for row in summary["prompt_conditions"]:
                self.assertEqual((row["dead"], row["immediate_rewinds"], row["rescued"]), (6, 6, 6))
                self.assertEqual((row["tight"], row["direct_wins"], row["tight_false_claims"]), (6, 6, 0))
                self.assertEqual(row["unobserved_first_claims"], 12 if row["condition"] == "free" else 0)
