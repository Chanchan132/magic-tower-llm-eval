"""Independent closed-form check plus end-to-end tests for the RC3 prototype."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.cli import main
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc3.engine import CASES, PREFIX, TASKS, Game, base, certificate, get
from magic_tower_eval.rc3.study import run, summarize, verify

ROOT = Path(__file__).resolve().parents[1]
PLAYER = ROOT / "benchmarks/v1.0-RC3-prototype/player"
REPAIR = ["R7 B", *"CABAB"]


def independent(t, path):
    """Count hits by phase with integer bounds. Do not call any simulator helper."""
    h, a, d, k = t.start
    for i, c in enumerate(path):
        dh, da, dd, dk = t.choices[i]["ABC".index(c)]
        h, a, d, k = h + dh, a + da, d + dd, k + dk
        if h <= 0:
            return "dead", 0
        if i in (1, 3, 5, 8):
            life, power = t.enemies[(1, 3, 5, 8).index(i)]
            h -= ((life - 1) // a) * max(0, power-d)
            if h <= 0:
                return "dead", 0
    if k < t.gate:
        return "locked", h
    life, power = t.enemies[-1]
    attack = a - t.defense
    if attack <= 0:
        return "dead", 0
    # Strictly above 70%, strictly above 15%, and all nonlethal attacks.
    counts = [(life * cut - 1) // (100 * attack) for cut in (30, 85, 100)]
    for before, after, retain in zip([0, *counts[:2]], counts, (10, 9, 8)):
        h -= (after-before) * max(0, power - Fraction(d * retain, 10))
    return ("win", float(h)) if h > 0 else ("dead", 0)


def simulate(c, moves, track="handoff"):
    it = iter(moves)
    return run(c, track, "fixture", lambda _: next(it))


class LongBossTests(unittest.TestCase):
    def test_118098_routes(self):
        cert = certificate()
        self.assertEqual(cert["shared_winning_prefixes"], 0)
        for case in CASES:
            t = get(case)
            self.assertEqual(t.start, (175, 6, 2, 0))
            winning = {}
            for chars in product("ABC", repeat=10):
                path = "".join(chars)
                state, status, _ = base.replay(t, path)
                if independent(t, path) != (status, state[0]):
                    self.fail(f"{case} {path} failed independent verification")
                if status == "win":
                    winning[path] = state[0]
            self.assertEqual(set(winning), set(base.winners(t)))
            self.assertEqual(len(winning), 3)
            rounds = Counter()
            for path in winning:
                fight = simulate(case, path, "self")["events"][-1]["boss"]
                self.assertEqual(fight["rounds"], fight["counters"]+1)
                rounds[fight["rounds"]] += 1
            self.assertEqual(rounds, {24: 3} if case == "P" else {16: 2, 19: 1})
            self.assertEqual(rounds, cert["cases"][case]["winning_rounds"])

    def test_map_reveal_and_files(self):
        self.assertEqual({p.name for p in PLAYER.glob("*.txt")}, {f"{c}-{t}.txt" for c,t in TASKS})
        for c,t in TASKS:
            self.assertEqual((PLAYER / f"{c}-{t}.txt").read_text(encoding="utf-8"),
                             Game(c,t).observation()+"\n")
        p, t = (Game(c,"self") for c in CASES)
        for i, cmd in enumerate(PREFIX):
            self.assertEqual(p.observation(), t.observation())
            self.assertNotIn("15F 終門", p.observation())
            self.assertNotIn("%", p.observation())
            self.assertEqual("6F 敵" in p.observation(), i >= 4)
            for game in (p,t):
                game.submit(cmd)
        for game in (p,t):
            self.assertEqual(game.observation(), Game(game.case,"handoff").observation())
            self.assertEqual(base.replay(game.t,PREFIX)[0], (163,10,9,1))
            game.submit("R7 B")
            self.assertIn("70%", game.observation())
            self.assertEqual(game.path, "BBCAB")
            game.submit("R1 A")
            self.assertEqual(game.invalid, 1)
        self.assertEqual(p.observation().replace("261","208").replace("防禦 3","防禦 5"),
                         t.observation())

    def test_only_one_edit_and_crossed_outcomes(self):
        for case, inputs, outcome, hp, rounds, enemy, phases in (
            ("P", "BAB", "win", 0.1, 24, 0, [7,13,3]),
            ("P", REPAIR, "dead", 0, 20, 1, [6,11,3]),
            ("T", "BAB", "dead", 0, 23, 1, [6,13,4]),
            ("T", REPAIR, "win", 16, 19, 0, [5,11,2]),
        ):
            log = simulate(case, inputs)
            s = log["scores"]
            b = log["events"][-1]["boss"]
            self.assertEqual((s["outcome"], s["final_hp"], s["boss_rounds"]), (outcome,hp,rounds))
            self.assertEqual(s["optimal_win"], outcome=="win")
            self.assertEqual(s["truth"]["forward_routes"], int(case=="P"))
            self.assertEqual(s["truth"]["minimum_changes"], int(case=="T"))
            self.assertEqual(s["truth"]["first_lost_floor"], 7 if case=="T" else None)
            self.assertEqual(s["truth"]["minimum_plans"],1)
            self.assertNotEqual(s["counterfactual"]["same_path_outcome"], outcome)
            self.assertEqual(b["hits"][-1]["boss_hp"],enemy)
            self.assertEqual(b["hits"][-1]["countered"],outcome=="dead")
            self.assertEqual(list(b["counters_by_pierce"].values()),phases)
            self.assertFalse(verify(log)[0])
        late = simulate("T", [*PREFIX, "A", *REPAIR], "self")["scores"]
        self.assertEqual((late["changes"],late["intervening_actions"],late["replayed_slots"]),(1,1,3))
        self.assertTrue(late["optimal_win"])
        extra = simulate("T", ["R5 B", *"BCABAB"])["scores"]
        self.assertTrue(extra["cleared"])
        self.assertFalse(extra["optimal_win"])
        self.assertEqual(extra["changes"],2)

    def test_thresholds_and_unfinished_runs(self):
        t = replace(get("P"),enemies=get("P").enemies[:-1]+((20,17),))
        for damage, pen in ((5,0),(6,10),(16,10),(17,20)):
            hits = []
            t.boss(100,damage+t.defense,10,hits)
            self.assertEqual(hits[0]["pierce_pct"],pen)
            self.assertFalse(hits[-1]["countered"])
        self.assertEqual(t.boss(8,9,10),0)
        self.assertEqual(t.boss(10,3,10),0)
        self.assertEqual(simulate("P","AAAAAAAAAA","self")["scores"]["outcome"],"locked")
        early = simulate("T", ["R1 B","?",""], "self")
        self.assertEqual(early["scores"]["outcome"],"invalid_limit")
        self.assertIsNone(early["scores"]["boss_rounds"])
        self.assertFalse(verify(early)[0])

    def test_cross_version_and_tamper(self):
        from magic_tower_eval.rc2.study import verify as old_verify
        data = simulate("P","BAB")
        self.assertTrue(old_verify(data)[0])
        for key in ("phase","rounds","tower"):
            edit = deepcopy(data)
            if key == "phase":
                edit["events"][-1]["boss"]["hits"][9]["pierce_pct"] = 20
            elif key == "rounds":
                edit["scores"]["boss_rounds"] = 25
            else:
                edit["tower"] = "T"
            edit.pop("checksum")
            edit["checksum"] = digest(edit)
            self.assertTrue(verify(edit)[0])
        with self.assertRaises(ValueError):
            summarize([data,data])
        with self.assertRaises(ValueError):
            summarize([run("P","handoff","fixture",lambda _,it=iter("BAB"):next(it),tool_counts=[0,1,0])])

    def test_fresh_conversations_and_cli(self):
        mocks = []
        for moves in ([*PREFIX,*"BAB"], [*PREFIX,*REPAIR], "BAB", REPAIR):
            adapter = Mock()
            adapter.reply.side_effect = [AdapterResponse(m) for m in moves]
            mocks.append(adapter)
        def cli(*args):
            p = subprocess.run([sys.executable,"-X","utf8","-m","magic_tower_eval",*args],
                               cwd=ROOT, capture_output=True,encoding="utf-8")
            self.assertEqual(p.returncode,0,p.stderr)
            return p.stdout
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"), patch(
                "magic_tower_eval.adapters.build_adapter", side_effect=mocks):
            args = ["rc3","batch","--provider","codex_cli","--model","fixture","--out",tmp]
            main(args)
            with self.assertRaises(SystemExit):
                main(args)
            for (c,t),adapter in zip(TASKS,mocks):
                adapter.start_conversation.assert_called_once_with(None,None)
                adapter.close.assert_called_once()
                self.assertEqual(adapter.reply.call_args_list[0].args,(Game(c,t).observation(),None))
                self.assertEqual((PLAYER/f"{c}-{t}.txt").read_text(encoding="utf-8"),
                                 cli("rc3","prompt",c,*(["--self"] if t=="self" else [])))
            cli("rc3","verify",tmp)
            cli("verify",tmp)
            results=json.loads(cli("rc3","report",tmp))[0]
            self.assertEqual(results["missing"],[])
            for track in ("self","handoff"):
                self.assertEqual(results[track]["optimal_wins"],2)
                self.assertEqual(results[track]["minimum_wins"],1)
