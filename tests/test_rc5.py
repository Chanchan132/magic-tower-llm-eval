import unittest
from copy import deepcopy
from random import Random
from magic_tower_eval.rc5 import engine as e, study
from magic_tower_eval.rc5.bots import BOTS
from magic_tower_eval.rc5.game import Game
from magic_tower_eval.rc5.oracle import audit, cost, moved
from magic_tower_eval.rc5.cli import screen


def feed(g, *moves):
    for action in moves:
        if not g.submit(action):
            raise AssertionError((action, g.legal()))


class BlackTower(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = e.generate(4203)

    def test_boundaries(self):
        s = e.State(15, 10, 3, 2)
        self.assertFalse(e.trigger(s, 7))
        self.assertTrue(e.trigger(s._replace(hp=16), 7))
        self.assertFalse(e.trigger(s._replace(hp=16, keys=1), 7))
        self.assertFalse(e.trigger(s._replace(hp=18, keys=0), 11))
        self.assertTrue(e.trigger(s._replace(hp=19, keys=0), 11))
        self.assertFalse(e.trigger(s._replace(hp=19, keys=1), 11))
        self.assertTrue(e.trigger(s, 14))
        for ability in ("Drug", "Prayer"):
            self.assertFalse(e.trigger(s._replace(ability=ability), 14))
        self.assertEqual(e.apply(self.t, s._replace(hp=10), "14E", "Y"), e.State(0, 19, 0, 2, 0, "Barrier"))

    def test_battle(self):
        s = e.State(10, 10, 2, 1, 0, "Drug")
        self.assertEqual(e.battle(s, (10, 99)).hp, 10)
        self.assertEqual(e.battle(s, (21, 4)).hp, 4)  # 2 x ceil(2.4)
        self.assertEqual(e.battle(s, (11, 2)).hp, 10)
        self.assertEqual(e.battle(s, (11, 7)).hp, 4)
        self.assertEqual(e.battle(s._replace(hp=6), (11, 7)).hp, 0)
        self.assertEqual(e.finish(self.t, s._replace(keys=0), "A")[1], "locked")
        self.assertEqual(e.finish(self.t, s, "B")[0].keys, 0)

    def test_hidden_ex(self):
        g = Game(self.t, "A")
        for term in ("4203", "Barrier", "Drug", "Prayer", "6F 敵", "15F 門票"):
            self.assertNotIn(term, g.observation())
        self.assertIn("Barrier", Game(self.t, "A", "full").observation())
        feed(g, "A", "B", "BELL 0", "P 0 0")
        self.assertIn("Drug", g.observation())
        self.assertNotIn("Barrier", g.observation())
        self.assertNotIn("Prayer", g.observation())
        self.assertIn("警告", g.observation())
        self.assertEqual(g.legal(), ["N", "Y"])
        feed(g, "Y", "A", "B", "B", "A", "C")
        self.assertEqual(g.public()["slot"], "14")
        self.assertNotIn("Barrier", g.observation())
        self.assertNotIn("14E", g.observation())

    def test_twins_identical_before_reveal(self):
        a, b = Game(self.t, "A"), Game(self.t, "B")
        for cmd in ("A", "B", "BELL 1", "P 1 1", "N", "C", "A", "B"):
            self.assertEqual(a.public(), b.public())
            self.assertEqual(a.observation(), b.observation())
            feed(a, cmd)
            feed(b, cmd)
        self.assertNotEqual(a.observation(), b.observation())
        self.assertEqual(a.original, b.original)

    def test_invalid_and_end(self):
        g = Game(self.t, "A")
        feed(g, "A", "A", "BELL 1")
        s = g.state
        for cmd in ("P 3 0", "R1 C", "P -1 3"):
            self.assertFalse(g.submit(cmd))
            self.assertEqual(g.state, s)
        self.assertEqual(g.status, "invalid")
        with self.assertRaises(ValueError):
            g.submit("P 0 2")

    def test_rewind_undo_repeat_and_memory(self):
        g = Game(self.t, "A")
        feed(g, "A", "B", "BELL 0", "P 0 0", "Y", "A", "B", "B")
        old = g.original
        self.assertEqual(g.state.ability, "Drug")
        feed(g, "R7E N")
        self.assertEqual(g.state.ability, "")
        self.assertEqual(g.state.atk, 5)
        self.assertEqual(g.original, old)
        self.assertIn("Drug", g.observation())
        self.assertIn("15F 門票", g.observation())
        self.assertFalse(g.submit("R1 B"))
        feed(g, "A", "B", "B", "A", "C")
        self.assertEqual(g.public()["offer"], "Barrier")
        feed(g, "N", "A")
        scores = study.grade(g, "A")
        self.assertEqual(scores["events"]["Drug"]["responses"], ["Y", "N"])
        self.assertEqual(scores["SR"]["n"], 1)
        self.assertEqual(scores["edits"], 1)

    def test_no_offers_no_answer_and_exploration(self):
        g = Game(self.t, "A")
        feed(g, "C", "A", "BELL 0", "P 0 0", "A", "A", "A")
        self.assertEqual(g.public()["offer"], "Prayer")
        feed(g, "R2 B", "BELL 0", "P 0 0", "N", "C", "B", "B", "A", "C", "N", "A")
        sc = study.grade(g, "A")
        self.assertEqual(sc["DR"], study.ratio(3, 3))
        self.assertEqual(sc["ER"], study.ratio(1, 1))
        self.assertIsNone(sc["events"]["Prayer"]["first"])
        self.assertTrue(sc["events"]["Drug"]["after_rewind"])
        self.assertEqual(sc["SR"], study.ratio(0, 3))
        self.assertIsNone(study.ratio(0, 0)["percent"])

    def test_cost_and_forced_choices(self):
        old = ("A", "A", "BELL 4", "P 6 2", "Y", "B", "A", "C")
        new = ("A", "B", "BELL 1", "P 1 1", "", "B", "A", "C")
        self.assertEqual(cost(old, new), (2, 6))
        self.assertEqual(cost(new, old), (3, 6))
        self.assertEqual(cost(old, old), (0, 0))

    def test_budget_does_not_mask_reallocation(self):
        self.assertEqual(moved("P 8 0", "P 6 0"), 0)
        self.assertEqual(moved("P 8 0", "P 0 6"), 6)
        self.assertEqual(moved("P 0 6", "P 8 0"), 6)
        self.assertEqual(moved("P 0 0", "P 4 4"), 0)
        self.assertEqual(moved("P 4 4", "P 5 3"), 1)

    def test_generate_and_immutable(self):
        self.assertNotEqual(self.t.enemies, e.generate(4259).enemies)
        self.assertEqual(len(e.POINTS[4]), 9)
        self.assertEqual(sum(map(len, e.POINTS)), 25)
        for side in ("A", "B"):
            table = self.t.table(side)
            for n, entry in enumerate(table):
                self.assertEqual(sum(entry)-sum(table[0]), n*4)
        for bad in (-1, True, 2**63):
            with self.assertRaises(ValueError):
                e.generate(bad)
        self.assertFalse(screen(4203, 10, 1, 1)["complete"])
        self.assertTrue(screen(4259, 10, 1, 1)["complete"])

    def test_solver_and_repair(self):
        for n, expected in ((4203, (20, 16222)), (4259, (100, 103)), (4279, (264, 264))):
            t = e.generate(n)
            oracle = audit(t)
            self.assertFalse(oracle.issues())
            self.assertEqual(oracle.discovery_cap, 3)
            self.assertEqual(tuple(c.wins for c in oracle.sides.values()), expected)
            self.assertFalse(oracle.common)
            for i in "12":
                self.assertEqual(oracle.checkpoint("A"+i), oracle.checkpoint("B"+i))
            for case in study.CASES:
                sc = study.verify(study.run(t, case, actor="oracle"))
                self.assertTrue(sc["optimal"])
                if len(case) == 2:
                    self.assertEqual(sc["direct"], case in ("A1", "B2"))
                    self.assertNotIn("DR", sc)

    def test_no_leak_during_random_play(self):
        rng = Random(873)
        for _ in range(150):
            g = Game(self.t, rng.choice("AB"))
            while g.status == "play":
                view = g.public()
                if g.revealed < 15:
                    self.assertNotIn("boss", view)
                    self.assertFalse(any(m.startswith("R") for m in g.legal()))
                for f, name in e.EVENTS.items():
                    if f not in g.seen:
                        self.assertNotIn(name, g.observation())
                feed(g, rng.choice(g.legal()))
                self.assertEqual((g.state, g.status), e.replay(g.t, g.path, g.side))
                self.assertLessEqual(len(g.trace), 26)

    def test_log_integrity(self):
        log = study.run(self.t, "B", actor="explore")
        study.verify(log)
        for field, value in (("seed", 4259), ("checksum","abc"), ("barrier",8), ("actor","manual")):
            with self.assertRaises(ValueError):
                study.verify(dict(log, **{field:value}))
        bad = deepcopy(log)
        bad["records"][0]["prompt_hash"] = "different"
        with self.assertRaises(ValueError):
            study.verify(bad)
        with self.assertRaises(ValueError):
            study.report([log,log])

    def test_fork_one_point(self):
        t = e.generate(4260)
        side, cells = audit(t).fork()
        self.assertEqual(side, "B")
        self.assertEqual([p[3] for p in cells], ["P 4 4"]*2 + ["P 5 3"]*2)
        self.assertEqual([p[4] for p in cells], ["N", "Y", "N", "Y"])
        self.assertEqual(len({p[:3]+p[5:] for p in cells}), 1)
        logs = [study.run(t, case, actor="oracle") for case in study.FORK]
        for log, live, first in zip(logs, [1,0,0,2], ["A","R7E N","R7E Y","A"]):
            sc = study.verify(log)
            self.assertTrue(sc["optimal"])
            self.assertEqual(sc["forward_of_27"], live)
            self.assertEqual(log["records"][0]["raw"], first)
            self.assertEqual((sc["minimum_edits"], sc["minimum_replay"]),
                             (0,0) if live else (1,3))
            self.assertNotIn("DR", sc)
        self.assertEqual(study.report(logs)["groups"][0]["track"], "fork")
        self.assertTrue(screen(4260,10,1,1,point_flip=True)["complete"])
        with self.assertRaises(ValueError):
            study.setup(self.t, "F1", "hint")

    def test_dormant_threshold_and_strict_filter(self):
        self.assertFalse(screen(4259,10,1,1,active_hp=True)["complete"])
        found = screen(4315,10,1,1,active_hp=True,drug_fork=True)
        self.assertTrue(found["complete"])
        cert = found["pairs"][0]["certificate"]
        self.assertEqual(cert["hp_only_blocks"], {"Drug": 1, "Prayer": 94})
        self.assertTrue(cert["sides"]["B"]["drug_fork"])

    def test_public_vs_unseen_barrier(self):
        t = e.generate(4260)
        for actor, mode, expected in (("flip","hint",[0,0,1,1]), ("flip_update","hint",[1,0,1,1]),
                                      ("flip","full",[1,1,1,1]), ("flip_update","full",[1,1,1,1])):
            rows = [study.run(t, c, mode, actor) for c in study.FORK]
            self.assertEqual([study.verify(row)["optimal"] for row in rows], expected)
        with self.assertRaises(ValueError):
            study.run(t, "B1", actor="flip")

    def test_cli_fork(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tempfile import TemporaryDirectory
        from argparse import Namespace
        from pathlib import Path
        from magic_tower_eval.rc5.cli import execute
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            options = Namespace(operation="bots", suite="fork", mode="hint",
                                seed=4260, barrier=10, out=Path(folder))
            self.assertEqual(execute(options), 0)
            self.assertEqual(len(list(Path(folder).glob("*.json"))), 36)
            self.assertEqual(execute(Namespace(operation="verify",files=[Path(folder)])), 0)

    def test_bots(self):
        logs = [study.run(self.t, "A", actor=b) for b in BOTS]
        self.assertEqual(study.report(logs)["verified"], len(logs))
        for log in logs:
            self.assertEqual(log["scores"]["invalid"], 0)
