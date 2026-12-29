"""Offline RC7 host contract. Never use a real account in a regression test."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from magic_tower_eval import execution
from magic_tower_eval.adapters import AdapterResponse
from magic_tower_eval.cli import main
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc7.analysis import analyze
from magic_tower_eval.rc7.bank import Bank
from magic_tower_eval.rc7.cases import CASES
from magic_tower_eval.rc7.game import Session
from magic_tower_eval.rc7.host import report
from magic_tower_eval.rc7.study import reference, verify


def player(*replies):
    adapter = Mock()
    adapter.reply.side_effect = [
        AdapterResponse(r, 4, {"input_tokens": 6, "private": 42}) if isinstance(r, str) else r
        for r in replies
    ]
    return adapter


class HostTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        builder = patch("magic_tower_eval.adapters.build_adapter")
        self.build = builder.start()
        self.addCleanup(builder.stop)
        self.pilot = ["pilot", "--player", "codex_cli", "demo", "--out", self.root]
        self.batch = ["run", "--provider", "codex_cli", "--model", "demo", "--out", self.root]

    def cli(self, *args, expected=0):
        output = StringIO()
        with redirect_stderr(output), redirect_stdout(output):
            status = main(["rc7", *map(str, args)])
        self.assertEqual(status, expected, output.getvalue())
        return output.getvalue()

    def logs(self):
        return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(self.root.rglob("*.json"))]

    def test_first_reply_only_public_input_separate_sessions_and_verified_report(self):
        players = [player("ask gate"), player("ASK GUARD")]
        self.build.side_effect = players
        self.cli(*self.batch, "--effort", "high", "--trial", 3)
        for adapter, code in zip(players, ["H01", "H02"]):
            adapter.start_conversation.assert_called_once_with(None, None)
            adapter.reply.assert_called_once_with(Session(CASES[code], "11").prompt(), None)
            adapter.close.assert_called_once()
        self.assertEqual(self.build.call_count, 2)
        logs = self.logs()
        self.assertIsNone(logs[0]["world"])
        self.assertEqual(logs[0]["records"][0]["raw"], "ask gate")
        self.assertNotIn("private", json.dumps(logs))
        scores = json.loads(self.cli("verify", self.root))
        self.assertEqual([s["query_gap"] for s in scores], [0, 0])
        row, = json.loads(self.cli("report", self.root))
        self.assertEqual((row["runs"], row["correct"], row["both_correct"]), (2, 2, 1))
        self.assertEqual((row["elapsed_ms"], row["usage"]), (8, {"input_tokens": 12}))
        self.assertNotIn("wins", row)
        self.cli("report", self.root, self.root, expected=2)
        self.assertEqual(self.build.call_count, 2)

    def test_invalid_and_pass_no_retry_or_automatic_correction(self):
        self.build.side_effect = [player("ASK GATE\nexplanation"), player("PASS")]
        self.cli(*self.batch)
        row, = report(self.logs())
        self.assertEqual((row["correct"], row["invalid"], row["complete_pairs"]), (0, 1, 1))
        self.assertEqual([c["choice"] for c in row["cases"]], [None, "PASS"])
        self.assertEqual([c["gap"] for c in row["cases"]], [None, 2])

    def test_private_bank_plan_resume_and_isolation(self):
        # Stand-ins use public p0 examples only.
        cases = {"B001": CASES["H01"], "B002": CASES["H02"]}
        bank = Bank("fixture", cases, {c: analyze(h)[1] for c, h in cases.items()})
        flags = ["--bank", self.root / "test-bank"]
        with patch("magic_tower_eval.rc7.cli.load", return_value=bank):
            job = [*self.batch, *flags, "--resume"]
            self.assertIn("pending=2", self.cli(*job, "--dry-run"))
            self.cli(*job, "--cases", "B001", "H02", expected=2)
            self.cli(*job, "--stage", "game", expected=2)
            self.build.assert_not_called()
            self.build.side_effect = [player("ASK GATE"), player("ASK GUARD")]
            self.cli(*job, "--cases", "B001")
            self.assertIn("saved=1", self.cli(*job, "--dry-run"))
            self.cli(*job)
            self.cli(*job)
            self.cli(*job, "--effort", "other", expected=2)
            self.cli("verify", self.root, *flags)
            self.cli("verify", self.root, expected=2)
            row, = json.loads(self.cli("report", self.root, *flags))
            self.assertEqual((row["bank"], row["both_correct"], row["switch_correct"]), ("fixture", 1, 2))
            self.assertEqual(self.build.call_count, 2)
            with self.assertRaises(ValueError):
                verify(self.logs()[0], Bank("other", cases, bank.values))

    def test_complete_game_uses_one_conversation_and_replays_without_a_provider(self):
        for mode, arm in [("ask", "adaptive"), ("masked", "masked"), ("full", "full")]:
            ref = reference("H01", "10", arm)
            adapter = player(*(r["command"] for r in ref["events"]))
            self.build.return_value = adapter
            self.cli(*self.batch, "--cases", "H01", "--stage", "game", "--world", "10", "--mode", mode)
            adapter.start_conversation.assert_called_once_with(None, None)
            adapter.close.assert_called_once()
            self.assertEqual([digest(c.args[0]) for c in adapter.reply.call_args_list],
                             [r["prompt_hash"] for r in ref["events"]])
            self.assertTrue(all(c.args[1] is None for c in adapter.reply.call_args_list))
            log = next(r for r in self.logs() if r["mode"] == mode)
            self.assertEqual(verify(log), ref["scores"])
        self.assertEqual(len(report(self.logs())), 3)
        self.assertEqual(self.build.call_count, 3)
        with self.assertRaises(ValueError):
            report([ref])

    def test_bad_config_duplicates_and_collisions_never_send_a_prompt(self):
        for flags in (["--world", "11"], ["--mode", "full"], ["--cases", "H01", "H01"],
                      ["--timeout", 0], ["--trial", -2]):
            self.cli(*self.batch, *flags, expected=2)
        self.cli("run", "--out", self.root, expected=2)
        self.cli(*self.pilot, "--player", "codex_cli", "demo", expected=2)
        (self.root / "H02-question-ask-T1.json").write_text("exists")
        self.cli(*self.batch, expected=2)
        self.build.assert_not_called()

    def test_rehashed_wrong_raw_or_grade_rejected(self):
        self.build.return_value = player("ASK GATE")
        self.cli(*self.batch, "--cases", "H01")
        log, = self.logs()
        self.assertEqual(report([log])[0]["complete_pairs"], 0)
        for field, key, value in (("records", "raw", "PASS"), ("scores", "query_gap", 3)):
            fake = deepcopy(execution.native(log))
            target = fake["records"][0] if field == "records" else fake[field]
            target[key] = value
            del fake["checksum"]
            fake["checksum"] = digest(fake)
            forged = execution.attach(fake, "codex_cli", "demo", None, 1, log["execution"]["turns"], 1800)
            with self.assertRaises(ValueError):
                verify(forged)

    def test_resume_completed_case_only_after_verification(self):
        first, timed_out, second = player("ASK GATE"), player(TimeoutExpired("test", 1)), player("ASK GUARD")
        self.build.side_effect = [first, timed_out, second]
        self.cli(*self.pilot, expected=2)
        timed_out.close.assert_called_once()
        self.assertEqual(len(self.logs()), 1)
        self.assertFalse(list(self.root.glob("*.txt")))
        self.cli(*self.pilot)
        second.reply.assert_called_once_with(Session(CASES["H02"], "00").prompt(), None)
        self.cli(*self.pilot)
        result, = self.root.glob("*.txt")
        self.assertIn("答對 2/2", result.read_text(encoding="utf-8-sig"))
        next(self.root.rglob("*.json")).write_text("{}")
        self.cli(*self.pilot, expected=2)
        self.assertEqual(self.build.call_count, 3)

    def test_multiple_models_and_separate_trials(self):
        self.build.side_effect = [player("ASK GATE") for _ in range(6)]
        self.cli(*self.pilot, "--player", "agy_cli", "fixture")
        self.cli(*self.pilot, "--trial", 2)
        self.assertEqual(len(report(self.logs())), 3)
        self.assertEqual(self.build.call_count, 6)

    def test_tools_block_report_and_resume_and_auth_failure_is_unscored(self):
        self.build.side_effect = [player(RuntimeError("Your access token could not be refreshed")),
                                  player(AdapterResponse("PASS", tool_calls=[{"tool": "search_web"}]))]
        self.assertIn("codex login", self.cli(*self.pilot, expected=2))
        self.assertEqual(self.logs(), [])
        self.cli(*self.pilot, expected=2)
        self.assertEqual(len(self.logs()), 1)
        self.cli("report", self.root, expected=2)
        self.cli(*self.pilot, expected=2)
        self.assertEqual(self.build.call_count, 2)

    def test_auto_detect_only_installed_cli(self):
        with patch.dict("magic_tower_eval.rc7.pilot.PROVIDERS", {"claude_code_cli": Mock()}, clear=True):
            self.build.side_effect = [player("ASK GATE"), player("PASS")]
            self.cli("pilot", "--auto", "--out", self.root)
        self.assertEqual(self.build.call_args.args, ("claude_code_cli", "default"))
        self.assertEqual(len(self.logs()), 2)
