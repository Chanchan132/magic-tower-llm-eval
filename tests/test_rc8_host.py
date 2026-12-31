"""Offline host contract. Never call a real provider."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.cli import main
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc8.host import report
from magic_tower_eval.rc8.study import reference, verify


def player(case):
    adapter = Mock()
    adapter.reply.side_effect = [
        AdapterResponse(r["raw"], 25, {"input_tokens": (i+1)*10, "private": 9})
        for i, r in enumerate(reference(case)["records"])
    ]
    return adapter


class HostTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        builder = patch("magic_tower_eval.adapters.build_adapter")
        self.addCleanup(builder.stop)
        self.build = builder.start()
        self.pilot = ["rc8", "pilot", "--out", self.root, "--player", "codex_cli", "fixture", "high"]
        self.run_one = ["rc8", "run", "--provider", "codex_cli", "--model", "fixture",
                        "--out", self.root, "--cases", "Y04"]

    def cli(self, *args, rc=0):
        text = StringIO()
        with redirect_stdout(text), redirect_stderr(text):
            code = main(list(map(str, args)))
        self.assertEqual(code, rc, text.getvalue())
        return text.getvalue()

    def test_pilot_incomplete_then_resume_and_check_identity(self):
        cmd = [*self.pilot, "--cases", "Y01", "Y02"]
        self.assertIn("pending=2", self.cli(*cmd, "--dry-run"))
        self.cli(*self.pilot, "--cases", "Y01", "Y01", rc=2)
        self.build.assert_not_called()
        self.assertFalse(list(self.root.iterdir()))
        first, second, third = player("Y01"), Mock(), player("Y02")
        second.reply.side_effect = TimeoutExpired("cli", 1)
        self.build.side_effect = first, second, third
        self.assertIn("逾時", self.cli(*cmd, rc=2))
        self.assertEqual(len(list(self.root.rglob("*.json"))), 1)
        self.assertIn("pending=1 saved=1", self.cli(*cmd))
        self.assertIn("pending=0 saved=2", self.cli(*cmd))
        self.assertEqual(self.build.call_count, 3)
        for a in first, second, third:
            a.start_conversation.assert_called_once_with(None, None)
            a.close.assert_called_once()
        file, = self.root.glob("*.zip")
        row, = json.loads(self.cli("rc8", "report", file))
        self.assertEqual((row["optimal"], row["runs"], row["trio_optimal"]), (2, 2, None))
        self.assertEqual(row["usage"], dict(input_tokens=200))
        self.assertEqual(row["elapsed_ms"], 500)
        self.assertEqual(len(json.loads(self.cli("rc8", "verify", file))), 2)
        self.cli("rc8", "report", file, file, rc=2)
        with ZipFile(file) as src, ZipFile(self.root/"bad.zip", "w") as dst:
            for name in src.namelist():
                dst.writestr(name, b"[]" if name == "summary.json" else src.read(name))
        self.cli("rc8", "verify", self.root/"bad.zip", rc=2)
        log_a, log_b = sorted(self.root.rglob("*.json"))
        log_b.write_bytes(log_a.read_bytes())
        self.cli(*cmd, rc=2)
        self.assertEqual(self.build.call_count, 3)

    def test_main_cli_verify_and_records_and_no_resume_overwrite(self):
        self.build.return_value = player("Y04")
        self.cli(*self.run_one)
        self.cli(*self.run_one, rc=2)
        self.cli(*self.run_one, "--effort", "low", "--resume", rc=2)
        self.assertIn("saved=1", self.cli(*self.run_one, "--resume"))
        self.build.assert_called_once()
        self.assertIn("Verified 1 RC record", self.cli("verify", self.root))
        row, = json.loads(self.cli("records", self.root))
        self.assertEqual((row["track"], row["condition"], row["outcome"]), ("handoff", "preserve", "win"))
        self.assertIn("1.0-RC8-p0", self.cli("records", "--format", "csv", self.root))
        path, = self.root.glob("*.json")
        log = json.loads(path.read_text(encoding="utf-8"))
        log["execution"]["turns"][0]["elapsed_ms"] += 1
        with self.assertRaises(ValueError):
            verify(log)
        log["checksum"] = digest({k: v for k, v in log.items() if k != "checksum"})
        log["records"][0]["raw"] = "R2 C"
        with self.assertRaises(ValueError):
            verify(log)

    def test_manual_reference_and_tools_do_not_enter_model_report(self):
        self.cli("rc8", "reference", "Y04", "--out", self.root/"ref.json")
        with patch("builtins.input", side_effect=["KEEP", "B", "A", "A"]):
            self.cli("rc8", "play", "Y04", "--out", self.root/"human.json")
        for file in self.root.glob("*.json"):
            self.assertTrue(json.loads(self.cli("rc8", "verify", file))["optimal"])
            with self.assertRaises(ValueError):
                report([json.loads(file.read_text(encoding="utf-8"))])
        adapter = Mock()
        adapter.reply.side_effect = [AdapterResponse("bad", 1, {}, [{}])] * 3
        self.build.return_value = adapter
        self.assertIn("Tool events", self.cli(*self.run_one, rc=2))
        path, = self.root.glob("4259*.json")
        self.assertEqual(json.loads(self.cli("rc8", "verify", path))["result"], "invalid")
        self.cli("rc8", "report", path, rc=2)
        self.cli(*self.run_one, "--resume", rc=2)
        self.build.assert_called_once()

    def test_new_trials_are_separate_and_missing_telemetry_not_imputed(self):
        self.build.return_value.reply.return_value = AdapterResponse("bad")
        for trial in (1, 2):
            self.cli(*self.run_one, "--trial", trial)
        rows = json.loads(self.cli("rc8", "report", self.root))
        self.assertEqual([r["trial"] for r in rows], [1, 2])
        self.assertTrue(all(r["invalid_end"] == 1 and r["usage"] is None and not r["optimal"] for r in rows))
