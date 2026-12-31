"""End-to-end zipapp tests with local fake Codex, agy and Claude Code binaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from magic_tower_eval.rc8.cases import CASES
from magic_tower_eval.rc8.study import reference
from scripts.build_rc8_pilot import build

# The scripts receive only a public prompt. They assert a fresh, isolated CLI
# working directory per game and the same one between turns.
STUB = r'''
from pathlib import Path
import hashlib, json, os, sys

name = Path(sys.argv[0]).name
directory = Path.cwd()
trace = Path(os.environ["TRACE"])
scripts = json.loads(Path(os.environ["MOVES"]).read_text(encoding="utf-8"))
past = trace.read_text(encoding="utf-8").splitlines() if trace.exists() else []
turn = past.count(str(directory))
assert not list(directory.iterdir())

def step(prompt):
    global turn
    turn += 1
    with trace.open("a", encoding="utf-8") as stream:
        print(directory, file=stream)
    key = hashlib.sha256(json.dumps(prompt, ensure_ascii=False).encode()).hexdigest()
    return scripts[key]

if name == "codex":
    assert sys.argv[1] == "exec"
    assert ("resume" in sys.argv) == bool(turn)
    assert "--ignore-rules" in sys.argv
    if turn:
        assert directory.name in sys.argv
    else:
        assert "read-only" in sys.argv
    action = step(sys.stdin.read())
    print(json.dumps(dict(type="thread.started", thread_id=directory.name)))
    print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=action))))
    print(json.dumps(dict(type="turn.completed", usage=dict(input_tokens=turn*3))))
elif name == "agy":
    assert "--settings" in sys.argv
    for line in sys.stdin:
        action = step(json.loads(line)["message"]["content"])
        result = dict(status="SUCCESS", response=action, usage=dict(input_tokens=turn*3))
        print(json.dumps(dict(event="result", result=result)), flush=True)
else:
    assert name == "claude" and sys.argv[sys.argv.index("--tools")+1] == ""
    assert ("--resume" in sys.argv) == bool(turn)
    assert ("--session-id" in sys.argv) != bool(turn)
    action = step(sys.stdin.read())
    print(json.dumps(dict(type="result", result=action, usage=dict(input_tokens=3))))
'''


class PackTest(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "Uses executable POSIX fixtures")
    def test_five_games_three_cli_formats_and_resumption(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / "RC8 測試"
            archive = root / "fixture.zip"
            build(archive)
            with ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.namelist()), 6)
                z.extractall(root)
            with self.assertRaises(FileExistsError):
                build(archive)
            base = root / "RC8-Auto"
            with ZipFile(base / "RC8.pyz") as z:
                self.assertTrue(all(key.endswith(".py") for key in z.namelist()))
                self.assertFalse(any("rc7" in key for key in z.namelist()))
            for binary in ("codex", "agy", "claude"):
                target = root / binary
                target.write_text(f"#!{sys.executable}\n" + STUB, encoding="utf-8")
                target.chmod(0o755)
            players = "codex_cli alpha max\nagy_cli beta xhigh\nclaude_code_cli gamma high\n"
            (base / "players.txt").write_text(players, encoding="utf-8-sig")
            moves = root / "moves"
            trace = root / "trace"
            logs = [reference(c) for c in CASES]
            scripts = {r["prompt_hash"]: r["raw"] for log in logs for r in log["records"]}
            moves.write_text(json.dumps(scripts), encoding="utf-8")
            env = dict(PATH=str(root), HOME=str(root), TRACE=str(trace), MOVES=str(moves), PYTHONUTF8="1")

            def execute(*args, text="RUN\n"):
                proc = subprocess.run([sys.executable, "-I", "-S", "-X", "utf8",
                                       str(base/"RC8.pyz"), *args], cwd=root, env=env,
                                      input=text, capture_output=True, encoding="utf-8", timeout=90)
                self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout[-300:])
                return proc.stdout

            self.assertIn("pending=5", execute(text="\n"))
            self.assertFalse(trace.exists())
            self.assertFalse((base / "results").exists())
            text = execute()
            self.assertEqual(text.count("三張任務卡全數最優　是"), 3)
            self.assertEqual(text.count("登頂局保住原有委託 6/8"), 3)
            self.assertEqual(text.count("提問順序　ASK DRUG WHEN"), 3)
            self.assertEqual(text.count("CLI 完整回報的用量　input_tokens"), 6)
            # The desktop runner also prints its preflight before reading RUN.
            self.assertIn("pending=0 saved=5", execute())
            calls = trace.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(set(calls)), 15)
            self.assertEqual(len(calls), 3 * sum(len(l["records"]) for l in logs))
            result, = (base / "results").glob("*.zip")
            with ZipFile(result) as z:
                rows = json.loads(z.read("summary.json"))
                self.assertEqual(len(rows), 6)
                self.assertEqual(len(z.namelist()), 18)
                self.assertEqual({r["effort"] for r in rows}, {"max", "xhigh", "high"})
                for row in rows:
                    count = sum(len(l["records"]) for l in logs if l["track"] == row["track"])
                    self.assertEqual(row["usage"], {"input_tokens": count * 3})
            self.assertEqual(json.loads(execute("report", str(result))), rows)
