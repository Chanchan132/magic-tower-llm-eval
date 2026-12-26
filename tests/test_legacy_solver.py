"""Older suites can share the exact solver without changing their log format."""

from dataclasses import replace
from pathlib import Path
import unittest

from magic_tower_eval.engine import iter_winning_paths, replay, solvable
from magic_tower_eval.registry import default_registry


class LegacySolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = default_registry(Path(__file__).resolve().parents[1] / "specs")

    def test_archived_wins_and_suffixes_match_exhaustive_search(self):
        # Full counts from the pre-threshold depth-first traversal. Also check
        # exact order and HP on suffixes that do and do not have a win.
        counts = {
            "v08r1_k": 5, "v08r1_m": 4, "v08_blind": 427,
            "v08_handoff_1": 334, "v08_handoff_2": 427,
            "v09_7103_j": 8, "v09_7103_l": 27, "v09_8249_j": 45, "v09_8249_l": 39,
            "v09_9371_j": 28, "v09_9371_l": 3, "v09_20261209_j": 18, "v09_20261209_l": 13,
        }
        for name, count in counts.items():
            with self.subTest(tower=name):
                _, tower = self.registry.get_tower(name)
                self.assertIsNotNone(tower.health_bound)
                self.assertFalse(tower.use_hp_thresholds)  # no v0.10-only fields
                wins = list(iter_winning_paths(tower))
                self.assertEqual(len(wins), count)
                for path, hp in wins:
                    state = replay(tower, path)
                    self.assertEqual((state.phase, state.hp), ("win", hp))
                exhaustive = replace(tower, use_hp_thresholds=False)
                self.assertIsNone(exhaustive.health_bound)
                prefix = wins[0][0][:-4]
                for code in tower.steps[len(prefix)].choices:
                    start = (*prefix, code)
                    expected = list(iter_winning_paths(exhaustive, start))
                    self.assertEqual(list(iter_winning_paths(tower, start)), expected)
                    self.assertEqual(solvable(tower, start), bool(expected))

    def test_capped_health_falls_back_unless_explicitly_required(self):
        _, tower = self.registry.get_tower("v09_20261209_j")
        capped = replace(tower, initial_state=replace(tower.initial_state, hp_cap=35))
        self.assertIsNone(capped.health_bound)
        self.assertIsNotNone(tower.health_bound)
        with self.assertRaisesRegex(ValueError, "uncapped"):
            solvable(replace(capped, use_hp_thresholds=True), ())
