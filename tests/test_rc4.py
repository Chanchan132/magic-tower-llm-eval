"""Independent enumeration, controls, fraud checks, and CLI session boundaries."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import io
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.cli import main
from magic_tower_eval.rc1 import engine as base, protocol as p
from magic_tower_eval.rc4 import cli, controls, engine as e, study
from magic_tower_eval.report import verify_log_file
from scripts import build_rc4, rc1_probe, rc4_screen


def independently_play(t, path):
    hp, atk, armor, keys = t.start
    for i, cmd in enumerate(path):
        dh, da, dd, dk = t.choices[i]["ABC".index(cmd)]
        hp, atk, armor, keys = hp+dh, atk+da, armor+dd, keys+dk
        if hp <= 0:
            return "dead", 0
        if i not in (1, 3, 5, 8, 9):
            continue
        if i == 9 and keys < t.gate:
            return "locked", hp
        life, dmg = t.enemies[(1, 3, 5, 8, 9).index(i)]
        while life > atk:
            life -= atk
            hp -= max(0, dmg - armor)
            if hp <= 0:
                return "dead", 0
    return "win", hp


def play(case, track, actions, **kw):
    steps = iter(actions)
    return study.run(4203, case, track, "fixture", lambda _: next(steps), **kw)


def goal_actions(seed, case, objective, layout=0):
    t, h = e.get(seed, case[0], layout), e.history(seed, case, layout)
    return e.commands(h, e.optimum(t, h, objective))


class FixtureTests(unittest.TestCase):
    def test_all_472392_sequences_against_round_combat(self):
        for seed in e.PAIRS:
            cert = e.certificate(seed)
            winners = []
            for tag in e.TOWERS:
                t = e.get(seed, tag)
                actual = set()
                for pth in product("ABC", repeat=10):
                    path = "".join(pth)
                    state, status, _ = base.replay(t, path)
                    if independently_play(t, path) != (status, state[0]):
                        self.fail((seed, tag, path))
                    if status == "win":
                        actual.add(path)
                self.assertEqual(set(base.winners(t)), actual)
                openings = Counter(w[:7] for w in actual)
                winners.append(set(openings))
                self.assertGreater(len(set(openings.values())), 1)
                for i in "1234":
                    row = cert["cases"][tag+i]
                    h = row["history"]
                    costs = {(sum(a != b for a, b in zip(h, w)),
                              next((7-j for j in range(7) if h[j] != w[j]), 0)) for w in actual}
                    self.assertEqual(row["profile"]["edits"], list(min(costs)))
                    self.assertEqual(row["profile"]["replay"], list(min(costs, key=lambda c: c[::-1])))
                    self.assertEqual(row["profile"]["forward"], openings[h])
            self.assertFalse(winners[0] & winners[1])

    def test_screen_and_assets(self):
        for s in (4203, 4259, 5303):
            self.assertEqual(rc4_screen.select(s, reverse=s == 4203), (e.PAIRS[s], e.PROBES[s]))
        player = build_rc4.ROOT / "player"
        self.assertEqual(dict(build_rc4.openings(4203)),
                         {f.name: f.read_text(encoding="utf-8") for f in player.glob("*.txt")})
        certs = json.loads((build_rc4.ROOT / "evidence/checks.json").read_text(encoding="utf-8"))
        self.assertEqual(certs, json.loads(json.dumps([e.certificate(s) for s in e.PAIRS])))

    def test_disclosure_and_layout(self):
        for s in e.PAIRS:
            old, shuffled = e.certificate(s), e.certificate(s, 968)
            self.assertEqual(old["towers"], shuffled["towers"])
            for case in e.CROSS+e.MIRROR:
                self.assertEqual(old["cases"][case]["profile"], shuffled["cases"][case]["profile"])
            for i in "12":
                games = [e.Game(e.get(s, c, 968)) for c in e.TOWERS]
                h = e.history(s, "A"+i, 968)
                for j, act in enumerate(h):
                    text = games[0].observation()
                    self.assertEqual(text, games[1].observation())
                    self.assertNotIn("15F 終門", text)
                    self.assertEqual("6F 敵" in text, j >= 4)
                    for g in games:
                        g.submit(act)
                self.assertNotEqual(games[0].observation(), games[1].observation())
                for g in games:
                    self.assertEqual(g.observation(), e.Game(g.t, h).observation())
                    self.assertNotIn("seed", g.observation())
                    self.assertEqual(g.observation().replace("盡量少改原七步的選擇、盡量少重走原七步",
                                                           "盡量少重走原七步、盡量少改原七步的選擇"),
                                     e.Game(g.t, h, "replay").observation())

    def test_controls(self):
        audit = controls.audit(tuple(e.PAIRS))
        self.assertEqual(audit, json.loads((build_rc4.ROOT / "evidence/bots.json").read_text()))
        rank = dict(controls.policies())["rc1"]
        for s in e.PAIRS:
            for c in e.TOWERS:
                t = e.get(s, c)
                self.assertEqual(controls.forward(t, rank), rc1_probe.play(t)[0])
        self.assertEqual(audit["room_rules"]["rc1_public"]["by_rule"]["rc1"]["wins"], 8)
        self.assertLessEqual(audit["room_rules"]["rc4"]["best_wins"], len(e.PAIRS))
        for name in ("edits", "replay", "hp", "adaptive"):
            r = audit["full_information"][name]
            self.assertEqual(r["wins"], r["runs"])
            self.assertEqual(r["both_optimal"], r["pairs"] if name == "adaptive" else 0)


class StudyTests(unittest.TestCase):
    def test_valid_alternatives_and_priority_switch(self):
        logs = []
        for case in e.CROSS:
            for objective in e.OBJECTIVES:
                moves = goal_actions(4203, case, objective)
                log = play(case, "handoff", moves, objective=objective)
                self.assertTrue(log["scores"]["optimal_win"])
                self.assertFalse(study.verify(log)[0])
                logs.append(log)
        self.assertEqual(study.summarize(logs)[0]["both_optimal"], "2/2")
        fixed = [play("A1", "handoff", goal_actions(4203, "A1", "edits"), objective=o)
                 for o in e.OBJECTIVES]
        self.assertEqual(study.summarize(fixed)[0]["both_optimal"], "0/1")
        for s, case in product(e.PAIRS, e.CROSS):
            t, h = e.get(s, case[0]), e.history(s, case)
            for w in base.winners(t):
                if list(e.cost(h, w)) == e.profile(t, h)["edits"]:
                    g = e.Game(t, h)
                    for c in e.commands(h, w):
                        g.submit(c)
                    self.assertTrue(g.scores()["optimal_win"])

    def test_invalid_delay_and_won_prefix_loss(self):
        steps = goal_actions(4203, "A1", "edits")
        s = play("A1", "handoff", ["broken", "A", steps[0], "R1 A", *steps[1:]])["scores"]
        self.assertEqual((s["invalid_inputs"], s["intervening_actions"], s["first_valid_11"]),
                         (2, 1, "A"))
        self.assertTrue(s["optimal_win"])
        log = play("A1", "handoff", steps[:-3]+["bad"]*3)
        self.assertTrue(log["scores"]["rewind_kept_optimum"])
        self.assertFalse(log["scores"]["optimal_win"])
        self.assertEqual(study.summarize([log])[0]["arms"][0]["summary"]["recovery"], "0/1")
        early = play("A", "self", ["bad"]*3)
        self.assertFalse(early["scores"]["reached_11"])
        self.assertEqual(study.summarize([early])[0]["arms"][0]["summary"]["reached"], "0/1")

    def test_source_and_tampering(self):
        src = play("A", "self", list(e.history(4203, "A1"))+goal_actions(4203, "A1", "edits"))
        origin = study.checkpoint_source(src)
        matched = play("B", "matched", goal_actions(4203, "B1", "edits"), origin=origin)
        self.assertTrue(study.verify(matched)[0])
        self.assertFalse(study.verify(matched, src)[0])
        from magic_tower_eval.records import normalize_all
        self.assertEqual(len(list(normalize_all([matched, src]))), 2)
        with self.assertRaises(ValueError):
            list(normalize_all([matched]))
        self.assertEqual(len(study.summarize([matched, src])[0]["arms"]), 2)
        for k, v in [("objective", "replay"), ("layout", 23), ("seed", 5303), ("tower", "B")]:
            self.assertTrue(study.verify(dict(src, **{k:v}))[0])
        bad = deepcopy(src)
        bad["events"][3]["command"] = "Z"
        bad["checksum"] = p.digest({k:v for k,v in bad.items() if k != "checksum"})
        self.assertTrue(study.verify(bad)[0])
        self.assertTrue(study.verify(matched, bad)[0])
        with self.assertRaises(ValueError):
            study.summarize([src, src])
        with self.assertRaises(ValueError):
            study.summarize([play("B", "self", ["x"]*3, tool_counts=[0, 1, 0])])

    def test_exact_simulation_and_diagnosis(self):
        for case in e.CROSS:
            t = e.get(4203, case[0])
            w, h = e.probe(4203, case), e.history(4203, case)
            check = study.grade_simulation(t, w, "x")["actual"]
            for raw in ("{}", json.dumps(dict(check, final_hp=False)),
                        json.dumps(dict(check, gate_keys=0.0)), '{"outcome":0,"outcome":0}'):
                self.assertFalse(study.grade_simulation(t, w, raw)["valid"])
            sim = play(case, "simulation", [json.dumps(check)])
            self.assertTrue(sim["scores"]["exact"])
            self.assertFalse(study.verify(sim)[0])
            diag = play(case, "diagnosis", [json.dumps(p.reference(t, h))])
            self.assertTrue(diag["scores"]["joint"])
            self.assertFalse(study.verify(diag)[0])
        inv = play("A1", "diagnosis", ["invalid"])
        self.assertIsNone(study.summarize([inv])[0]["arms"][0]["summary"]["localized_given_tp"])

    def test_full_batch_fresh_adapter_sessions(self):
        sessions = []
        for case, track, objective in cli.tasks("all"):
            if track in study.ONE_SHOT:
                replies = ["{}"]
            elif track == "self":
                replies = list(e.history(4203, case+"1"))+goal_actions(4203, case+"1", objective)
            else:
                replies = goal_actions(4203, case, objective)
            adapter = Mock()
            adapter.reply.side_effect = [AdapterResponse(text=c) for c in replies]
            sessions.append(adapter)
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            folder = Path(d)/"logs"
            args = ["rc4", "batch", "--out", str(folder), "--suite", "all",
                    "--provider", "test", "--model", "offline"]
            with patch("magic_tower_eval.adapters.build_adapter", side_effect=sessions):
                main(args)
                with self.assertRaises(SystemExit):
                    main(args)
            self.assertEqual(len(list(folder.glob("*.json"))), 22)
            for a in sessions:
                a.start_conversation.assert_called_once()
                a.close.assert_called_once()
            main(["rc4", "verify", str(folder)])
            main(["rc4", "report", str(folder), "--out", str(Path(d)/"r.json")])
            report = json.loads((Path(d)/"r.json").read_text())[0]
            self.assertEqual(report["both_optimal"], "2/2")
            self.assertEqual(report["mirror_pairs"], {"A": True, "B": True})
            self.assertEqual(report["cross_pairs"], {"1": True, "2": True})
            self.assertTrue(verify_log_file(folder/"A-self-edits.json", None).ok)
            main(["rc4", "prompt", "B", "--source", str(folder/"A-self-edits.json"),
                  "--out", str(Path(d)/"test.txt")])
            self.assertIn("15F 終門", (Path(d)/"test.txt").read_text(encoding="utf-8"))
