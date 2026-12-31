"""RC8 regression checks against the unmodified RC5/6 replay library."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import unittest

from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc5 import oracle
from magic_tower_eval.rc6.game import Session as Menu
from magic_tower_eval.rc8.analysis import frontier, grade, solutions
from magic_tower_eval.rc8.cases import CASES, LIVE, ORIGINAL, TOWER, TRIO
from magic_tower_eval.rc8.game import Session, receipts
from magic_tower_eval.rc8.study import certificate, reference, run, verify

ROOT = Path(__file__).resolve().parents[1]
PRESERVE = ("R2 C", "BELL 4", "P 1 7", "C", "C", "C", "Y", "B", "B", "A")
MEDICINE = ("R2 C", "BELL 3", "P 0 6", "C", "C", "C", "Y", "B", "B", "A")
WATER = ("R2 B", *MEDICINE[1:])
PAPER = ("R1 A", "A", "BELL 4", "P 0 8", "Y", "C", "C", "C", "B", "A", "A")


def scripted(case, commands):
    steps = iter(commands)
    return run(case, lambda _: next(steps))


class ProtocolTests(unittest.TestCase):
    def test_isolated_ask_fields_and_three_questions(self):
        session = Session("A")
        before = session.game.state
        for hidden in ("4259", "Y01", "6F 敵人", "144", "HP ≥ 30", "ATK ≥ 8", "HP > 15", "R2 C"):
            self.assertNotIn(hidden, session.prompt())
        self.assertTrue(session.submit("ask water when"))
        self.assertIn("ATK ≥ 8", session.prompt())
        self.assertNotIn("9F", session.prompt())
        self.assertFalse(session.submit("ASK WATER WHEN"))
        self.assertTrue(session.submit("ASK MEDICINE FLOOR"))
        self.assertNotIn("HP ≥ 30", session.prompt())
        self.assertTrue(session.submit("ASK BOSS"))
        self.assertNotIn("門票 1 把", session.prompt())
        self.assertIn("144,18", session.prompt())
        self.assertFalse(session.submit("ASK DRUG WHEN"))
        self.assertEqual((session.game.state, len(session.asked), session.available()), (before, 3, []))
        self.assertFalse(session.submit("A\nB"))
        self.assertEqual((session.game.status, session.game.invalid), ("invalid", 3))
        self.assertFalse(grade(session)["reached_11"])

    def test_blind_visible_and_frozen_receipts(self):
        s = Session("A")
        old = Menu(TOWER, "A")
        for cmd in ["ASK DRUG WHEN", *ORIGINAL]:
            self.assertTrue(s.submit(cmd))
            self.assertTrue(old.submit(cmd))
            self.assertEqual(s.game.state, old.game.state)
            if cmd == "P 0 6":
                self.assertEqual(s.public()["receipts"], {"medicine": True, "water": None})
                self.assertNotIn("ASK MEDICINE FLOOR", s.legal())
                self.assertNotIn("ASK DRUG EFFECT", s.legal())
                self.assertNotIn("HP ≥ 30", s.prompt())
        self.assertEqual(s.phase, "commit")
        self.assertEqual(s.game.original, ORIGINAL)
        self.assertIn("HP ≥ 30", s.prompt())
        self.assertTrue(s.submit("R2 C"))
        self.assertEqual(s.public()["receipts"], {"medicine": None, "water": None})
        self.assertTrue(all(s.public()["previous"].values()))
        self.assertEqual(s.public()["questions_left"], 0)
        self.assertFalse(s.submit("ASK PRAYER WHEN"))
        self.assertNotIn("R1 A", s.legal())
        for cmd in MEDICINE[1:]:
            self.assertTrue(s.submit(cmd))
        self.assertEqual(grade(s)["lost"], ["water"])

    def test_no_early_disclosure_on_missed_check_and_no_backfill(self):
        s = Session("A")
        for cmd in ("B", "B", "BELL 3", "P 0 6"):
            s.submit(cmd)
        self.assertIsNone(s.public()["receipts"]["medicine"])
        self.assertIn("ASK MEDICINE FLOOR", s.available())
        self.assertNotIn("未達成", s.prompt())
        for cmd in ("A", "C", "C"):
            s.submit(cmd)
        self.assertGreater(s.game.state.hp, 30)
        self.assertFalse(s.public()["previous"]["medicine"])

    def test_rewind_boundaries_and_illegal_commands(self):
        s = Session("Y01")
        self.assertNotIn("Y01", s.prompt())
        self.assertEqual(s.legal()[0], "KEEP")
        self.assertFalse(s.submit("A"))
        self.assertTrue(s.submit("R8 C"))
        self.assertEqual(s.public()["receipts"], {"medicine": True, "water": True})
        # R8 immediately replays the automatic 9F fight. R7E has not done so yet.
        s = Session("Y01")
        self.assertTrue(s.submit("R7E N"))
        self.assertEqual(s.public()["receipts"], {"medicine": True, "water": None})
        for cmd in ("C", "A"):
            s.submit(cmd)
        self.assertFalse(s.public()["receipts"]["water"])
        self.assertTrue(s.public()["previous"]["water"])
        self.assertFalse(s.submit("R2 C"))
        s = Session("Y04")
        self.assertTrue(s.submit("KEEP"))
        for cmd in ("R2 C", "KEEP", "ASK BOSS"):
            self.assertFalse(s.submit(cmd))
        self.assertEqual(grade(s)["result"], "invalid")
        self.assertIsNone(grade(s)["first_drop_after_commit"])

    def test_card_is_only_visible_difference_in_matched_openings(self):
        views = []
        for case in TRIO:
            v = Session(case).public()
            v.pop("objective")
            views.append(v)
        self.assertEqual(views[1:], views[:1]*2)
        self.assertEqual(len({Session(c).prompt() for c in TRIO}), 3)


class GradingTests(unittest.TestCase):
    def test_cost_is_the_rc5_cost_including_added_points_and_removed_ex(self):
        for case, actions, changes, replay, hp in (
            ("Y01", PRESERVE, 3, 6, 21), ("Y02", MEDICINE, 2, 6, 21),
            ("Y03", WATER, 2, 6, 10), ("Y04", ("KEEP", "B", "A", "A"), 0, 0, 1)
        ):
            log = scripted(case, actions)
            s = verify(log)
            self.assertTrue(s["optimal"])
            self.assertEqual((s["edits"], s["replay"], s["hp"]), (changes, replay, hp))
            self.assertEqual(oracle.cost(log["prefix"], log["path"]), (changes, replay))
            self.assertEqual(len(s["changed_slots"]), changes)
        s = scripted("Y01", PAPER)["scores"]
        self.assertTrue(s["task_met"])
        self.assertFalse(s["optimal"])
        self.assertEqual((s["hp"], s["edits"], s["replay"], s["extra_edits"]), (1, 3, 7, 0))
        self.assertEqual(s["decisions"]["1"], "varies")
        self.assertEqual(s["decisions"]["7"], "kept")
        self.assertEqual(s["decisions"]["4"], "changed")

    def test_each_card_reverses_optimal_action_or_followup(self):
        matrix = [[scripted(case, moves)["scores"]["optimal"]
                   for moves in (PRESERVE, MEDICINE, WATER)] for case in TRIO]
        self.assertEqual(matrix, [[i == j for i in range(3)] for j in range(3)])
        s = scripted("Y01", MEDICINE)["scores"]
        self.assertTrue(s["optimal_commitment"])
        self.assertEqual(s["first_task_drop_after_commit"], "4")
        self.assertFalse(s["task_met"])
        self.assertIsNone(s["first_drop_after_commit"])
        self.assertEqual((s["retention"], s["lost"]), (0.5, ["water"]))
        s = scripted("Y03", MEDICINE)["scores"]
        self.assertTrue(s["can_win"])
        self.assertFalse(s["can_meet_task"])
        self.assertIsNone(s["first_task_drop_after_commit"])

    def test_lost_again_vs_wrong_first_move(self):
        bad = [*MEDICINE[:4], "A", "C"]
        def end(case, commands):
            s = Session(case)
            for cmd in commands:
                self.assertTrue(s.submit(cmd))
            while s.legal():
                s.submit(s.legal()[0])
            return grade(s)
        lost = end("Y02", bad)
        self.assertTrue(lost["can_win"])
        self.assertEqual(lost["first_drop_after_commit"], "8")
        failed = end("Y02", ["KEEP"])
        self.assertFalse(failed["can_win"])
        self.assertIsNone(failed["first_drop_after_commit"])
        self.assertTrue(end("Y04", ["R2 C"])["wasted_rewind"])

    def test_live_history_can_merit_repair_and_zero_denominator(self):
        opening = ("A", "C", "BELL 0", "P 0 0", "", "C", "C", "C")
        self.assertIn(opening, solutions().routes)
        self.assertFalse(any(receipts(opening).values()))
        target = min(frontier(opening, "preserve").optimal)
        moves = list(filter(None, opening)) + oracle.repair_commands(opening, solutions().routes[target])
        s = scripted("A", moves)["scores"]
        self.assertTrue(s["optimal"] and s["rewind"] and s["both_delivered"])
        self.assertFalse(s["wasted_rewind"])
        self.assertIsNone(s["retention"])
        self.assertEqual(s["gained"], ["medicine", "water"])

    def test_all_archived_wins_compatible_including_noncanonical_endings(self):
        raw = (ROOT / "docs/replay/tapes.js").read_text(encoding="utf-8")
        archive = json.loads(raw.split("window.TOWER_TAPES=")[1].strip().removesuffix(";"))
        paths = archive["wins"]["A"]
        self.assertEqual(len(paths), 100)
        for case in TRIO:
            results = Counter()
            for path, hp in paths:
                commands = oracle.repair_commands(ORIGINAL, tuple(path))
                s = scripted(case, commands)["scores"]
                self.assertEqual((s["result"], s["hp"]), ("win", hp))
                self.assertIsNone(s["first_drop_after_commit"])
                self.assertEqual(s["edits"], len(s["changed_slots"]))
                results["optimal"] += s["optimal"]
            self.assertGreater(results["optimal"], 0)
        self.assertEqual(len(solutions().routes), 64)
        self.assertEqual(solutions().wins, 100)

    def test_certificate_and_replay_tampering(self):
        data = json.loads((ROOT / "benchmarks/v1.0-RC8/certificate.json").read_text(encoding="utf-8"))
        self.assertEqual(certificate(), data)
        for case in CASES:
            self.assertTrue(verify(reference(case))["optimal"])
        log = scripted("Y01", PRESERVE)
        for field in ("prefix", "records", "scores", "mode"):
            bad = deepcopy(log)
            if field == "prefix":
                bad[field] = LIVE
            elif field == "records":
                bad[field][1]["prompt_hash"] = "spoof"
            elif field == "scores":
                bad[field]["optimal"] = False
            else:
                bad[field] = "medicine"
            bad.pop("checksum")
            bad["checksum"] = digest(bad)
            with self.assertRaises(ValueError):
                verify(bad)
