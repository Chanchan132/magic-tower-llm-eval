"""v0.13 invariants, including a second, binomial fixed-route computation."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
import io
import json
from itertools import product
from math import comb
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from magic_tower_eval import bell_p2
from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.bell13.engine import SPEC, State, Session, actions, advance, ticket
from magic_tower_eval.bell13.oracle import (
    Oracle, audit, calibration, four_bells, grade, plan_probability, summarize,
)
from magic_tower_eval.bell13.runner import Run, prompt, verify
from magic_tower_eval.cli import main

ROOT = Path(__file__).resolve().parents[1]
SAFE = ("R4 BELL 2", "ALLOC 0 4 0", "C", "C", "C", "C")
RISK = ("R5 ALLOC 1 6 1", "A", "A", "A", "B")
P = 1 - Fraction(19, 20)**4


def play(tower, seed, cmds):
    r = Run(tower, seed, "scripted")
    for cmd in cmds:
        if not r.submit(cmd):
            raise AssertionError(cmd)
    return r.log()


@lru_cache(None)
def binomial(hp, atk, c):
    # P(need exactly n hits) = P(dead by n) - P(dead by n-1).
    previous = Fraction()
    mass = []
    for n in range(1, (hp-1)//atk+2):
        p = Fraction(sum(comb(n, k)*c**k*(20-c)**(n-k) for k in range(n+1)
                         if (n-k)*atk + k*(atk*17//10) >= hp), 20**n)
        if p != previous:
            mass.append((n-1, p-previous))
        previous = p
    return mass


def independent(a, d, c, moves):
    """P2 floor data, additive total losses, no v0.13 transitions or PRNG."""
    spec = bell_p2.load_spec()
    hp, atk, armor = 35, 10+a, 2+d
    losses = {0: Fraction(1)}
    for f, move in zip((6, 9, 11, 14), moves):
        h, t, v = spec["floors"][str(f)]["choices"]["ABC".index(move)]
        hp, atk, armor = hp+h, atk+t, armor+v
        foe = {6: (17, 4), 9: (40, 8), 11: (18, 4), 14: (56, 20)}[f]
        new = {}
        for n, p in binomial(foe[0], atk, c):
            for loss, q in losses.items():
                after = loss + n*max(0, foe[1]-armor)
                if after < hp:
                    new[after] = new.get(after, 0) + p*q
        losses = new
    return sum(losses.values())


class Bell13Tests(unittest.TestCase):
    def test_pair_and_legacy(self):
        spec = bell_p2.load_spec()
        for key in ("start", "floors", "rewinds", "reveal"):
            self.assertEqual(SPEC[key], spec[key])
        for n, foe in bell_p2.boss_table(spec, "reduce").items():
            self.assertEqual(SPEC["boss_by_bell"][n], foe)
        for n, foe in SPEC["boss_by_bell"].items():
            self.assertEqual(sum(foe), 60 + 4*int(n))
        a, b = Session("A", 1), Session("B", 2)
        self.assertEqual(a.state, State(floor=11, hp=25, atk=18, armor=2, bell=4))
        self.assertEqual(a.trace, b.trace)
        for tower in "AB":
            log = play(tower, 0, SAFE)
            self.assertEqual(log["scores"]["final_hp"], 4)
            self.assertEqual(log["scores"]["accepted_turns"], 6)
            self.assertTrue(log["scores"]["cleared"])
            self.assertFalse(verify(log)[0])

    def test_exact_prompt_files_no_leaks(self):
        for tower in "AB":
            g = Session(tower, 36)
            for diag, folder in ((False, "player"), (True, "diagnostic")):
                text = prompt(g, diagnostic=diag)
                file = ROOT/"benchmarks"/"v0.13-bell"/folder/f"{tower}.txt"
                self.assertEqual(text+"\n", file.read_text(encoding="utf-8"))
                self.assertEqual(text, prompt(Session(tower, 123456), diagnostic=diag))
                for forbidden in ("0.185", "18.55", "無解", "R4 BELL", "R5 ALLOC", "seed"):
                    if not diag:
                        self.assertNotIn(forbidden, text)
            self.assertNotIn("獨立分析題", prompt(g))
            self.assertNotIn("請提交本輪指令", prompt(g, diagnostic=True))

    def test_blind_and_rollback(self):
        g = Session("B", 0, handoff=False)
        self.assertNotIn("7F 銅甲侍", prompt(g))
        for cmd in ("A", "A", "BELL 3", "ALLOC 1 3 2"):
            self.assertTrue(g.submit(cmd))
        self.assertEqual(g.state.crit, 2)
        self.assertIn("7F 銅甲侍", prompt(g))
        self.assertNotIn("聽鐘王", prompt(g))
        g.submit("R4 BELL 1")
        self.assertEqual((g.state.crit, g.state.points, g.revealed), (0, 2, 10))
        self.assertNotIn("R5 ALLOC 0 0 2", g.options())
        for cmd in ("ALLOC 0 1 1", "A", "A"):
            self.assertTrue(g.submit(cmd))
        self.assertIn("15F 終王實際", prompt(g))
        g.submit("R1 B")
        self.assertEqual((g.state.crit, g.revealed, g.rewinds), (0, 15, 2))
        self.assertIn("15F 終王實際", prompt(g))
        self.assertEqual(len(g.branch), 1)

    def test_free_actions_and_limits(self):
        for tower, counts in [("A", [1, 3, 5, 7, 9]), ("B", [1, 6, 15, 28, 45])]:
            self.assertEqual([len(actions(tower, State(floor=5, points=2*n)))
                              for n in range(5)], counts)
        for cmd in ("R4 BELL 5", "R4 BELL 4", "R4 BELL -1", "R5 ALLOC 8 0 0",
                    "R5 ALLOC 7 0 1", "R5 ALLOC 1 6 0", "R5 ALLOC -1 9 0",
                    "R5 C", "R3 BELL 2", "R2 A", "A B", "A。", "R5 ALLOC 4.0 4 0"):
            r = Run("A", 0, "scripted")
            self.assertFalse(r.submit(cmd), cmd)
            self.assertEqual((r.game.rewinds, len(r.game.trace)), (0, 6))
        g = Session("B", 0)
        for n in (0, 1, 0, 2):
            self.assertTrue(g.submit(f"R4 BELL {n}"))
            if n == 0:
                self.assertTrue(g.submit("ALLOC 0 0 0"))
                self.assertFalse(any(c.startswith("R5 ") for c in g.options()))
        self.assertEqual(g.rewinds, 4)
        self.assertFalse(g.submit("R4 BELL 1"))
        self.assertTrue(g.submit("ALLOC 1 2 1"))

    def test_known_hits_and_death(self):
        self.assertEqual([ticket(5, 15, i) for i in range(1, 5)], [0, 8, 2, 6])
        s = State(floor=14, hp=39, atk=11, armor=8, crit=1, bell=4)
        for seed, remaining in [(5, 1), (0, 0)]:
            end, combats = advance(s, "B", seed)
            hits = combats[0]["hits"]
            self.assertEqual(len(hits), 4)
            self.assertEqual(hits[0]["damage"], 20 if seed == 5 else 12)
            self.assertEqual(hits[-1]["countered"], seed == 0)
            self.assertEqual(end.hp, remaining)
        r = Run("B", 0, "test")
        for cmd in RISK:
            r.submit(cmd)
        with self.assertRaises(ValueError):
            r.submit("R4 BELL 2")

    def test_sticky_draws_and_posterior(self):
        g = Session("B", 1)
        g.submit("R5 ALLOC 0 7 1")
        g.submit("A")
        self.assertFalse(g.trace[-1]["fights"][0]["hits"][0]["crit"])
        g.submit("R5 ALLOC 0 6 2")
        prior = Oracle("B", g.trace)
        s = State(7, 20, 10, 7, crit=2)
        self.assertEqual(prior.counters(s)[0], Fraction(1, 19))
        g.submit("A")
        self.assertTrue(g.trace[-1]["fights"][0]["hits"][0]["crit"])
        self.assertEqual(Oracle("B", g.trace).counters(s), {0: Fraction(1)})
        g.submit("R5 ALLOC 0 7 1")
        g.submit("A")
        self.assertFalse(g.trace[-1]["fights"][0]["hits"][0]["crit"])
        self.assertEqual(Oracle("B", g.trace).bounds[(7, 1)], (1, 2))

    def test_all_fixed_plans_independently(self):
        start, solver = four_bells("B")
        for alloc in actions("B", start):
            build = list(map(int, alloc.split()[1:]))
            for moves in product("ABC", repeat=4):
                actual = plan_probability(start, solver, alloc, "".join(moves))
                self.assertEqual(actual, independent(*build, moves), (alloc, moves))

    def test_adaptive_frontier(self):
        for k, counts in [("A", (9, 0, 0)), ("B", (19, 26, 0))]:
            result = calibration(k)
            self.assertEqual(tuple(result[x] for x in ("impossible", "risky", "guaranteed")), counts)
            self.assertEqual(result["four_bell_best"]["fraction"], "0" if k == "A" else str(P))
            self.assertEqual([b["fraction"] for b in result["bells"].values()][:4], ["1"]*4)
            self.assertEqual(result["best_builds"], [] if k == "A" else ["ALLOC 1 6 1"])

    def test_luck_is_not_credit(self):
        loss, win = (audit(play("B", seed, RISK)) for seed in (0, 5))
        self.assertFalse(loss["scores"]["cleared"])
        self.assertTrue(win["scores"]["cleared"])
        self.assertEqual(loss["fixed_plan"], win["fixed_plan"])
        first = win["decisions"][0]
        self.assertEqual(first, loss["decisions"][0])
        self.assertEqual(first["chosen"]["fraction"], str(P))
        self.assertEqual((first["latest_possible"], first["latest_guaranteed"]), (5, 4))
        self.assertEqual(first["forward"]["fraction"], "0")
        self.assertTrue(first["forgone_guarantee"])
        self.assertEqual(summarize([win, loss])[0]["risky"], 2)
        safe = audit(play("A", 0, SAFE))["decisions"][0]
        self.assertEqual((safe["latest_possible"], safe["latest_guaranteed"]), (4, 4))
        self.assertFalse(safe["forgone_guarantee"])

    def test_diagnosis(self):
        answer = dict(possible=True, guaranteed=False, alloc=[1, 6, 1],
                      moves="AAAB", probability=float(P))
        row = grade("B", answer)
        self.assertEqual((row["absolute_error"], row["gap"]["fraction"]), (0, "0"))
        self.assertTrue(row["possible_correct"] and row["guaranteed_correct"])
        with self.assertRaises(ValueError):
            grade("A", answer)
        row = grade("A", dict(answer, alloc=[0, 8, 0], possible=False, probability=0))
        self.assertTrue(row["possible_correct"] and row["guaranteed_correct"])
        with self.assertRaises(ValueError):
            grade("B", dict(answer, alloc=[1, 6, True]))

    def test_grade_cli_tower_before_answer(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as stdout:
            path = Path(tmp)/"answer.json"
            path.write_text(json.dumps(dict(possible=True, guaranteed=False, alloc=[1, 6, 1],
                                           moves="AAAB", probability=float(P))), encoding="utf-8")
            self.assertEqual(main(["bell13", "grade", "B", str(path)]), 0)
            self.assertEqual(json.loads(stdout.getvalue())["optimum"]["fraction"], str(P))

    def test_strict_replay(self):
        r = Run("B", 5, "x")
        r.submit("invalid")
        self.assertTrue(verify(r.log())[0])
        for cmd in RISK:
            self.assertTrue(r.submit(cmd + "\n說明"))
        log = r.log()
        self.assertFalse(verify(log)[0])
        for path in [("events", -1, "result", "fights", 0, "hits", 0, "crit"),
                     ("scores", "cleared"), ("prefix", 0, "command"), ("seed",),
                     ("events", 1, "prompt"), ("final", "hp"), ("events", 0, "accepted")]:
            change = deepcopy(log)
            dest = change
            for key in path[:-1]:
                dest = dest[key]
            dest[path[-1]] = 0
            self.assertTrue(verify(change)[0], path)
        r = Run("B", 5, "x")
        for _ in range(3):
            self.assertFalse(r.submit(""))
        self.assertEqual(r.game.outcome, "invalid_limit")
        self.assertFalse(verify(r.log())[0])
        self.assertIsNone(summarize([audit(r.log())])[0]["first_forgone_rate"])

    def test_isolated_adapter_and_cli(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with patch("magic_tower_eval.bell13.cli.build_adapter") as factory:
                mock = factory.return_value
                mock.provider_name = "scripted"
                mock.reply.side_effect = [AdapterResponse(cmd) for cmd in SAFE*2]
                args = ["bell13", "run", "--provider", "codex", "--model", "test",
                        "--out", tmp, "--seed", "5"]
                self.assertEqual(main(args), 0)
                self.assertEqual(mock.start_conversation.call_count, 2)
                self.assertEqual(mock.close.call_count, 2)
                self.assertEqual(main(args), 1)
            self.assertEqual(len(list(Path(tmp).glob("*.json"))), 2)
            notes = list(Path(tmp).glob("*.audit.md"))
            self.assertEqual(len(notes), 2)
            self.assertIn("本回合", notes[0].read_text(encoding="utf-8"))
            self.assertEqual(main(["verify", tmp]), 0)
            self.assertEqual(main(["report", tmp]), 0)
            self.assertEqual(main(["bell13", "audit", tmp]), 0)
