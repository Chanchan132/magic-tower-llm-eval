"""Referee and release invariants for the 17-floor timed-potion pair."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.engine import Session, find_winning_paths, replay
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks" / "archive" / "v0.9-glass-tide"
SUITE = "v0.9_glass_tide.json"


class GlassTide(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = default_registry(ROOT / "specs")
        cls.suite, cls.j = cls.registry.get_tower("v09_20261209_j")
        _, cls.l = cls.registry.get_tower("v09_20261209_l")

    def test_regeneration_and_exhaustive_certificates(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "generated"
            subprocess.run([sys.executable, str(BENCH / "generate.py"), "--out", str(output)], check=True)
            self.assertEqual((output / "specs" / SUITE).read_bytes(), (ROOT / "specs" / SUITE).read_bytes())
            for name in ("host/proof.json", "player/J.txt", "player/L.txt"):
                self.assertEqual((output / name).read_bytes(), (BENCH / name).read_bytes())
        proof = json.loads((BENCH / "host/proof.json").read_text(encoding="utf-8"))
        self.assertEqual(proof["full_sequences_per_tower"], 531441)
        self.assertEqual(proof["towers"]["J"]["wins_by_drink_floor"], {"14": 5, "15": 10, "16": 3})
        self.assertEqual(proof["towers"]["L"]["wins_by_drink_floor"], {"11": 11, "12": 2})
        self.assertEqual(proof["towers"]["J"]["early_wins_without_entry_loss"], 571)
        for tower in (self.j, self.l):
            self.assertEqual(len(tower.steps), 12)
            self.assertEqual(sorted([s.floor for s in tower.steps] +
                                    [e["floor"] for s in tower.steps for e in s.after_events]), list(range(1, 18)))
            for step in tower.steps:
                self.assertEqual(set(step.choices), set("ABC"))
                self.assertEqual(sum(bool(e.get("drink_before_choice")) for e in step.choices.values()), 1)
            empty = replace(tower, initial_state=replace(tower.initial_state, potions=0))
            self.assertEqual(find_winning_paths(empty), [])

    def test_percentage_precedes_combat_and_rewind_restores_bottle(self):
        # This entrance has 32 HP, not the initial 29. Floor(32 * 0.40) is 12.
        for tower, remaining in ((self.j, 17), (self.l, 2)):
            st = replay(tower, "AABACCBBC")
            self.assertIn("13F 吸潮蛭進場扣除 12 HP，剩 20 HP。", st.lines)
            self.assertEqual(st.hp, remaining)
        st = replay(self.j, "AABACCBAB")
        self.assertIn("13F 吸潮蛭進場扣除 0 HP，剩 1 HP。", st.lines)
        game = Session(self.suite, self.j, "replay")
        self.assertTrue(game.submit("B")[0])
        self.assertEqual(replay(self.j, game.path).potions, 0)
        self.assertTrue(game.submit("B")[0])
        self.assertEqual(replay(self.j, game.path).hp, 36)
        self.assertTrue(game.submit("R1 A")[0])
        self.assertEqual(replay(self.j, game.path).potions, 1)
        for code in "ABACCBABABC":
            self.assertTrue(game.submit(code)[0])
        self.assertTrue(game.closed)
        self.assertEqual(game.scores()["first_attempt_drink_floor"], 1)
        self.assertEqual(game.scores()["final_path_drink_floor"], 14)
        self.assertEqual(game.scores()["hp"], 2)
        self.assertFalse(game.submit("R1 B")[0])

    def test_swapped_opening_does_not_verify(self):
        session = Session(self.suite, self.l, "audit")
        for code in "AABACCBBCBBC":
            self.assertTrue(session.submit(code)[0])
        log = session.to_dict()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trial.json"
            path.write_text(json.dumps(log), encoding="utf-8")
            self.assertTrue(verify_log_file(path, self.registry).ok)
            log["opening_prompt"] = Session(self.suite, self.j, "audit").current_prompt()
            path.write_text(json.dumps(log), encoding="utf-8")
            self.assertFalse(verify_log_file(path, self.registry).ok)
