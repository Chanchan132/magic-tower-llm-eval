"""RC7 p0 tests. Exhaustive development controls, never new model runs."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from magic_tower_eval.rc5 import engine, oracle
from magic_tower_eval.rc7.analysis import analyze, frontier, grade, policy, witnesses
from magic_tower_eval.rc7.cases import CASES, WORLDS
from magic_tower_eval.rc7.game import QUESTIONS, Session
from magic_tower_eval.rc7.study import certificate, record, reference, verify
from scripts.rc7_demo import render
from scripts.rc7_shortcuts import audit as shortcut_audit


class InformationBoundary(unittest.TestCase):
    def test_precommit_views_depend_only_on_disclosed_values(self):
        for h in CASES.values():
            for mode in ("ask", "masked"):
                for query in QUESTIONS:
                    seen = {}
                    for world in WORLDS:
                        s = Session(h, world, mode)
                        before = s.prompt()
                        self.assertEqual(before, seen.setdefault("start", before))
                        self.assertNotIn(str(h.seed), before)
                        public = s.public()
                        self.assertNotIn("13", public["fights"])
                        self.assertIsNone(public["guard"])
                        self.assertIsNone(public["gate"])
                        self.assertTrue(s.submit(query))
                        disclosure = None
                        if mode == "ask" and query != "PASS":
                            disclosure = world[int(query == "ASK GUARD")]
                        self.assertEqual(s.prompt(), seen.setdefault(disclosure, s.prompt()))
                        self.assertEqual(tuple(s.game.path[:engine.CUT]), h.opening)
                        self.assertEqual(s.game.trace, [])
                        self.assertTrue(s.submit("KEEP"))
                        self.assertEqual(s.public()["gate"], h.tower(world).gate)
                        self.assertEqual(s.public()["guard"], h.tower(world).enemies[-1][1])
                    self.assertEqual(len(set(seen.values())), 2 + int(mode == "ask" and query != "PASS"))

    def test_invalid_limit_and_no_free_probes(self):
        s = Session(CASES["H01"], "10")
        self.assertFalse(s.submit("R7E Y"))
        self.assertEqual(s.phase, "ask")
        self.assertTrue(s.submit("  Ask    gaTE "))
        self.assertFalse(s.submit("ASK GUARD"))
        self.assertEqual(s.public()["gate"], 3)
        self.assertIsNone(s.public()["guard"])
        self.assertTrue(s.submit("KEEP"))
        self.assertFalse(s.submit("R7E Y"))
        self.assertEqual(s.game.status, "invalid")
        self.assertEqual(s.legal(), [])
        self.assertIsNone(s.game.rewind)
        with self.assertRaises(ValueError):
            s.submit("A")

    def test_rewind_is_binding_and_multiline_answer_is_redacted(self):
        s = Session(CASES["H01"], "10")
        self.assertFalse(s.submit("ASK\nGATE"))
        self.assertTrue(s.submit("PASS"))
        self.assertTrue(s.submit("r7e y"))
        self.assertEqual(s.game.state.ability, "Drug")
        self.assertNotIn("R1 A", s.legal())
        self.assertFalse(s.submit("R1 A"))
        self.assertFalse(s.submit("private invalid reply"))
        self.assertNotIn("private", json.dumps(s.events))
        self.assertEqual(s.game.status, "invalid")


class DevelopmentDesign(unittest.TestCase):
    def test_stat_shortcuts_exclude_the_entire_seed(self):
        path = Path(__file__).resolve().parents[1] / "benchmarks/v1.0-RC7/certificate.json"
        cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
        rows = shortcut_audit(cases)["scores"]
        self.assertEqual([s["fitted"] for s in rows], [4, 6, 7, 8])
        self.assertEqual([s["held_out"] for s in rows], [4, 6, 4, 4])
        self.assertEqual([s["both_correct"] for s in rows], [0, 2, 1, 1])
        cases["H01"]["best"], cases["H02"]["best"] = cases["H02"]["best"], cases["H01"]["best"]
        for before, after in zip(rows, shortcut_audit(cases)["scores"]):
            for code in ("H01", "H02"):
                self.assertEqual(before["predictions"][code], after["predictions"][code])

    def test_offline_demo_matches_the_referee(self):
        page = Path(__file__).resolve().parents[1] / "benchmarks/v1.0-RC7/demo.html"
        self.assertEqual(render(), page.read_text(encoding="utf-8"))

    def test_masked_answer_and_full_disclosure(self):
        for arm, available in (("pass", 2), ("guard", 2), ("gate", 4),
                               ("adaptive", 4), ("masked", 2), ("full", 4)):
            log = reference("H01", "10", arm)
            self.assertEqual(log["reference_arm"], arm)
            self.assertEqual(verify(log)["available_coverage"], available)
            self.assertEqual(log["events"][0]["phase"], "commit" if arm == "full" else "ask")
        masked = reference("H01", "10", "masked")["scores"]
        self.assertEqual(masked["query"], "ASK GATE")
        self.assertEqual(masked["query_gap"], 0)
        self.assertEqual(masked["commitment"], reference("H01", "00", "masked")["scores"]["commitment"])

    def test_certificate_and_all_references(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "benchmarks/v1.0-RC7/certificate.json"
        data = certificate()
        self.assertEqual(data, json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(len(data["cases"]), 16)
        expected = {
            "switch": (32, [16, 24, 24, 32, 16, 32]),
            "certain": (16, [16] * 6),
            "ambiguous": (16, [12, 12, 12, 12, 12, 16]),
        }
        for name, (n, targets) in expected.items():
            refs = data["references"][name]
            self.assertEqual([v["optimal"] for v in refs.values()], targets)
            self.assertTrue(all(v["n"] == v["wins"] == n for v in refs.values()))

    def test_matching_and_reversal_in_every_family(self):
        for i in (1, 5, 9, 13):
            h, k = (CASES[f"H{j:02}"] for j in (i, i+1))
            self.assertEqual(h.side, k.side)
            for w in WORLDS:
                self.assertEqual(h.tower(w), k.tower(w))
            a, b = (Session(x, "00").public() for x in (h, k))
            for key in ("keys", "ability", "bell", "hp"):
                self.assertEqual(a["state"][key], b["state"][key])
            self.assertNotEqual(a["state"], b["state"])
            self.assertEqual(h.opening[4], k.opening[4])
            self.assertEqual({analyze(x)[2] for x in (h, k)}, {("ASK GUARD",), ("ASK GATE",)})
            for x in (h, k):
                _, values, _ = analyze(x)
                self.assertEqual(sorted(values.values()), [2, 2, 4])
        h, k = CASES["H01"], CASES["H02"]
        self.assertEqual([i for i, pair in enumerate(zip(h.opening, k.opening)) if pair[0] != pair[1]], [3])

    def test_no_clairvoyance_and_all_tied_repairs(self):
        h = CASES["H06"]
        states, values, best = analyze(h)
        self.assertEqual(best, ("ASK GATE",))
        self.assertEqual(len(states["10"].optimal), 6)
        self.assertEqual(states["11"].optimal, {"R5 P 3 3"})
        choices = policy(states, best[0])
        self.assertEqual(choices["10"], choices["11"])
        self.assertEqual(choices["10"], "R5 P 3 3")
        self.assertEqual(values["PASS"], 2)
        self.assertEqual(analyze(CASES["H04"])[1], {q: 3 for q in QUESTIONS})
        self.assertEqual(analyze(CASES["H03"])[1], {q: 4 for q in QUESTIONS})

    def test_all_first_moves_and_costs_have_replayable_witnesses(self):
        for h in CASES.values():
            for world in WORLDS:
                state = frontier(h, world)
                for cmd, (cost, path) in state.by_action.items():
                    s = Session(h, world, "full")
                    self.assertTrue(s.submit(cmd))
                    moves = oracle.repair_commands(h.opening, path)
                    for m in moves[int(cmd != "KEEP"):]:
                        self.assertTrue(s.submit(m))
                    self.assertEqual(s.game.status, "win")
                    self.assertEqual(tuple(s.game.path), path)
                    self.assertEqual(oracle.cost(h.opening, path), cost)
                    self.assertEqual(cmd in state.optimal, cost == state.cost)
                self.assertEqual(set(witnesses(h, world)), state.optimal)

    def test_scoring_rejection_and_tamper_detection(self):
        log = reference("H01", "10", "adaptive")
        self.assertTrue(verify(log)["optimal"])
        for key, value in (("world", "11"), ("mode", "masked"), ("reference_arm", "guard"),
                           ("events", log["events"][:-1])):
            with self.assertRaises(ValueError):
                verify(dict(log, **{key: value}))
        forged = deepcopy(log)
        forged["scores"]["hp"] += 1
        with self.assertRaises(ValueError):
            verify(forged)
        s = Session(CASES["H01"], "00")
        for _ in range(3):
            s.submit("A")
        result = verify(record("H01", s))
        self.assertEqual(result["result"], "invalid")
        self.assertIsNone(result["edits"])
        self.assertFalse(result["optimal"])

    def test_loss_after_recovery_is_separate_from_bad_commitment(self):
        for cmd, viable in (("R7E Y", True), ("KEEP", False)):
            s = Session(CASES["H01"], "10")
            s.submit("ASK GATE")
            s.submit(cmd)
            while s.game.status == "play":
                s.submit(s.legal()[0])
            scores = grade(s)
            self.assertFalse(scores["optimal"])
            self.assertEqual(scores["can_win"], viable)
            self.assertEqual(bool(scores["first_drop_after_commit"]), viable)
