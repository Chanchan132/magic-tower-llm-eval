"""Offline checks on a deliberately synthetic bank. Never read a private seed."""
import json
from contextlib import redirect_stdout
from io import StringIO
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.rc7.bank import load, VERSION
from magic_tower_eval.rc7.cases import CASES
from scripts.build_rc7_private import build, ROOT
from scripts import rc7_private_runner as runner


class PrivatePackage(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        files = ["magic_tower_eval/" + name + ".py" for name in (
            "rc1/engine", "rc5/engine", "rc5/game", "rc5/oracle", "rc7/analysis", "rc7/cases", "rc7/game")]
        protocol = dict(version=VERSION, towers=24, stop_percent=90, code={
            p: sha256((ROOT/p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in files})
        cases = {f"B{i:03}": asdict(CASES["H01"]) for i in range(1, 97)}
        bank = dict(version=VERSION, plan=digest(protocol), cases=cases)
        freeze = dict(bank=digest(bank), plan=digest(protocol))
        keys = {c: {"ASK GATE": 4, "ASK GUARD": 2, "PASS": 2} for c in cases}
        self.audit = dict(**freeze, keys=digest(keys), passed=True, replays=2304, shortcuts={
            k: 24 for k in ("ASK GATE", "ASK GUARD", "PASS", "boss", "depth1", "depth2", "depth3")})
        for name, value in dict(plan=protocol, bank=bank, freeze=freeze, keys=keys,
                                audit=self.audit, draw={"key": "exclude-me"}).items():
            self.write(name, value)

    def write(self, name, value):
        (self.folder/(name+".json")).write_text(json.dumps(value), encoding="utf-8")

    def test_guard_and_integrity(self):
        self.assertEqual(len(load(self.folder).cases), 96)
        for change in ({"passed": False}, {"replays": 2303}, {"keys": "bad"},
                       {"shortcuts": dict(self.audit["shortcuts"], depth1=44)}):
            self.write("audit", dict(self.audit, **change))
            with self.assertRaises(ValueError):
                load(self.folder)
        self.write("audit", self.audit)
        self.write("freeze", {})
        with self.assertRaises(ValueError):
            load(self.folder)

    def test_dry_run_no_calls_or_secrets(self):
        target = self.folder/"kit.zip"
        build(self.folder, target)
        with ZipFile(target) as archive:
            self.assertIsNone(archive.testzip())
            self.assertFalse(any("draw" in name for name in archive.namelist()))
            archive.extractall(self.folder)
        app = self.folder/"RC7-p1"/"P1.pyz"
        for flags, count, n in (([], "pending=96", 1), (["--stress"], "pending=2", 8)):
            proc = run([executable, "-I", "-S", "-X", "utf8", str(app), "--dry-run", *flags],
                       cwd=self.folder, env={"PATH": ""}, capture_output=True, encoding="utf8", timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(proc.stdout.count(count), n)
            self.assertNotIn("ASK GATE", proc.stdout)
            self.assertFalse((app.parent/"results").exists())

    @patch("magic_tower_eval.adapters.build_adapter")
    def test_automatic_summary_and_offline_resume(self, build_adapter):
        build_adapter.return_value.reply.return_value = AdapterResponse("ASK GATE", 10, {})
        bank = load(self.folder)
        kit = self.folder/"package"
        build(self.folder, self.folder/"kit.zip")
        with ZipFile(self.folder/"kit.zip") as archive:
            archive.extractall(kit)
        base = kit/"RC7-p1"
        with (patch.object(runner, "EXPECTED_BANK", bank.key),
              patch("sys.argv", ["P1.pyz", "--provider", "codex_cli", "--model", "fixture"]),
              patch("builtins.input", return_value="RUN"), redirect_stdout(StringIO())):
            self.assertEqual(runner.start(base), 0)
            self.assertEqual(runner.start(base), 0)
        self.assertEqual(build_adapter.call_count, 96)
        summary, = (base/"results").rglob("summary-*.json")
        row, = json.loads(summary.read_text(encoding="utf8"))
        self.assertEqual(row["runs"], 96)
