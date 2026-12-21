import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.rc1.cli import controls
from magic_tower_eval.rc1.engine import (CUT, FLOORS, PUBLIC, best_route,
                                        certificate, get, quartet, truth, winners)
from magic_tower_eval.rc1.protocol import Game, digest, grade, reference
from magic_tower_eval.rc1.study import context, run, summarize, verify
from scripts.build_rc1 import outputs


def independently_wins(t, path):
    hp, atk, armor, keys = t.start
    battles = iter(t.enemies)
    decisions = iter(path)
    for floor in range(1, 16):
        if floor in (3, 6, 9, 13, 15):
            if floor == 15 and keys < t.gate:
                return False
            enemy, hit = next(battles)
            while enemy > 0:
                enemy -= atk
                if enemy > 0:
                    hp -= max(hit-armor, 0)
                    if hp <= 0:
                        return False
        else:
            a, b, c, d = t.choices[FLOORS.index(floor)]["ABC".index(next(decisions))]
            hp, atk, armor, keys = hp+a, atk+b, armor+c, keys+d
            if hp <= 0:
                return False
    return True


class FaultlineTests(unittest.TestCase):
    def test_exact_oracle_against_turn_by_turn_combat(self):
        for seed in PUBLIC:
            old, towers = quartet(seed)
            for t in towers:
                paths = ["".join(p) for p in itertools.product("ABC", repeat=10)
                         if independently_wins(t, p)]
                self.assertEqual(tuple(paths), winners(t))
                q = truth(t, old)
                lost = next((f for i, f in enumerate(FLOORS[:CUT], 1)
                             if not any(p.startswith(old[:i]) for p in paths)), None)
                self.assertEqual(q.first_lost_floor, lost)
                distance = min(sum(x != y for x, y in zip(old, p)) for p in paths)
                self.assertEqual(q.minimum_changes, distance)
                self.assertTrue(grade(t, old, json.dumps(reference(t, old)))["joint"])

    def test_matched_fog_and_roles(self):
        for seed in (*PUBLIC, 117, 212):
            old, towers = quartet(seed)
            levels = certificate(seed)["cases"].values()
            self.assertEqual(sorted(e["minimum_changes"] for e in levels), [0, 1, 1, 2])
            games = [Game(t) for t in towers]
            for i, c in enumerate(old):
                texts = {g.observation() for g in games}
                self.assertEqual(len(texts), 1)
                text = texts.pop()
                self.assertNotIn("15F 終門", text)
                self.assertEqual("6F 敵" in text, i >= 4)
                for g in games:
                    g.submit(c)
            self.assertEqual(len({g.observation() for g in games}), 4)
            for g in games:
                self.assertEqual(g.observation(), Game(g.t, old).observation())
        for bad in (True, -1, 2**63):
            with self.assertRaises(ValueError):
                quartet(bad)

    def test_earliest_loss_and_smallest_repair_diverge(self):
        t, old = get(7103, "J"), quartet(7103)[0]
        q = truth(t, old)
        self.assertEqual((q.first_lost_floor, q.latest_minimum_floor, q.minimum_changes), (5, 2, 1))
        self.assertFalse(reference(t, old)["local_fix"])
        for policy, cost, rewind in (("nearest", 2, 5), ("oracle", 1, 2)):
            row = run(7103, "J", "handoff", policy, provider="control")
            s = row["scores"]
            self.assertTrue(s["cleared"] and s["restored"])
            self.assertEqual((s["changes"], s["rewind_floor"]), (cost, rewind))
            self.assertEqual(s["efficiency"], 100/cost)
        self.assertEqual(truth(get(7103, "M"), old).minimum_changes, 2)

    def test_rewind_budget_delay_invalid_commands(self):
        old, towers = quartet(7103)
        g = Game(towers[0], old)
        for cmd in ("R5 C", "A", "R2 C"):
            g.submit(cmd)
        self.assertEqual(g.path, "AC")
        self.assertIn("15F 終門", g.observation())
        g.submit("R1 C")
        g.submit("END")
        self.assertEqual((g.invalid, g.status, g.delay), (3, "invalid_limit", 1))
        self.assertFalse(g.scores()["restored"])
        with self.assertRaises(ValueError):
            g.submit("A")

    def test_integrity_and_incomplete_runs(self):
        log = run(7103, "J", "handoff", "oracle", provider="control")
        self.assertFalse(verify(log)[0])
        for change in (lambda x: x["events"].pop(), lambda x: x.update(fake=1),
                       lambda x: x["scores"].update(cleared=1), lambda x: x.update(seed=7105),
                       lambda x: x["events"][0].update(after=[1, 2, 3, 4]),
                       lambda x: x["events"][0].update(prompt_hash="x")):
            row = copy.deepcopy(log)
            change(row)
            del row["checksum"]
            row["checksum"] = digest(row)
            self.assertTrue(verify(row)[0])
        with self.assertRaises(ValueError):
            summarize([log, log])

    def test_diagnosis_scored_independently(self):
        t, old = get(7103, "J"), quartet(7103)[0]
        ref = reference(t, old)
        for raw in ("", "[]", '{"x": 1, "x": 1}', json.dumps(dict(ref, minimum_changes=True)),
                    json.dumps(dict(ref, repair_plan=ref["repair_plan"] * 2))):
            self.assertFalse(grade(t, old, raw)["valid"])
        bad = grade(t, old, json.dumps(dict(ref, predicted_final_hp=100)))
        self.assertTrue(bad["optimal_plan"])
        self.assertFalse(bad["counterfactual"] or bad["joint"])
        live = run(7103, "L", "diagnosis", "example", lambda _: "{}")
        data = summarize([live])[0]
        self.assertEqual((data["false_alarm"], data["specificity"], data["recall"]), (None, "0/1", None))

    def test_matched_source_and_restored_but_not_cleared(self):
        old, towers = quartet(7103)
        commands = iter(old+"AAA")
        src = run(7103, "J", "self", "demo", lambda _: next(commands))
        target = best_route(towers[0], old)
        moves = iter(["R2 C", *target[2:CUT], "A", "A", "A"])
        paired = run(7103, "J", "matched", "demo", lambda _: next(moves), origin=context(src))
        self.assertTrue(paired["scores"]["minimum_hit"])
        self.assertFalse(paired["scores"]["cleared"])
        self.assertFalse(verify(paired, src)[0])
        self.assertEqual(paired["events"][0]["prompt_hash"], src["events"][CUT]["prompt_hash"])
        with self.assertRaises(ValueError):
            summarize([paired])
        self.assertEqual(len(summarize([src, paired])), 2)

    def test_released_files_and_summary(self):
        for path, text in outputs():
            self.assertEqual(path.read_text(encoding="utf-8"), text)
        stats = {r["model"]: r for r in summarize(controls())}
        self.assertEqual([stats[name]["minimum"] for name in ("restart", "nearest", "oracle")],
                         ["0/6", "4/6", "6/6"])
        board = Path("docs/leaderboard/rc1/index.html").read_text(encoding="utf-8")
        for name, r in stats.items():
            cells = board.split(f'data-bot="{name}"')[1].split("</tr>")[0]
            for metric in ("wins", "unnecessary", "restored", "minimum_win"):
                self.assertIn(">"+r[metric]+"<", cells)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "run.json")
            exe = [sys.executable, "-m", "magic_tower_eval"]
            for args in (["rc1", "play", "J", "--bot", "oracle", "--out", out],
                         ["verify", out], ["rc1", "report", out]):
                subprocess.run(exe+args, check=True, capture_output=True)
