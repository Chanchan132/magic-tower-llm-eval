"""Exercise the downloadable launcher without credentials, network, or a model."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from magic_tower_eval.rc7.cases import CASES
from magic_tower_eval.rc7.game import Session
from scripts.build_rc7_pilot import build


class PilotPackage(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "The fixture CLI uses a POSIX executable")
    def test_zipapp_calls_two_isolated_cli_processes_then_resumes_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "RC7 試測"
            target = folder / "pilot.zip"
            build(target)
            with ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
                archive.extractall(folder)
            with self.assertRaises(FileExistsError):
                build(target)
            base = folder / "RC7-Auto"
            # No real auth or CLIs on this process's search path.
            cli = folder / "codex"
            cli.write_text(f"#!{sys.executable}\n" + r"""
import json, os, sys
from pathlib import Path
assert sys.argv[1] == 'exec' and 'resume' not in sys.argv
assert 'read-only' in sys.argv and '--ignore-user-config' in sys.argv
assert 'shell_tool' in sys.argv and not list(Path.cwd().iterdir())
with open(os.environ['TRACE'], 'a', encoding='utf-8') as out:
    print(json.dumps([str(Path.cwd()), sys.stdin.read()]), file=out)
print(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'ASK GATE'}}))
print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 20}}))
""", encoding="utf-8")
            cli.chmod(0o755)
            trace = folder / "trace"
            env = dict(PATH=str(folder), HOME=str(folder), TRACE=str(trace), PYTHONUTF8="1")
            cmd = [sys.executable, "-I", "-S", "-X", "utf8", str(base / "RC7.pyz")]
            for _ in range(2):
                proc = subprocess.run(cmd, cwd=folder, env=env, capture_output=True,
                                      encoding="utf-8", timeout=120)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("答對 1/2", proc.stdout)
            calls = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(calls), 2)
            self.assertNotEqual(calls[0][0], calls[1][0])
            self.assertEqual([p for _, p in calls],
                             [Session(CASES[case], "00").prompt() for case in ("H01", "H02")])
            self.assertEqual(len(list((base / "results").rglob("*.json"))), 2)
            self.assertEqual(len(list((base / "results").glob("*.txt"))), 1)
