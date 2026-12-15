"""Rage Tower: public observations, exact combat, policy and log contracts."""
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from functools import cache
import json
from pathlib import Path
import unittest

from magic_tower_eval.bell13 import engine as v13
from magic_tower_eval.rage14.bots import BOTS, ROUTES, Bot
from magic_tower_eval.rage14.combat import Boss, chance, counter, damage_law, fight, phase
from magic_tower_eval.rage14.engine import CASES, Run, Session, prompt, table, verify
from magic_tower_eval.rage14.oracle import Oracle, SCOUT, fixed, plans, probe_policy
from magic_tower_eval.rage14.study import fourth_hit, trial

DATA = Path(__file__).resolve().parents[1] / "benchmarks" / "v0.14-rage"


def independent(s, boss):
    """Alternative recursion stops on lethal counter; uses no production fight math."""
    @cache
    def win(h, enemy):
        if h <= 0:
            return F(0)
        p = F(0)
        for n, amount in ((20-s.crit, s.atk), (s.crit, int(F(17, 10)*s.atk))):
            if n == 0:
                continue
            left = enemy - amount
            if left <= 0:
                p += F(n, 20)
                continue
            dmg = F(max(0, boss.power-s.armor))
            if F(left, boss.hp) <= F(3, 20):
                dmg *= F(13, 10)
            q = F(3, 100) if F(left, boss.hp) < F(1, 2) else F(0)
            p += F(n, 20)*((1-q)*win(h-int(dmg), left) + q*win(h-int(dmg*F(3, 2)), left))
        return p
    return win(s.hp, boss.hp)


class RageTests(unittest.TestCase):
    def test_no_previews_and_memory(self):
        games = [Session(c, 123456789) for c in CASES]
        legacy = v13.Session("B", 123456789, handoff=False)
        for cmd in SCOUT:
            texts = {prompt(g) for g in games}
            self.assertEqual(len(texts), 1)
            text = texts.pop()
            for forbidden in ("123456789", "中段關衛" if legacy.revealed == 5 else "守燭侍",
                              "聽鐘王", "狂暴", "敲 4 下   HP", "ALLOC 6 2 0"):
                if forbidden != "ALLOC 6 2 0" or legacy.revealed == 5:
                    self.assertNotIn(forbidden, text)
            self.assertTrue(legacy.submit(cmd))
            for g in games:
                self.assertTrue(g.submit(cmd))
                self.assertEqual(g.trace, legacy.trace)
        self.assertEqual([r["revealed"] for r in legacy.trace], [5, 5, 5, 10, 10, 15])
        self.assertEqual(len({prompt(g) for g in games}), 4)
        for g in games:
            self.assertIn("狂暴", prompt(g))
            self.assertTrue(g.submit("R4 BELL 1"))
            self.assertEqual((g.state.floor, g.revealed, g.rewinds), (5, 15, 1))
            self.assertIn("聽鐘王", prompt(g))
            self.assertFalse(g.submit("ALLOC 1 1 1"))
            self.assertTrue(g.submit("ALLOC 0 1 1"))

    def test_allocation_and_rewind_limit(self):
        g = Session("K", 0)
        for cmd in SCOUT[:3]:
            self.assertTrue(g.submit(cmd))
        self.assertEqual(len(v13.actions("B", g.state)), 45)
        self.assertFalse(g.submit("ALLOC 7 0 0"))
        for cmd in ("ALLOC 0 0 8", "R5 ALLOC 1 0 7") + ("R5 ALLOC 0 0 8", "R5 ALLOC 1 0 7"):
            self.assertTrue(g.submit(cmd))
        self.assertTrue(g.submit("R5 ALLOC 0 0 8"))
        self.assertFalse(g.submit("R5 ALLOC 1 0 7"))
        self.assertEqual(g.rewinds, 4)

    def test_thresholds_rounding_and_kill(self):
        b = Boss(100, 11)
        self.assertEqual([phase(b, n) for n in (50, 49, 16, 15, 0)],
                         [(False, False), (False, True), (False, True), (True, True), (False, False)])
        self.assertEqual(counter(9, True, True), 17)
        self.assertEqual(counter(0, True, True), 0)
        s = v13.State(floor=15, atk=100, hp=1)
        after, combat = fight(s, b, 3)
        self.assertEqual((after.floor, after.hp), (16, 1))
        self.assertFalse(combat["hits"][0]["countered"])

    def test_independent_recursion(self):
        for c in CASES:
            for n, b in enumerate(table(c)):
                for k in (0, 1, 4, 8):
                    s = v13.State(floor=15, atk=10+n, crit=k, armor=n+4, hp=32)
                    self.assertEqual(chance(s, b), independent(s, b))
                    law = damage_law(b, b.power-s.armor, s.atk, k)
                    self.assertEqual(sum(x[1] for x in law), 1)

    def test_controlled_hit_matches_natural_runs(self):
        for c, normal in (("S", False), ("W", True)):
            probe = fourth_hit(c)
            self.assertEqual(probe["normal"]["won"], normal)
            self.assertEqual(probe["critical"]["won"], not normal)
            self.assertEqual(probe["normal"]["hits"][:3], probe["critical"]["hits"][:3])
            for seed, intervention in ((0, "normal"), (43, "critical")):
                g, _ = trial(c, seed, "timing")
                self.assertEqual(g.trace[-1]["fights"][-1]["hits"], probe[intervention]["hits"])
                with self.assertRaises(ValueError):
                    g.submit("R1 A")
            no_rage = tuple(replace(b, rage=False, crit=False) for b in table(c))
            self.assertEqual(fixed(no_rage, ROUTES["timing"]), 1)

    def test_original_96_101_example_is_also_valid(self):
        # Separate unit fixture, not a state injected into the tower.
        s = v13.State(floor=15, hp=53, atk=17, armor=0, crit=0)
        for hp, flag in ((96, True), (101, False)):
            b = Boss(hp, 10, crit=False)
            for forced in (True, False):
                after, _ = fight(s, b, 0, force=(5, forced))
                self.assertEqual(after.floor == 16, flag == forced)

    def test_bell_bounds_and_replanning(self):
        for c, target in (("K", F(1)), ("M", F(177, 500))):
            b = table(c)
            best = plans(b)
            self.assertEqual(best["count"], 95*81)
            self.assertEqual(best["best"][0], target)
            self.assertEqual(Oracle(b).value(v13.State()), target)
            self.assertEqual(Oracle(b, allow_crit=False).value(v13.State()), int(c == "K"))
            self.assertEqual(trial(c, 0, "adapt")[0].rewinds, int(c == "M"))

    def test_probe_exact_mixture_and_counterexamples(self):
        p, branches = probe_policy(table("M"))
        self.assertEqual(branches[31], (F(39, 400), F(95, 100)*F(97, 100), F(177, 500)))
        self.assertEqual(branches[25], (F(361, 400), 0, F(177, 500)))
        self.assertEqual(p, F(65493, 160000))
        for seed, win in ((348, False), (12, True)):
            self.assertEqual(trial("M", seed, "probe")[0].outcome == "win", win)
            self.assertEqual(trial("M", seed, "adapt")[0].outcome == "win", not win)
        self.assertEqual(trial("M", 1, "probe")[0].rewinds, 2)

    def test_policy_blindness_and_legality(self):
        for name in BOTS:
            runs = [trial(case, 12, name)[0] for case in CASES]
            for g in runs:
                self.assertEqual(g.trace[:6], runs[0].trace[:6])
                self.assertIn(g.outcome, {"win", "loss"})
                self.assertLessEqual(g.rewinds, 4)
        with self.assertRaises(ValueError):
            Bot("adapt").act(v13.State(floor=11), None)

    def test_log_verification(self):
        r = Run("W", 0, "test")
        self.assertTrue(verify(r.log())[0])
        for a in ROUTES["timing"]:
            r.submit(a)
        data = r.log()
        self.assertFalse(verify(data)[0])
        for key in ("boss_crit", "rage", "eligible"):
            copy = deepcopy(data)
            h = copy["events"][-1]["result"]["fights"][-1]["hits"][3]
            h[key] = not h[key]
            self.assertTrue(verify(copy)[0])
        for path in (DATA / "replays").glob("*.json"):
            self.assertFalse(verify(json.loads(path.read_text(encoding="utf-8")))[0], path)

    def test_archived_rates(self):
        results = json.loads((DATA / "bots.json").read_text(encoding="utf-8"))
        self.assertEqual(len(results["rows"]), len(CASES) * len(BOTS))
        for row in results["rows"]:
            b = table(row["case"])
            p = probe_policy(b)[0] if row["bot"] == "probe" else fixed(b, tuple(row["routes"][0]["actions"]))
            self.assertEqual(str(p), row["exact"]["fraction"])
