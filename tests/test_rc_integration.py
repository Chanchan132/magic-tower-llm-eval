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

    def test_cumulative_threads_and_incremental_usage(self):
        turns = [dict(input_tokens=x, reasoning_output_tokens=y)
                 for x, y in [(10, 100), (20, 350), (35, 350)]]
        self.assertEqual(execution.conversation_usage("codex_cli", turns), turns[-1])
        for vendor in ("agy_cli", "claude_code_cli"):
            self.assertEqual(execution.conversation_usage(vendor, turns),
                             dict(input_tokens=65, reasoning_output_tokens=800))
        self.assertEqual(execution.conversation_usage("codex_cli", [*turns, None]), {})
        self.assertEqual(execution.conversation_usage("codex_cli", [*turns, {"input_tokens": 40}]),
                         {"input_tokens": 40})
        turns[-1]["input_tokens"] = 0
        self.assertEqual(execution.conversation_usage("codex_cli", turns),
                         {"reasoning_output_tokens": 350})
        rows = [dict(result="win", policy=None, elapsed_ms=5, tool_counts=[0], usage=t)
                for t in (turns, turns[:1])]
        self.assertEqual(execution.stats(("test", "codex_cli", None), rows)["usage"],
                         {"reasoning_output_tokens": 450})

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
            self.assertEqual(group["usage"]["input_tokens"], 6 if provider == "codex_cli" else 18)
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

    def test_top_level_verify_discovers_public_directories(self):
        reports = Path(__file__).resolve().parents[1] / "reports"
        for folder, count in [("rc3-261208", 24), ("rc5-4259", 36), ("rc6-4259", 24)]:
            with self.subTest(folder=folder):
                out = self.cli("verify", reports / folder)
                self.assertEqual(out.strip(), f"Verified {count} RC records.")
        self.assertEqual(self.cli("verify", reports).strip(), "Verified 84 RC records.")
        self.assertEqual(self.cli("rc3", "verify", reports / "rc3-261208").count("OK "), 24)

    def test_mixed_directory_and_invalid_inputs(self):
        repo = Path(__file__).resolve().parents[1]
        old = next((repo / "results/v0.4").glob("*.json"))
        game = rc5.run(self.t, "A", reply=invalid)
        (self.root / "run.json").write_text(json.dumps(game), encoding="utf-8")
        archive = records.read(repo / "reports/rc6-4259/runs.json")
        (self.root / "renamed.json").write_text(json.dumps(archive[:1]), encoding="utf-8")
        before = self.cli("verify", self.root, old)
        self.assertIn("Verified 2 RC records.", before)
        self.assertIn("3 passed, 0 failed", before)

        bad = self.root / "broken.json"
        for content in ("{", "[]", "null", '{"bad":true}', json.dumps(dict(game, checksum="broken"))):
            with self.subTest(content=content[:15]):
                bad.write_text(content, encoding="utf-8")
                out = self.cli("verify", self.root, expected=1)
                self.assertIn("broken.json", out)
                self.assertIn("Verified 2 RC records.", out)
                self.assertNotIn("Traceback", out)
        empty = self.root / "empty"
        empty.mkdir()
        for missing in (empty, self.root / "absent"):
            out = self.cli("verify", old, missing, expected=1)
            self.assertIn(str(missing), out)
            self.assertIn("1 passed, 1 failed", out)

    def test_history_report_rejects_partial_mixed_and_destructive_outputs(self):
        repo = Path(__file__).resolve().parents[1]
        old = next((repo / "results/v0.4").glob("*.json"))
        log = self.root / "history.json"
        log.write_bytes(old.read_bytes())
        output = self.root / "summary.md"
        for path, hint in [
            (repo / "reports", "records"),
            (repo / "reports/rc3-261208", "rc3 report"),
            (repo / "reports/rc6-4259/runs.json", "rc6 report"),
            (repo / "benchmarks/v1.0-RC4/study/logs", "rc4 report"),
            (self.root / "missing", "Input not found"),
        ]:
            with self.subTest(path=path):
                error = self.cli("report", log, path, "--out", output, expected=1)
                self.assertIn(hint, error)
                self.assertFalse(output.exists())
        self.assertIn("overwrite", self.cli("report", log, "--out", log, expected=1))
        self.assertEqual(log.read_bytes(), old.read_bytes())
        self.cli("report", log, "--out", output)
        self.assertIn("PASS", output.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(self.cli("report", self.root, "--format", "json"))["total_runs"], 1)

    def test_sidecar_directory_validates_identity_and_timing(self):
        game = rc5.run(self.t, "A", reply=invalid)
        log = self.root / "logs/player/A.json"
        meta = self.root / "meta/player/A.meta.json"
        log.parent.mkdir(parents=True)
        meta.parent.mkdir(parents=True)
        log.write_text(json.dumps(game), encoding="utf-8")
        (self.root / "report.json").write_text("{}", encoding="utf-8")
        info = dict(version=game["version"], seed=4259, case="A", barrier=10, provider="agy_cli",
                    trial=1, model="player", log_checksum=game["checksum"], tool_counts=[0]*3,
                    total_tool_calls=0, scores=game["scores"], turn_times_ms=[3, 4, 5],
                    reasoning_effort="high")
        self.assertIn("Missing legacy metadata", self.cli("verify", self.root, expected=1))
        self.assertIn("Verified 1 RC record", self.cli("verify", log))
        meta.write_text(json.dumps(info), encoding="utf-8")
        self.assertIn("Verified 1 RC record", self.cli("verify", self.root))
        meta.write_text(json.dumps(dict(info, log_checksum="bad")), encoding="utf-8")
        self.assertIn("Sidecar mismatch", self.cli("verify", self.root, expected=1))
        log.unlink()
        self.assertIn("Unpaired", self.cli("verify", self.root, expected=1))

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
