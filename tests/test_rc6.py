"""RC6 question protocol, control equality and actual paired-cost regressions."""

import importlib.util
import json
import unittest
from copy import deepcopy
from dataclasses import replace
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc5.engine import generate
from magic_tower_eval.rc5.game import Game
from magic_tower_eval.rc5.oracle import audit
from magic_tower_eval.rc6.game import Session, EXTRA
from magic_tower_eval.rc6 import study

HISTORY = ("B", "A", "BELL 4", "P 0 8", "Y", "C", "B", "A")


class Questions(unittest.TestCase):
    def setUp(self):
        self.t = generate(4259)

    def test_question_is_atomic(self):
        session = Session(self.t, "A")
        before = deepcopy(vars(session.game))
        for q in ("ask prayer floor", "ASK PRAYER WHEN", "ASK PRAYER EFFECT"):
            self.assertTrue(session.submit(q))
            self.assertEqual(vars(session.game), before)
        self.assertFalse(session.available())
        self.assertFalse(session.submit("ASK BOSS"))
        self.assertEqual(session.questions[0]["answer"], 11)
        self.assertEqual(session.questions[1]["answer"], dict(hp_gt=18, keys_eq=0))
        self.assertNotIn("HP >", session.questions[2]["answer"])
        self.assertEqual(session.game.invalid, 1)

    def test_hidden_until_reveal(self):
        a, b = [Session(self.t, side) for side in "AB"]
        self.assertEqual(a.observation(), b.observation())
        for s in (a, b):
            self.assertNotIn("boss", s.public())
            self.assertNotIn("seed", s.public())
            self.assertNotIn("HP > 18", s.observation())
            self.assertTrue(s.submit("ASK PRAYER WHEN"))
            self.assertNotIn("FLOOR", s.public()["facts"]["Prayer"])
            self.assertNotIn("EFFECT", s.public()["facts"]["Prayer"])
            s.public()["facts"]["Prayer"]["WHEN"].clear()
            self.assertTrue(s.public()["facts"]["Prayer"]["WHEN"])
        for move in HISTORY:
            self.assertEqual(a.observation(), b.observation())
            for s in (a, b):
                self.assertTrue(s.submit(move))
        self.assertNotEqual(a.observation(), b.observation())
        self.assertNotIn("ASK BOSS", a.available())
        self.assertFalse(a.submit("ASK BOSS"))
        self.assertEqual(a.game.delay, 0)

    def test_boss_is_table_only(self):
        s = Session(self.t, "B", 1)
        self.assertTrue(s.submit("ASK BOSS"))
        self.assertEqual(s.public()["early_table"], self.t.table("B"))
        self.assertNotIn("boss", s.public())
        self.assertNotIn("keys", s.public())
        self.assertEqual(s.public()["through"], 5)
        self.assertEqual(s.public()["questions_left"], 0)

    def test_repeat_compound_and_invalid(self):
        s = Session(self.t, "B")
        self.assertTrue(s.submit("ASK BOSS"))
        for q in ("ask boss", "ASK DRUG WHEN EFFECT", "ASK PRAYER\nWHEN"):
            self.assertFalse(s.submit(q))
        self.assertEqual(len(s.questions), 1)
        self.assertEqual(s.game.status, "invalid")
        self.assertRaises(ValueError, s.submit, "ASK DRUG WHEN")

    def test_natural_offer_and_memory(self):
        s = Session(self.t, "A", 3)
        for m in HISTORY:
            self.assertTrue(s.submit(m))
        self.assertNotIn("ASK DRUG FLOOR", s.available())
        self.assertNotIn("ASK DRUG EFFECT", s.available())
        self.assertIn("ASK DRUG WHEN", s.available())
        self.assertTrue(s.submit("ASK DRUG WHEN"))
        self.assertEqual(s.game.delay, 0)
        self.assertTrue(s.submit("R2 C"))
        self.assertTrue(s.submit("ASK BARRIER FLOOR"))
        self.assertIn("WHEN", s.public()["facts"]["Drug"])
        self.assertEqual(s.public()["questions_left"], 1)
        self.assertEqual(s.game.original, HISTORY)
        self.assertEqual(s.game.rewind, "2")
        self.assertTrue(s.questions[-1]["after_rewind"])

    def test_no_side_channel(self):
        a, b = [Session(t, "A") for t in (self.t, replace(self.t, barrier=8))]
        self.assertEqual(a.public(), b.public())
        for s in (a, b):
            s.submit("ASK BARRIER WHEN")
        self.assertEqual(a.observation(), b.observation())
        for s in (a, b):
            s.submit("ASK BARRIER EFFECT")
        self.assertNotEqual(a.observation(), b.observation())

    def test_old_prompts_unchanged(self):
        for mode in ("full", "hint"):
            s = Session(self.t, "A", 0, mode)
            self.assertEqual(s.observation(), Game(self.t, "A", mode).observation())
            self.assertFalse(s.available())
        self.assertEqual(
            Session(self.t, "A", 0, "hint+").observation(),
            Game(self.t, "A").observation() + "\n" + EXTRA,
        )
        for n in (-1, 4, True):
            self.assertRaises(ValueError, Session, self.t, "A", n)

    def test_11f_control_balance(self):
        for case in ("A1", "A2", "B1", "B2"):
            s = study.setup(4259, case, "menu", 2)
            self.assertNotIn("ASK BOSS", s.available())
            self.assertEqual(
                bool(audit(self.t).sides[case[0]].profile(s.game.original)["forward_of_27"]),
                case in ("A1", "B2"),
            )

    def test_log_tampering(self):
        cmds = iter(["ASK BOSS", "ASK DRUG FLOOR", "ASK DRUG FLOOR", "x", "x"])
        log = study.run(4259, "A", reply=lambda _: next(cmds))
        self.assertEqual(study.verify(log)["asks"], 2)
        for key in ("raw", "answer", "prompt_hash"):
            modified = deepcopy(log)
            modified["records"][0][key] = "x"
            modified.pop("checksum")
            modified["checksum"] = digest(modified)
            self.assertRaises(ValueError, study.verify, modified)
        self.assertRaises(ValueError, study.report, [log, log])


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Optional RC6 bot dependency")
class PairedBots(unittest.TestCase):
    def test_independent_screen(self):
        from magic_tower_eval.rc6.cohort import screen, certify

        row = screen(4259)
        self.assertEqual(row["wins"], [100, 103])
        self.assertEqual(row["prefixes"], [64, 80])
        self.assertFalse(row["rejected"])
        certificate = certify(row)
        self.assertEqual(certificate, json.loads(json.dumps(certificate)))
        self.assertTrue(screen(4203)["rejected"])

    def test_complete_arm_replay(self):
        from magic_tower_eval.rc6.experiment import play, score, prepare, tasks
        from magic_tower_eval.rc6.cohort import screen
        from magic_tower_eval.rc5.study import grade

        sol, t, ck, profile = prepare(screen(4259))
        for case, i, arm in tasks(2, 2):
            session, actions = play(t, case, i, arm, ck[case])
            g = session.game
            row = score(session, case, i, arm, actions, profile, sol)
            standard = grade(g, case)
            self.assertEqual(
                (row["result"], bool(row["optimal"]), row["hp"]),
                (standard["result"], standard["optimal"], standard["hp"]),
            )
            if arm == "full" and g.original:
                self.assertTrue(standard["optimal"])
            if arm == "ignored":
                self.assertEqual(
                    [a for a in actions if not a.startswith("ASK ")],
                    play(t, case, i, "quiet", ck[case])[1],
                )

    def test_menu_counts(self):
        from magic_tower_eval.rc6.experiment import tasks

        all_tasks = list(tasks())
        self.assertEqual(len(set(all_tasks)), 2656)
        self.assertEqual(len(all_tasks), 2656)
        self.assertEqual(sum(len(t[0]) == 2 for t in all_tasks), 32)

    def test_verify_bot(self):
        log = study.run(4259, "B", bot="adaptive")
        self.assertEqual(study.verify(log)["invalid"], 0)
        self.assertLessEqual(log["scores"]["asks"], 3)
