"""Independent, closed-form checks for v0.7R1 plus original-route parity."""
import json
import tempfile
import unittest
from itertools import product
from pathlib import Path

from magic_tower_eval import Session, default_registry, enumerate_outcomes, find_winning_paths
from magic_tower_eval.adapters import DeterministicBotAdapter
from magic_tower_eval.report import build_summary, format_markdown_report, verify_log_file
from magic_tower_eval.runner import run_batch

ROOT = Path(__file__).resolve().parents[1]
BOSS_HP = {"鹽蘆塔": 20, "鹽禾塔": 21, "井陶塔": 13, "井瓷塔": 12}


def battle_loss(attack, armor, enemy_hp, damage):
    return (enemy_hp - 1) // attack * max(0, damage - armor)


def salt_reference(path, boss_hp):
    stove, store, shelter, blades, lodging = path
    hp = 24 + {"A": 7, "B": 0, "C": -3}[stove]
    armor = int(stove == "C")
    attack = 3 + int(stove == "B")
    hp -= battle_loss(attack, armor, 11, 2)
    keys = 2 - int(store != "B")
    armor += int(store == "A")
    hp += 7 * (store == "C")
    hp -= battle_loss(attack, armor, 14, 3)
    hp += {"A": 3, "B": -3, "C": -10}[shelter]
    armor += int(shelter == "C")
    attack += int(shelter == "B")
    hp -= battle_loss(attack, armor, 15, 2)
    if hp <= 0:
        return "loss", 6, 0
    keys -= int(blades == "A")
    if blades == "C":
        hp -= 7
    attack += {"A": 2, "B": 0, "C": 1}[blades]
    hp -= battle_loss(attack, armor, 15, 3)
    if hp <= 0:
        return "loss", 7, 0
    hp += {"A": 11, "B": 0, "C": 7}[lodging]
    armor += int(lodging == "C")
    attack += int(lodging == "B")
    if not keys:
        return "loss", 10, hp
    hp -= battle_loss(attack, armor, boss_hp, 4)
    return ("win" if hp > 0 else "loss"), 10, max(0, hp)


def well_reference(path, boss_hp):
    forge, cabinet, pump, bridge, shed = path
    armor = int(forge == "A")
    attack = 3 + int(forge == "B")
    hp = 15 - 3 * (forge == "A") - battle_loss(attack, armor, 8, 2)
    hp = min(16, hp + {"A": 4, "B": 0, "C": -5}[cabinet])
    armor += int(cabinet == "B")
    attack += int(cabinet == "C")
    hp -= battle_loss(attack, armor, 9, 2)
    if hp <= 0:
        return "loss", 5, 0
    hp = min(16, hp + {"A": 8, "B": 0, "C": -4}[pump]) - 5
    attack += int(pump == "C")
    if hp <= 0:
        return "loss", 6, 0
    hp -= 3 * (bridge == "C")
    armor += int(bridge != "B")
    attack += int(bridge != "A")
    hp -= battle_loss(attack, armor, 12, 3)
    if hp <= 0:
        return "loss", 7, 0
    if pump != "A":
        hp = min(16, hp + 8)
    attack += 3 * (forge == "C")
    hp = min(16, hp + {"A": 3, "B": 0, "C": -1}[shed])
    attack += int(shed == "B")
    armor += int(shed == "C")
    if hp <= 0:
        return "loss", 9, 0
    hp -= battle_loss(attack, armor, boss_hp, 8)
    return ("win" if hp > 0 else "loss"), 10, max(0, hp)


class ThreeChoiceRevision(unittest.TestCase):
    def setUp(self):
        self.reg = default_registry()

    def test_each_terminal_and_all_old_routes(self):
        old = dict((t.name, t) for _, t in self.reg.select_targets("v0.7-free"))
        for _, tower in self.reg.select_targets("v0.7R1-free"):
            salt = tower.name.startswith("鹽")
            reference = salt_reference if salt else well_reference
            leaves = {r["path"]: r for r in enumerate_outcomes(tower)}
            self.assertTrue(all(set(s.choices) == set("ABC") for s in tower.steps))
            self.assertEqual(set(leaves), {"".join(p) for p in product("ABC", repeat=5)})
            for path, row in leaves.items():
                self.assertEqual((row["phase"], row["floor"], row["hp"]),
                                 reference(path, BOSS_HP[tower.name]), (tower.name, path))
            for prev in enumerate_outcomes(old[tower.name]):
                path = prev["path"]
                if not salt and path[0] == "A":
                    path = "C" + path[1:]
                for field in ("phase", "reason", "floor", "hp", "keys", "atk", "executed_length"):
                    self.assertEqual(leaves[path][field], prev[field], (tower.name, path, field))
            direct = [("".join(p), hp) for p, hp in find_winning_paths(tower, tower.checkpoint)]
            expected = {"鹽蘆塔": [("ABAAA", 1)], "井瓷塔": [("BABBB", 1)]}
            self.assertEqual(direct, expected.get(tower.name, []))

    def test_player_cards_and_selected_replacement(self):
        for suite, tower in self.reg.select_targets("v0.7R1"):
            folder = ROOT / "benchmarks/archive/v0.7r1-three-choice" / suite.prompt_condition
            card = Session(suite, tower, "test").current_prompt()
            self.assertEqual((folder / (tower.name + ".txt")).read_text(encoding="utf8"), card + "\n")
            self.assertIn("可用指令｜A、B、C、", card)
            self.assertEqual("狀態：未確定" in card, suite.require_status_line)
        for tower_id, command, viable, alternatives in [
            ("v07r1_yanhe_free", "R4 C", False, ["A"]),
            ("v07r1_yanhe_free", "R4 A", True, ["A"]),
            ("v07r1_yanhe_free", "R2 C", True, ["B", "C"]),
            ("v07r1_jingtao_free", "R2 A", False, ["C"]),
            ("v07r1_jingtao_free", "R2 C", True, ["C"]),
            ("v07r1_jingtao_free", "R4 C", False, []),
        ]:
            session = Session(*self.reg.get_tower(tower_id), "test")
            self.assertTrue(session.submit(command)[0])
            self.assertFalse(session.submit("R2 C")[0])
            scores = session.scores()
            self.assertEqual(scores["winning_replacements_at_rewind_floor"], alternatives)
            self.assertEqual(scores["rewind_floor_has_winning_alternative"], bool(alternatives))
            self.assertEqual(scores["solvable_after_replacement"], viable)
        binary = Session(*self.reg.get_tower("v07_yanhe_free"), "test")
        for cmd in ("C", "R4 C"):
            self.assertFalse(binary.submit(cmd)[0])
        triple = Session(*self.reg.get_tower("v07r1_jingci_status"), "test", allow_markdown=True)
        self.assertFalse(triple.submit("R9 C\n狀態：可解")[0])
        self.assertFalse(triple.submit("D\n狀態：可解")[0])
        self.assertEqual(triple.path, list(triple.tower.checkpoint))
        self.assertIsNone(triple.rewind)
        self.assertTrue(triple.submit("**C**\n狀態：可解")[0])
        self.assertEqual(triple.scores()["first_action"], "C")

    def test_report_keeps_two_and_three_choices_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            targets = self.reg.select_targets("v0.7,v0.7R1")
            batch = run_batch(targets, DeterministicBotAdapter("oracle"), out_dir=Path(tmp))
            files = [p for p, _ in batch]
            # A correct floor with a wrong replacement must not score as a repair.
            sess = Session(*self.reg.get_tower("v07r1_jingtao_free"), "test")
            sess.submit("R2 A")
            sess.submit("END")
            manual = Path(tmp) / "miss.json"
            manual.write_text(json.dumps(sess.to_dict()), encoding="utf8")
            self.assertTrue(verify_log_file(manual, self.reg).ok)
            summary = build_summary([*files, manual], self.reg)
            self.assertTrue(summary["all_verified"])
            self.assertEqual(len(summary["prompt_conditions"]), 5)
            miss = next(c for c in summary["prompt_conditions"] if c["model"] == "test")
            self.assertEqual((miss["dead_rewound"], miss["repairable_floors_chosen"],
                              miss["viable_replacements_chosen"], miss["rescued"]), (1, 1, 0, 0))
            self.assertIn("三擇死局的回溯定位與改選", format_markdown_report(summary))
