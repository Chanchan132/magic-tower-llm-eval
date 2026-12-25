"""Offline acceptance tests for the RC6.1 host. No provider is started."""
import contextlib
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from magic_tower_eval import execution, records
from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.cli import main
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc5 import study as rc5
from magic_tower_eval.rc5.engine import generate
from magic_tower_eval.rc5.game import EXTRA
from magic_tower_eval.rc6 import study as rc6
from magic_tower_eval.rc6.game import Session


def invalid(*_):
    return "INVALID"


class HostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = generate(4259)

    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)

    def cli(self, *args, expected=0):
        out = StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(main(list(map(str, args))), expected, out.getvalue())
        return out.getvalue()

    def test_prompts_no_extra_disclosure(self):
        a = rc5.setup(self.t, "A", "hint")
        b = rc5.setup(self.t, "A", "hint+")
        c = Session(self.t, "A", 0, "hint+")
        for command in ("A", "B", "BELL 0"):
            self.assertEqual(b.observation(), a.observation() + "\n" + EXTRA)
            self.assertEqual(b.observation(), c.observation())
            self.assertTrue(all(x.submit(command) for x in (a, b, c)))
        e = Session(self.t, "A", 3, "menu-effect")
        self.assertEqual(len(e.available()), 7)
        self.assertTrue(all(set(x) == {"EFFECT"} for x in e.known().values()))
        self.assertNotIn("HP > 18", e.observation())
        self.assertNotIn("early_table", e.public())
        self.assertFalse(e.submit("ASK PRAYER EFFECT"))
        self.assertEqual(e.public()["questions_left"], 3)
        self.assertTrue(e.submit("ASK PRAYER WHEN"))
        self.assertIn("HP > 18", e.observation())
        self.assertEqual(e.public()["questions_left"], 2)
        self.assertEqual(len(Session(self.t, "A").available()), 10)

    def test_legacy_effect_exact_replay(self):
        log = rc6.run(4259, "A", "menu-effect", reply=invalid, label="X")
        legacy = dict(log, mode="menu", variant="menu-3-effect")
        del legacy["checksum"]
        legacy["checksum"] = digest(legacy)
        self.assertEqual(rc6.verify(legacy), log["scores"])
        self.assertEqual(rc6.report([legacy])[0]["mode"], "menu-effect")
        legacy["records"][0]["prompt_hash"] = digest("spoof")
        del legacy["checksum"]
        legacy["checksum"] = digest(legacy)
        with self.assertRaises(ValueError):
            rc6.verify(legacy)

    def test_legacy_sidecar(self):
        game = rc5.run(self.t, "A", reply=invalid)
        meta = dict(version=game["version"], seed=4259, case="A", barrier=10, provider="agy_cli",
                    trial=1, model="mock", log_checksum=game["checksum"], tool_counts=[0]*3,
                    total_tool_calls=0, scores=game["scores"], turn_times_ms=[3, 4, 5],
                    extra_hint=EXTRA, reasoning_effort="high")
        row = records.normalized(records.with_sidecar(game, meta))
        self.assertEqual((row["condition"], row["elapsed_ms"], row["tool_events"]), ("hint+", 12, 0))
        self.assertIsNone(row["tool_policy"])
        self.assertIsNone(records.normalized(game)["tool_events"])
        with self.assertRaises(ValueError):
            records.with_sidecar(game, dict(meta, log_checksum="bad"))

    def test_trials_and_models(self):
        base = rc5.run(self.t, "B", reply=invalid)
        logs = [execution.attach(base, "manual", name, None, trial)
                for name in ("model-a", "model-b") for trial in (1, 2)]
        result = rc5.report(logs)
        self.assertEqual(len(result["groups"]), 2)
        for g in result["groups"]:
            self.assertEqual((g["dead"], g["invalid_end"], g["invalid"]), (0, 2, 6))
            self.assertIsNone(g["usage"])
        with self.assertRaises(ValueError):
            rc5.report(logs + logs[:1])

    @patch("magic_tower_eval.adapters.build_adapter")
    def test_providers_and_execution_integrity(self, build):
        for provider, rc, mode in [("agy_cli", "rc5", "hint+"), ("codex_cli", "rc6", "menu-effect"),
                                   ("claude_code_cli", "rc6", "menu")]:
            folder = self.root / provider
            adapters = [Mock(), Mock()]
            for a in adapters:
                a.reply.return_value = AdapterResponse("bad", 30, {"input_tokens": 3, "private": "x"})
            build.side_effect = adapters
            args = [rc, "run", "--provider", provider, "--model", "fixture", "--trial", "2",
                    "--mode", mode, "--out", folder, "--timeout", "43", "--effort", "high"]
            self.cli(*args)
            build.assert_called_with(provider, "fixture", reasoning_effort="high", timeout=43)
            for a in adapters:
                a.start_conversation.assert_called_once_with(None, None)
                a.close.assert_called_once()
                self.assertEqual(a.reply.call_count, 3)
                prompt, hidden = a.reply.call_args.args
                self.assertIsNone(hidden)
                self.assertNotIn("4259", prompt)
                self.assertNotIn("fixture", prompt)
            self.cli(*args, expected=2)
            self.cli(rc, "verify", folder)
            logs = records.load_logs([folder])
            row = records.normalized(logs[0])
            self.assertEqual((row["provider"], row["model"], row["trial"]), (provider, "fixture", 2))
            self.assertEqual((row["elapsed_ms"], row["format_abort"]), (90, True))
            self.assertEqual(row["usage"], [{"input_tokens": 3}]*3)
            self.assertEqual(row["tool_events"], 0)
            report = json.loads(self.cli(rc, "report", folder))
            group = (report["groups"] if rc == "rc5" else report)[0]
            self.assertEqual(group["usage"]["input_tokens"], 18)
            self.assertEqual(group["invalid_end"], 2)
            edited = deepcopy(logs[0])
            edited["execution"]["turns"][0]["elapsed_ms"] += 1
            with self.assertRaises(ValueError):
                records.verify(edited)
            del edited["execution"]
            with self.assertRaises(ValueError):
                records.verify(edited)

    @patch("magic_tower_eval.adapters.build_adapter")
    def test_accepted_run_same_as_public_replay(self, build):
        source = Path(__file__).resolve().parents[1] / "reports/rc6-4259/runs.json"
        item = next(row for row in records.read(source) if row["condition"] == "Effect")
        build.return_value.reply.side_effect = [AdapterResponse(x) for x in item["commands"]]
        path = self.root / "accepted.json"
        self.cli("rc6", "play", item["tower"], "--mode", "menu-effect", "--provider",
                 "codex_cli", "--model", item["model"], "--out", path)
        self.cli("verify", path)
        row = records.normalized(records.read(path))
        self.assertEqual(row["outcome"], "win")
        self.assertEqual(row["prompt_digest"], item["prompt_digest"])
        self.assertEqual(self.cli("verify", source).strip(), "Verified 24 RC records.")

    @patch("magic_tower_eval.adapters.build_adapter")
    def test_tool_audit_and_close_on_error(self, build):
        target = self.root / "audit.json"
        args = ["rc6", "play", "B", "--model", "fixture", "--provider", "agy_cli", "--out"]
        a = build.return_value
        a.reply.return_value = AdapterResponse("bad", tool_calls=[{"name": "search_web"}])
        self.cli(*args, target, expected=2)
        self.assertEqual(records.normalized(records.read(target))["tool_events"], 3)
        self.cli("rc6", "report", target, expected=2)
        a.reply.side_effect = RuntimeError("interrupted")
        other = target.with_name("none.json")
        self.cli(*args, other, expected=2)
        self.assertFalse(other.exists())
        self.assertEqual(a.close.call_count, 2)

    def test_redacted_and_native_records(self):
        runs = Path(__file__).resolve().parents[1] / "reports/rc6-4259/runs.json"
        payload = records.read(runs)
        item = next(r for r in payload if r["condition"] == "Effect")
        public = next(records.public_rows([item], 6))
        row = records.normalized(public)
        self.assertEqual(row["prompt_digest"], item["prompt_digest"])
        self.assertIsNone(row["elapsed_ms"])
        self.assertEqual(row["condition"], "menu-effect")
        with self.assertRaises(ValueError):
            next(records.public_rows([dict(item, prompt_digest="bad")], 6))
        self.cli("rc5", "verify", runs, expected=2)
