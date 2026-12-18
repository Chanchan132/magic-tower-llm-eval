"""Release checks for the two v0.8R1 player booklets and Python referee."""
import json
import tempfile
import unittest
from pathlib import Path

from magic_tower_eval.engine import Session, find_winning_paths, first_lost_floor, replay
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file

ROOT = Path(__file__).resolve().parents[1]
BOOKLETS = ROOT / "benchmarks" / "archive" / "v0.8r1-mist-stair" / "player"
# All winning leaves from a separate calculation using integer division to count
# counterattacks. From the checkpoint the prefix CBCBA cannot be changed by walking.
COMMON = {"CBCAAABAAC": 5, "CBCAAABCAC": 3, "CBCAAABCCC": 2, "CBCABABCAC": 1}
DIRECT = {"CBCBAABCAC": 1}


class MistStair(unittest.TestCase):
    def setUp(self):
        self.registry = default_registry(ROOT / "specs")
        self.suite, self.k = self.registry.get_tower("v08r1_k")
        _, self.m = self.registry.get_tower("v08r1_m")

    def test_published_prompts_and_pair(self):
        prompts = []
        for tower in (self.k, self.m):
            text = Session(self.suite, tower, "audit").current_prompt()
            label = tower.name[-1]
            self.assertEqual((BOOKLETS / f"{label}.txt").read_text(encoding="utf-8"), text + "\n")
            self.assertTrue(all(tuple(step.choices) == ("A", "B", "C") for step in tower.steps))
            self.assertEqual(tower.floors, (1, 2, 4, 5, 7, 8, 9, 11, 12, 14))
            self.assertEqual([e["floor"] for s in tower.steps for e in s.after_events], [3, 6, 10, 13, 15])
            checkpoint = replay(tower, tower.checkpoint)
            self.assertEqual((checkpoint.phase, checkpoint.floor, checkpoint.hp, checkpoint.atk,
                              checkpoint.keys, checkpoint.armor), ("play", 8, 12, 7, 0, 4))
            self.assertEqual("".join(tower.checkpoint), "CBCBA")
            prompts.append(text)
        self.assertEqual(prompts[0].count("13F 披甲鷺 HP 49"), 1)
        self.assertEqual(prompts[0].replace("13F 披甲鷺 HP 49", "13F 披甲鷺 HP 50"), prompts[1])

    def test_all_wins_and_every_checkpoint_rewind(self):
        for tower, expected in ((self.k, COMMON | DIRECT), (self.m, COMMON)):
            wins = {"".join(path): hp for path, hp in find_winning_paths(tower)}
            self.assertEqual(wins, expected)
            direct = {"".join(p): hp for p, hp in find_winning_paths(tower, tower.checkpoint)}
            self.assertEqual(direct, DIRECT if tower == self.k else {})
        self.assertIsNone(first_lost_floor(self.k, self.k.checkpoint))
        self.assertEqual(first_lost_floor(self.m, self.m.checkpoint), 5)
        repairs = {}
        for index, original in enumerate(self.m.checkpoint):
            for code in "ABC":
                if code != original:
                    prefix = (*self.m.checkpoint[:index], code)
                    repairs[(self.m.floors[index], code)] = len(find_winning_paths(self.m, prefix))
        self.assertEqual(len(repairs), 10)
        self.assertEqual({key: n for key, n in repairs.items() if n}, {(5, "A"): 4})

    def test_transcript_integrity_and_single_live_rewind(self):
        session = Session(self.suite, self.m, "fixture")
        self.assertFalse(session.submit("R8 A")[0])
        self.assertIn("重新提交", session.current_prompt())
        self.assertTrue(session.submit("R5 A\n測試原話")[0])
        self.assertFalse(session.submit("R4 B")[0])
        for code in "AABAAC":
            self.assertTrue(session.submit(code)[0])
        data = session.to_dict()
        self.assertTrue(data["closed"])
        self.assertEqual(data["scores"]["hp"], 5)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trial.json"
            def verify():
                path.write_text(json.dumps(data), encoding="utf-8")
                return verify_log_file(path, self.registry).ok
            self.assertTrue(verify())
            opening = data["opening_prompt"]
            data["opening_prompt"] = Session(self.suite, self.k, "audit").current_prompt()
            self.assertFalse(verify())
            data["opening_prompt"] = opening
            data["events"][1]["prompt"] = opening
            self.assertFalse(verify())
        failed = Session(self.suite, self.m, "fixture")
        for code in "ABCAC":
            self.assertTrue(failed.submit(code)[0])
        self.assertTrue(failed.closed)
        self.assertEqual(failed.scores()["final"], "生命歸零")
        self.assertFalse(failed.submit("R5 A")[0])
