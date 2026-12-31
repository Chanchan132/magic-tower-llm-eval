"""Offline checks for the private p1 host. Never embed a private opening or answer."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from magic_tower_eval import execution
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc8.analysis import solutions
from magic_tower_eval.rc8.bank import load
from magic_tower_eval.rc8.cases import ORIGINAL, Rules
from magic_tower_eval.rc8.cli import start
from magic_tower_eval.rc8.game import Session, receipts
from magic_tower_eval.rc8.host import report
from magic_tower_eval.rc8.pilot import load_bundle, summary
from magic_tower_eval.rc8.study import reference, run, verify
from scripts.build_rc8_p1 import build

ROOT = Path(__file__).resolve().parents[1]
BANK_PATH = ROOT / "private/RC8-p1/bank.json"


class PublicChecks(unittest.TestCase):
    def test_cache_separates_sides_and_commission_thresholds(self):
        default = receipts(ORIGINAL)
        for side in ("A", "B"):
            self.assertTrue(all(receipts(ORIGINAL, Rules(side, 1, 1)).values()))
            self.assertFalse(any(receipts(ORIGINAL, Rules(side, 999, 999)).values()))
            self.assertEqual(solutions(Rules(side, 1, 1)).wins, 100 if side == "A" else 103)
        self.assertEqual(receipts(ORIGINAL), default)

    def test_missing_malformed_and_p0_fallback(self):
        with TemporaryDirectory() as tmp, patch("magic_tower_eval.adapters.build_adapter") as player:
            path = Path(tmp) / "bank.json"
            cmd = ["pilot", "--player", "codex_cli", "fixture", "--scope", "full"]
            with redirect_stderr(StringIO()):
                self.assertEqual(start(cmd), 2)
                self.assertEqual(start(cmd, default_bank=path), 2)
                path.write_text("{}", encoding="utf-8")
                self.assertEqual(start(cmd, default_bank=path), 2)
            player.assert_not_called()


@unittest.skipUnless(BANK_PATH.is_file(), "Private RC8 p1 host bank required")
class FrozenBank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = load(BANK_PATH)
        cls.refs = {c: reference(c, cls.bank) for c in cls.bank.cases}

    def hosted(self, case, moves=None, trial=1):
        if moves is None:
            moves = [r["raw"] for r in self.refs[case]["records"]]
        it = iter(moves)
        log = run(case, lambda _: next(it), bank=self.bank)
        turns = [dict(elapsed_ms=1, tool_count=0, usage=None) for _ in log["records"]]
        return execution.attach(log, "codex_cli", "mock", "high", trial, turns, 30)

    def test_frozen_order_prompts_and_isolation(self):
        b = self.bank
        self.assertEqual(b.audit()["cases"], 12)
        self.assertNotEqual(b.order(1), b.order(2))
        self.assertEqual(b.order(1)[:1], b.order(1, "smoke"))
        for scope, pairs in (("full", b.core+b.controls), ("core", b.core), ("controls", b.controls)):
            order = b.order(1, scope)
            self.assertEqual(len(set(order)), 2*len(pairs))
            for x, y in pairs:
                self.assertEqual(abs(order.index(x)-order.index(y)), len(pairs))
        self.assertEqual(len({Session(c, b).prompt() for c in b.cases}), 12)
        for c, ref in self.refs.items():
            session = Session(c, b)
            self.assertEqual(session.phase, "commit")
            self.assertFalse(session.available())
            self.assertNotIn(c, session.prompt())
            self.assertNotIn(session.task.card, session.prompt())
            self.assertTrue(verify(ref, b)["optimal"])
            with self.assertRaises(ValueError):
                verify(ref)
            with self.assertRaises(ValueError):
                report([ref], b)
        with self.assertRaises(ValueError):
            verify(reference("Y04"), b)
        with TemporaryDirectory() as tmp:
            altered = json.loads(BANK_PATH.read_text())
            altered["cases"].pop(next(iter(b.cases)))
            path = Path(tmp) / "altered.json"
            path.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                load(path)

    def test_complete_partial_invalid_and_cross_trial_reports(self):
        b = self.bank
        logs = [self.hosted(c) for c in b.order(1)]
        row, = report(logs, b)
        self.assertEqual((row["runs"], row["wins"], row["task_met"], row["optimal"]), (12,)*4)
        self.assertEqual((row["core"]["optimal"], row["controls"]["optimal"]), (8, 4))
        for field in ("flip", "stay"):
            self.assertEqual(row[field]["both_optimal"], 2)
        for field in ("keep", "repair"):
            self.assertEqual(row[field]["optimal"], 2)
        self.assertEqual(row["first"]["optimal_commitment"], 12)
        self.assertEqual(row["optimal_drops"], 0)
        self.assertFalse(row["missing"])
        text = summary([row])
        self.assertFalse(any(c in text for c in b.cases))
        self.assertNotIn("KEEP", text)
        first, = report(logs[:6], b)
        self.assertEqual(len(first["missing"]), 6)
        self.assertEqual(first["flip"]["complete"] + first["stay"]["complete"], 0)
        a, z = b.core[0]
        bad = self.hosted(a, ["?"]*3)
        row, = report([bad, self.hosted(z)], b)
        self.assertEqual((row["runs"], row["optimal"], row["invalid_end"], row["first"]["no_commitment"]),
                         (2, 1, 1, 1))
        self.assertEqual(row["flip"]["complete"] + row["stay"]["complete"], 1)
        self.assertEqual(row["flip"]["both_optimal"] + row["stay"]["both_optimal"], 0)
        split = report([bad, self.hosted(z, trial=2)], b)
        self.assertEqual(len(split), 2)
        self.assertTrue(all(r["flip"]["complete"] + r["stay"]["complete"] == 0 for r in split))
        with self.assertRaises(ValueError):
            report([bad, bad], b)
        with self.assertRaises(ValueError):
            report([bad, reference("Y01")], b)
        with self.assertRaises(ValueError):
            verify(dict(bad, bank="wrong"), b)

    def test_fixed_policy_baseline_and_execution_errors(self):
        b = self.bank
        for card in ("economy", "preserve"):
            logs = []
            for pair in b.core:
                use = next(c for c in pair if b.cases[c].card == card)
                for c in pair:
                    logs.append(self.hosted(c, [r["raw"] for r in self.refs[use]["records"]]))
            row, = report(logs, b)
            self.assertEqual((row["wins"], row["optimal"], row["flip"]["both_optimal"],
                              row["stay"]["both_optimal"]), (8, 6, 0, 2))
        # An optimal first move followed by a legal wrong choice is an execution loss.
        for c, ref in self.refs.items():
            session = Session(c, b)
            first, second = (r["raw"] for r in ref["records"][:2])
            session.submit(first)
            wrong = next((m for m in session.legal() if m != second), None)
            if wrong:
                break
        log = self.hosted(c, [first, wrong, "?", "?", "?"])
        row, = report([log], b)
        self.assertEqual((row["first"]["optimal_commitment"], row["optimal_drops"], row["optimal"]), (1, 1, 0))

    def test_api_wizard_smoke_full_resume_and_turns(self):
        from test_rc8_claude import events, response, KEY, MODEL, SECRET
        b = self.bank
        with TemporaryDirectory() as tmp, patch("http.client.HTTPSConnection") as net, \
                patch.dict(os.environ, {"ANTHROPIC_API_KEY": KEY}, clear=True):
            base = Path(tmp)
            def wizard(scope, pending):
                conn = net.return_value
                conn.reset_mock()
                turns = [self.refs[c]["records"] for c in pending]
                listing = response(json.dumps(dict(data=[dict(id=MODEL)])).encode())
                conn.getresponse.side_effect = [listing, *[events(r["raw"]) for rs in turns for r in rs]]
                stdout = StringIO()
                with redirect_stdout(stdout), patch("builtins.input", side_effect=["1", scope, "max", "65536", "RUN"]):
                    self.assertEqual(start(["claude", "--out", tmp], default_bank=BANK_PATH), 0)
                self.assertNotIn(KEY, stdout.getvalue())
                self.assertIn(f"pending={len(pending)}", stdout.getvalue())
                calls = iter(conn.request.call_args_list)
                self.assertEqual(next(calls).args[0], "GET")
                for rs in turns:
                    for i, r in enumerate(rs):
                        body = json.loads(next(calls).args[2])
                        self.assertNotIn("tools", body)
                        self.assertEqual(body["max_tokens"], 65536)
                        self.assertEqual(len(body["messages"]), 2*i+1)
                        self.assertEqual(digest(body["messages"][-1]["content"]), r["prompt_hash"])
                self.assertIsNone(next(calls, None))
            wizard("1", b.order(1)[:1])
            wizard("2", b.order(1)[1:])
            wizard("2", [])
            sizes = []
            for path in base.glob("*.zip"):
                logs = load_bundle(path, b)
                sizes.append(len(logs))
                self.assertEqual(report(logs, b)[0]["optimal"], len(logs))
                with ZipFile(path) as z:
                    for name in z.namelist():
                        self.assertNotIn(KEY.encode(), z.read(name))
                        self.assertNotIn(SECRET.encode(), z.read(name))
                with self.assertRaises(ValueError):
                    load_bundle(path)
            self.assertEqual(sorted(sizes), [1, 12])

    def test_interrupted_api_game_restarts_and_tampered_saves_stop_before_requests(self):
        from test_rc8_claude import events, KEY, MODEL
        first, second = self.bank.order(1)[:2]
        a, b = (self.refs[c]["records"] for c in (first, second))
        with TemporaryDirectory() as tmp, patch("http.client.HTTPSConnection") as net, \
                patch.dict(os.environ, {"ANTHROPIC_API_KEY": KEY}, clear=True):
            cmd = ["pilot", "--out", tmp, "--player", "anthropic", MODEL, "--cases", first, second]
            conn = net.return_value

            def launch(code):
                out = StringIO()
                with redirect_stdout(out), redirect_stderr(out):
                    self.assertEqual(start(cmd, default_bank=BANK_PATH), code)
                return out.getvalue()

            conn.getresponse.side_effect = [*[events(r["raw"]) for r in a], events(b[0]["raw"]), TimeoutError()]
            self.assertIn("未自動重送", launch(2))
            self.assertEqual(conn.request.call_count, len(a)+2)
            saved, = Path(tmp).rglob("*.json")
            self.assertFalse(list(Path(tmp).glob("*.zip")))
            data = saved.read_bytes()
            conn.reset_mock()
            conn.getresponse.side_effect = [events(r["raw"]) for r in b]
            self.assertIn("pending=1 saved=1", launch(0))
            self.assertEqual(conn.request.call_count, len(b))
            self.assertEqual(len(json.loads(conn.request.call_args_list[0].args[2])["messages"]), 1)
            self.assertEqual(saved.read_bytes(), data)
            result, = Path(tmp).glob("*.zip")
            self.assertEqual(len(load_bundle(result, self.bank)), 2)
            conn.reset_mock()
            log = json.loads(data)
            log["execution"]["turns"][0]["elapsed_ms"] += 1
            saved.write_text(json.dumps(log), encoding="utf-8")
            launch(2)
            conn.request.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "Uses POSIX executable fixtures")
    def test_packaged_players_and_resume(self):
        from test_rc8_pack import STUB
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "RC8 測試"
            archive = root / "host.zip"
            build(archive, BANK_PATH)
            with ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                z.extractall(root)
            base = root / "RC8-p1-Host"
            for binary in ("codex", "agy", "claude"):
                path = root / binary
                path.write_text(f"#!{sys.executable}\n" + STUB, encoding="utf-8")
                path.chmod(0o755)
            moves = root / "moves"
            trace = root / "trace"
            scripts = {r["prompt_hash"]: r["raw"] for ref in self.refs.values() for r in ref["records"]}
            moves.write_text(json.dumps(scripts), encoding="utf-8")
            env = dict(PATH=str(root), HOME=str(root), TRACE=str(trace), MOVES=str(moves), PYTHONUTF8="1")
            def execute(*args, text="2\nRUN\n", code=0):
                proc = subprocess.run([sys.executable, "-I", "-S", "-X", "utf8", str(base/"RC8.pyz"), *args],
                                      env=env, cwd=root, input=text, capture_output=True, encoding="utf-8", timeout=90)
                self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout[-300:])
                return proc.stdout
            self.assertEqual(json.loads(execute("audit"))["cases"], 12)
            self.assertEqual(execute(text="2\n2\n\n").count("pending=12"), 4)
            self.assertFalse(trace.exists())
            self.assertFalse((base/"results").exists())
            players = "codex_cli alpha max\nagy_cli beta xhigh\nclaude_code_cli gamma high\n"
            (base/"players.txt").write_text(players, encoding="utf-8-sig")
            self.assertEqual(execute().count("完整最優 12/12"), 3)
            self.assertIn("pending=0 saved=12", execute())
            calls = trace.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(set(calls)), 36)
            self.assertEqual(len(calls), 3*sum(len(l["records"]) for l in self.refs.values()))
            result, = (base/"results").glob("*.zip")
            rows = json.loads(execute("report", str(result)))
            self.assertEqual(len(rows), 3)
            self.assertEqual(len(json.loads(execute("verify", str(result)))), 36)
            self.assertTrue(all(r["usage"]["input_tokens"] == len(calls) for r in rows))
            self.assertEqual(execute("report", str(result), "--summary"), summary(rows))
            (base/"bank.json").rename(base/"removed.json")
            execute("audit", code=2)
