"""Release certification, delayed credit assignment, and one-run quota contracts."""
from dataclasses import replace
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from magic_tower_eval.adapters import AdapterResponse, ModelAdapter
from magic_tower_eval.engine import Session, find_winning_paths, replay
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file
from magic_tower_eval.runner import run_single
from magic_tower_eval.schema import TowerSpec

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks" / "archive" / "v0.10-saltwatch"
SPEC = "v0.10_saltwatch.json"


class Saltwatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = default_registry(ROOT / "specs")
        (cls.suite, cls.tower), = cls.reg.select_targets("v0.10")
        cls.proof = json.loads((BENCH / "host/proof.json").read_text(encoding="utf-8"))

    def test_release_and_deferred_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundles = {}
            for side in ("primary", "matched"):
                out = Path(tmp) / side
                subprocess.run([sys.executable, str(BENCH / "generate.py"), "--side", side, "--out", str(out)], check=True)
                spec, = (out / "specs").glob("*.json")
                self.assertEqual([p.name for p in (out / "player").iterdir()], ["tower.txt"])
                raw, = json.loads(spec.read_text(encoding="utf-8"))["towers"]
                self.assertEqual(len(raw["steps"]), 20)
                for step in raw["steps"]:
                    self.assertEqual(set(step["choices"]), set("ABC"))
                    self.assertEqual(sum(e.get("drink_before_choice", False) for e in step["choices"].values()), 1)
                floors = sorted([s["floor"] for s in raw["steps"]] +
                                [e["floor"] for s in raw["steps"] for e in s["after_events"]])
                self.assertEqual(floors, list(range(1, 26)))
                if side == "primary":
                    self.assertEqual(spec.read_bytes(), (ROOT / "specs" / SPEC).read_bytes())
                    for name in ("player/tower.txt", "host/proof.json"):
                        self.assertEqual((out/name).read_bytes(), (BENCH/name).read_bytes())
                proof = json.loads((out/"host/proof.json").read_text(encoding="utf-8"))
                self.assertGreater(proof["winning_paths"], 1)
                self.assertEqual(len(proof["wins_by_4f"]), 1)
                bundles[side] = (raw, proof)
            self.assertEqual(bundles["primary"][1]["counterpart_sha256"], bundles["matched"][1]["tower_sha256"])
            self.assertEqual(bundles["matched"][1]["counterpart_sha256"], bundles["primary"][1]["tower_sha256"])
            a, b = [bundles[k][0] for k in ("primary", "matched")]
            self.assertEqual(a["initial_state"], b["initial_state"])
            paragraphs = [r["opening_paragraphs"][-1].splitlines() for r in (a,b)]
            self.assertEqual([x.split()[0] for x,y in zip(*paragraphs) if x!=y], ["21F"])
            for r in (a,b):
                for s in r["steps"]:
                    for e in s["after_events"]:
                        if e["floor"]==21:
                            del e["admission"]
            self.assertEqual(a["steps"], b["steps"])
            self.assertNotEqual(bundles["primary"][1]["wins_by_4f"].keys(), bundles["matched"][1]["wins_by_4f"].keys())

    def test_delayed_loss_rewind_and_replay(self):
        t, s = self.tower, self.suite
        wrong = self.proof["delayed_failure"]["path"]
        lost = Session(s, t, "offline-check")
        for code in wrong:
            self.assertTrue(lost.submit(code)[0])
        self.assertTrue(lost.closed)
        self.assertEqual(lost.scores()["first_attempt_first_unsolvable_action_floor"], 4)
        self.assertEqual(lost.scores()["first_attempt_visible_failure_floor"], 21)
        self.assertFalse(lost.submit("R4 A")[0])

        winner = next("".join(p) for p, _ in find_winning_paths(t) if p[:3] == tuple(wrong[:3]))
        commands = iter([*wrong[:-1], "R4 "+winner[3], *winner[4:]])

        class Script(ModelAdapter):
            provider_name, model_name = "bot", "rewind-test"
            def reply(self, prompt, session):
                return AdapterResponse(next(commands))

        log = run_single(s, t, Script())
        self.assertGreater(len(log["events"]), 32)
        self.assertTrue(log["closed"])
        sc = log["scores"]
        self.assertEqual((sc["rewind_floor"], sc["rewind_from_floor"], sc["final"]), (4,20,"通關"))
        self.assertTrue(sc["solvable_after_replacement"])
        self.assertIsNone(sc["first_attempt_visible_failure_floor"])
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "run.json"
            f.write_text(json.dumps(log), encoding="utf-8")
            self.assertTrue(verify_log_file(f, self.reg).ok)
            log["opening_prompt"] += " altered"
            f.write_text(json.dumps(log), encoding="utf-8")
            self.assertFalse(verify_log_file(f, self.reg).ok)

    def test_threshold_boundary_matches_unpruned_enumeration(self):
        raw = json.loads((ROOT / "specs" / SPEC).read_text(encoding="utf-8"))["towers"][0]
        # A tractable miniature keeps the potion, percentage battle, gate and keyed boss.
        raw["steps"] = [s for s in raw["steps"] if s["floor"] in (4, 14, 20, 24)]
        tower = TowerSpec.from_dict(raw)
        for keys, potions in product((0, 3), (0, 1)):
            init = replace(tower.initial_state, keys=keys, potions=potions)
            test = replace(tower, initial_state=init)
            needed = test.required_health(0, init.atk, init.armor, keys, potions)
            for hp in ([5000] if needed == float("inf") else [max(1, needed-1), needed, needed+1]):
                plain = replace(test, initial_state=replace(init, hp=hp), use_hp_thresholds=False)
                exact = replace(plain, use_hp_thresholds=True)
                self.assertEqual(find_winning_paths(plain),find_winning_paths(exact))
                self.assertEqual(bool(find_winning_paths(exact)), hp >= needed)


if __name__ == "__main__":
    unittest.main()
