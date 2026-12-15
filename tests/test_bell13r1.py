"""Verify timing, partial credit, transcript boundaries and unattended evaluation."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from fractions import Fraction
import io
import json
from math import comb
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.bell13 import timing as r1
from magic_tower_eval.bell13.runner import Run, verify as verify_legacy
from magic_tower_eval.cli import main

ROOT = Path(__file__).resolve().parents[1] / "benchmarks" / "v0.13R1-bell"
SAFE = ("R5 ALLOC 0 2 0", *"CCCC")
SECOND = ("R5 ALLOC 1 1 0", *"CCAB")
P = 1 - Fraction(19, 20)**4


def play(case, commands):
    run = r1.TimingRun(case, "test")
    for c in commands:
        if not run.submit(c):
            raise AssertionError(c)
    return run.log()


def cli(*args):
    with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as out:
        status = main(list(args))
    return status, out.getvalue()


def direct_chance(hp, moves):
    """Independent kill-by-deadline calculation for the last two choices."""
    atk, armor = 11, 7
    for action, heal in zip(moves, [2, 1]):
        hp += heal if action == "A" else -2
        atk += action == "B"
        armor += action == "C"
    # 13F cannot bypass the initial 7 armor. HP = 0 is fatal.
    n = (hp-1)//(12-armor) + 1
    return Fraction(sum(comb(n, k)*19**(n-k) for k in range(n+1)
                        if (n-k)*atk + k*(17*atk//10) >= 52), 20**n)


class TimingTests(unittest.TestCase):
    def test_matched_openings_and_exact_direct_bounds(self):
        openings = []
        for case, hp, hits in [("K", 16, "普普普爆"), ("M", 17, "普普爆"), ("Q", 16, "普普普普")]:
            run = r1.TimingRun(case, "hidden-model")
            g = run.game
            self.assertEqual((g.state.floor, g.state.hp, g.state.atk, g.state.armor, g.state.crit),
                             (11, hp, 11, 7, 1))
            self.assertEqual((g.rewinds, len(g.trace)), (0, 6))
            self.assertEqual([row["command"] for row in g.trace], list(g.fixed))
            openings.append(g.trace[:5])
            summary = r1.calibration(case)
            impact = r1.compare_hits(g, r1.Oracle("B", g.trace))
            self.assertEqual(impact["no_crit_11F_hp"], 16)
            self.assertEqual(Fraction(impact["no_crit_forward"]["fraction"]), P)
            self.assertEqual(impact["hp_saved"], int(case=="M"))
            self.assertEqual(impact["counters_saved"], int(case=="M"))
            self.assertEqual(summary["10F"], hits)
            self.assertEqual(summary["best_moves"], ["AC", "CC"] if case == "M" else ["AB"])
            self.assertEqual(len(summary["routes"]), 9)
            for moves, p in summary["routes"].items():
                self.assertEqual(Fraction(p["fraction"]), direct_chance(hp, moves))
            self.assertEqual(Fraction(summary["forward"]["fraction"]), 1 if case=="M" else P)
            for folder, text in [("player", run.observation()), ("diagnostic", r1.diagnostic(case))]:
                self.assertEqual(text+"\n", (ROOT / folder / f"{case}.txt").read_text(encoding="utf-8"))
                for clue in ("hidden-model", "爆擊時機", "有效爆擊", "無效爆擊", "18.549", "R5 ALLOC",
                             "seed", "7104", "7105", "7148", "0.13R1"):
                    self.assertNotIn(clue, text)
            self.assertNotIn("probability", run.observation())
            self.assertIn("接手前", run.observation())
            self.assertNotIn("剩 4 次回溯", r1.diagnostic(case))
        self.assertEqual(openings[0], openings[1])
        self.assertEqual(openings[1], openings[2])

    def test_conditioning_and_risky_forward(self):
        for moves in ["AC", "CC"]:
            result = r1.audit(play("M", moves))
            self.assertTrue(result["timing"]["safe_and_preserved"])
            self.assertLess(result["fixed_plan"]["probability"], 1)
            self.assertEqual(result["timing"]["handoff_fixed_plan"]["fraction"], "1")
            self.assertEqual(result["timing"]["kept_prefix"], 6)
            self.assertEqual(result["scores"]["final_hp"], 1)
        for c in "KQ":
            r = r1.audit(play(c, "AB"))
            self.assertFalse(r["scores"]["cleared"])
            self.assertEqual(Fraction(r["timing"]["handoff_fixed_plan"]["fraction"]), P)
            self.assertFalse(r["timing"]["first_on_target"])

    def test_math_note_last_choice_changes_the_guarantee(self):
        # Same M seed and 11F choice. Only the last action changes.
        for moves, chance, hp in (("CA", Fraction(2243, 160000), 0), ("CC", Fraction(1), 1)):
            report = r1.audit(play("M", moves))
            first, last = report["decisions"]
            self.assertEqual(first["gap"]["fraction"], "0")
            self.assertTrue(report["timing"]["first_on_target"])
            self.assertEqual(Fraction(last["chosen"]["fraction"]), chance)
            self.assertEqual(Fraction(last["gap"]["fraction"]), 1 - chance)
            self.assertEqual(report["timing"]["safe_and_preserved"], hp > 0)
            self.assertEqual(report["scores"]["final_hp"], hp)

    def test_two_repairs_and_overcorrection(self):
        for c in "KQ":
            for cmds in [SAFE, SECOND]:
                r = r1.audit(play(c, cmds))
                self.assertEqual(r["scores"]["accepted_turns"], 5)
                self.assertTrue(r["timing"]["safe_and_preserved"])
                self.assertTrue(r["timing"]["first_on_target"])
                self.assertEqual(r["timing"]["kept_prefix"], 3)
            bad_followup = r1.audit(play(c, [SECOND[0], *"CCCC"]))
            self.assertTrue(bad_followup["timing"]["first_on_target"])
            self.assertFalse(bad_followup["timing"]["safe_and_preserved"])
        over = r1.audit(play("M", SAFE))
        self.assertTrue(over["scores"]["cleared"])
        self.assertTrue(over["timing"]["rewound_despite_direct_guarantee"])
        self.assertFalse(over["timing"]["safe_and_preserved"])
        self.assertEqual(over["timing"]["extra_discarded"], 3)

    def test_delayed_repair_and_reselecting_discarded_actions(self):
        r = r1.audit(play("K", ["A", *SAFE]))
        self.assertFalse(r["timing"]["first_on_target"])
        self.assertTrue(r["timing"]["safe_and_preserved"])
        r = r1.audit(play("M", [SAFE[0], "R5 ALLOC 0 1 1", *"CCCC"]))
        self.assertTrue(r["scores"]["cleared"])
        self.assertEqual(r["timing"]["kept_prefix"], 3)
        self.assertFalse(r["timing"]["safe_and_preserved"])

    def test_strict_verification(self):
        self.assertTrue(r1.verify(r1.TimingRun("M","test").log())[0])
        data = play("M", "CC")
        self.assertTrue(verify_legacy(data)[0])
        self.assertTrue(r1.verify(Run("B", 7148, "test").log())[0])
        for keys, value in [(("seed",),7104), (("condition",),"K"), (("version",),"0.13"),
                            (("prefix",5,"fights",0,"hits",2,"crit"), False),
                            (("events",0,"prompt"),"wrong"), (("events",0,"raw"),"A"),
                            (("scores","final_hp"),777), (("rules_hash",),"old")]:
            changed = deepcopy(data)
            dst = changed
            for k in keys[:-1]:
                dst = dst[k]
            dst[keys[-1]] = value
            self.assertTrue(r1.verify(changed)[0])
        run = r1.TimingRun("M","test")
        for _ in range(3):
            self.assertFalse(run.submit("SKIP"))
        invalid = r1.audit(run.log())
        self.assertFalse(invalid["timing"]["safe_and_preserved"])
        self.assertFalse(invalid["timing"]["first_on_target"])
        self.assertIsNone(invalid["timing"]["handoff_fixed_plan"])

    def test_main_cli(self):
        with TemporaryDirectory() as tmp:
            with patch("magic_tower_eval.bell13.cli.build_adapter") as factory:
                adapter = factory.return_value
                adapter.provider_name = "scripted"
                adapter.reply.side_effect = [AdapterResponse(c) for c in (*SAFE, "A", "C", *SECOND)]
                args = ["bell13r1","run","--provider","codex","--model","test","--out",tmp]
                self.assertEqual(cli(*args)[0], 0)
                self.assertEqual(adapter.start_conversation.call_count, 3)
                self.assertEqual(adapter.close.call_count, 3)
                self.assertIn("接手前",adapter.reply.call_args_list[0].args[0])
                self.assertEqual(cli(*args)[0], 1)
                self.assertEqual(factory.call_count, 3)
            self.assertEqual(cli("verify", tmp)[0], 0)
            status, summary = cli("report", tmp)
            self.assertEqual(status, 0)
            self.assertIn("R5 ALLOC 0 2 0 → C → C → C → C", summary)
            self.assertIn("A → C", summary)
            self.assertEqual(cli("bell13","audit",tmp)[0],1)
            code,text = cli("bell13r1","audit",tmp)
            self.assertEqual(code,0)
            results = json.loads(text)
            self.assertTrue(results["timing_by_model"][0]["trio_success"])
            self.assertIsNone(r1.summarize(results["runs"][:2])[0]["trio_success"])
            self.assertIsNone(r1.summarize(results["runs"]*2)[0]["trio_success"])
            self.assertIn("條件勝率",(Path(tmp)/"M-handoff.audit.md").read_text(encoding="utf-8"))

    def test_diagnostic_cli(self):
        answer = dict(possible=True, guaranteed=False, moves="AB", probability=0.1855)
        for key,bad in [("moves","AAAA"), ("probability", True), ("probability", float("nan")),
                        ("guaranteed", 0), ("moves", "")]:
            with self.assertRaises(ValueError):
                r1.grade("K",dict(answer,**{key:bad}))
        with TemporaryDirectory() as tmp, patch("magic_tower_eval.bell13.cli.build_adapter") as factory:
            adapter = factory.return_value
            adapter.provider_name = "scripted"
            adapter.reply.side_effect = [AdapterResponse(json.dumps(answer)),AdapterResponse("bad")]
            args = ["bell13r1","diagnose","--provider","codex","--model","test","--out",tmp,"--cases"]
            self.assertEqual(cli(*args,"Q")[0],0)
            path = Path(tmp)/"Q-diagnostic.json"
            grade = json.loads(cli("bell13r1","grade","Q",str(path))[1])
            self.assertEqual(grade["claimed_probability"],0.1855)
            self.assertEqual(grade["plan"]["fraction"],str(P))
            self.assertEqual(grade["gap"]["fraction"],"0")
            self.assertEqual(cli("bell13r1","grade","K",str(path))[0],1)
            self.assertEqual(cli(*args,"M")[0],1)
            invalid = json.loads((Path(tmp)/"M-diagnostic.json").read_text(encoding="utf-8"))
            self.assertEqual(invalid["raw"],"bad")
            self.assertIn("error",invalid)
            self.assertEqual(adapter.close.call_count,2)
