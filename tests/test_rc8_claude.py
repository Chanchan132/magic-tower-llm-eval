"""Offline Anthropic Messages fixtures. No external service or API key is used."""
from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from magic_tower_eval.rc8.cli import start
from magic_tower_eval.rc8.cases import CASES
from magic_tower_eval.rc8.study import reference, verify
from magic_tower_eval.rc8.pilot import load_bundle
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval import records, execution
from scripts.build_rc8_pilot import build


KEY = "offline-placeholder-never-log-this"
MODEL = "claude-test-model"
SECRET = "signed-block-not-in-log"


def response(content, status=200):
    stream = BytesIO(content)
    stream.status = status
    return stream


def events(action="KEEP", *, stop="end_turn", complete=True):
    items = [
        dict(type="message_start", message=dict(role="assistant", usage={"input_tokens": 17})),
        dict(type="content_block_start", index=0, content_block=dict(type="thinking", thinking=SECRET)),
        dict(type="content_block_delta", index=0, delta=dict(type="signature_delta", signature="signed")),
        dict(type="content_block_start", index=1, content_block=dict(type="text", text="")),
        dict(type="content_block_delta", index=1, delta=dict(type="text_delta", text=action)),
        dict(type="message_delta", delta=dict(stop_reason=stop), usage={"output_tokens": 23}),
    ]
    if complete:
        items.append(dict(type="message_stop"))
    return response(b"".join(b"data: " + json.dumps(item).encode() + b"\n\n" for item in items))


class DirectTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)/"test"
        self.net = self.enterContext(patch("http.client.HTTPSConnection"))
        self.enterContext(patch.dict(os.environ, {"ANTHROPIC_API_KEY": KEY,
                                                 "ANTHROPIC_AUTH_TOKEN": "unused"}, clear=True))
        self.pilot = ["pilot", "--player", "anthropic", MODEL, "--out", str(self.out)]
        self.conn = self.net.return_value

    def cli(self, *args, rc=0):
        buf = StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            ret = start(list(args))
        self.assertEqual(ret, rc, buf.getvalue()[-600:])
        self.assertNotIn(KEY, buf.getvalue())
        self.assertNotIn(SECRET, buf.getvalue())
        return buf.getvalue()

    def test_direct_api_all_cases_identity_and_usage(self):
        refs = {case: reference(case)["records"] for case in CASES}
        self.conn.getresponse.side_effect = [events(r["raw"]) for turns in refs.values() for r in turns]
        self.cli(*self.pilot, "--effort", "high")
        calls = iter(self.conn.request.call_args_list)
        for turns in refs.values():
            for i, turn in enumerate(turns):
                method, url, raw, headers = next(calls).args
                self.assertEqual((method, url, headers["x-api-key"]), ("POST", "/v1/messages", KEY))
                self.assertNotIn("Authorization", headers)
                payload = json.loads(raw)
                self.assertEqual((payload["model"], payload["max_tokens"]), (MODEL, 8192))
                self.assertEqual(payload["thinking"], {"type": "adaptive"})
                self.assertEqual(payload["output_config"], {"effort": "high"})
                self.assertNotIn("tools", payload)
                self.assertNotIn(KEY.encode(), raw)
                history = payload["messages"]
                self.assertEqual(len(history), i*2 + 1)
                self.assertEqual(digest(history[-1]["content"]), turn["prompt_hash"])
                if i:
                    self.assertEqual(history[-2]["content"][0]["signature"], "signed")
        self.assertIsNone(next(calls, None))
        self.assertTrue(all(call.args == ("api.anthropic.com",) for call in self.net.call_args_list))
        file, = self.out.glob("*.zip")
        with ZipFile(file) as z:
            rows = json.loads(z.read("summary.json"))
            for path in z.namelist():
                self.assertNotIn(KEY.encode(), z.read(path))
                self.assertNotIn(SECRET.encode(), z.read(path))
        for row in rows:
            count = sum(len(refs[r["case"]]) for r in row["cases"])
            self.assertEqual(row["usage"], {"input_tokens": 17*count, "output_tokens": 23*count})
            self.assertEqual((row["provider"], row["max_tokens"]), ("anthropic", 8192))
        logs = load_bundle(file)
        self.assertEqual(len(list(records.normalize_all(logs))), 5)
        self.assertEqual(len(json.loads(self.cli("verify", str(file)))), 5)
        self.assertNotIn("anthropic", execution.CONTROLS)
        self.net.reset_mock()
        self.assertIn("saved=5", self.cli(*self.pilot, "--effort", "high"))
        self.net.assert_not_called()
        self.assertIn("pending=5", self.cli(*self.pilot, "--effort", "high", "--max-tokens", "4096", "--dry-run"))
        logs[0]["execution"]["max_tokens"] = 1
        with self.assertRaises(ValueError):
            verify(logs[0])

    def test_no_request_on_dry_run_missing_key_or_invalid_settings(self):
        os.environ.pop("ANTHROPIC_API_KEY")
        self.cli(*self.pilot, "--dry-run")
        self.assertIn("ANTHROPIC_API_KEY", self.cli(*self.pilot, rc=2))
        self.cli(*self.pilot, "--max-tokens", "0", "--dry-run", rc=2)
        self.cli(*self.pilot, "--effort", "invalid", "--dry-run", rc=2)
        self.cli("pilot", "--player", "anthropic", "default", "--dry-run", rc=2)
        self.cli("pilot", "--player", "anthropic", KEY, "--dry-run", rc=2)
        self.assertFalse(self.out.exists())
        self.net.assert_not_called()

    def test_wizard_previews_no_charge_and_refuses_plain_password_fallback(self):
        os.environ.pop("ANTHROPIC_API_KEY")
        models = json.dumps({"data": [{"id": MODEL}]}).encode()
        self.conn.getresponse.side_effect = [response(models), response(models),
                                             *[events(a) for a in ("KEEP","B","A","A")]]
        def wizard(answer):
            answers = ["1", "", "", "", answer]
            with patch("magic_tower_eval.rc8.claude.getpass", return_value=KEY), \
                    patch("builtins.input", side_effect=answers):
                self.cli("claude", "--out", str(self.out))
        wizard("")
        self.assertFalse(self.out.exists())
        self.assertEqual(self.conn.request.call_count, 1)
        self.assertEqual(self.conn.request.call_args.args[0], "GET")
        wizard("RUN")
        self.assertEqual(self.conn.request.call_count, 6)
        payload = json.loads(self.conn.request.call_args.args[2])
        self.assertNotIn("thinking", payload)
        self.assertNotIn("output_config", payload)
        self.net.reset_mock()
        self.assertIn("pending=4 saved=1", self.cli(*self.pilot, "--dry-run"))
        self.net.assert_not_called()
        from getpass import GetPassWarning
        with patch("magic_tower_eval.rc8.claude.getpass", side_effect=GetPassWarning):
            self.assertIn("隱藏", self.cli("claude", rc=2))
        self.net.assert_not_called()

    def test_http_failure_no_leaks_redirects_or_automatic_retries(self):
        bad = [response(KEY.encode(), i) for i in (301, 401, 429, 529)]
        bad += [events(complete=False), events(stop="refusal"), events(stop="max_tokens"),
                response(b'data: {"type":"error","error":{"message":"' + KEY.encode() + b'"}}\n\n'),
                events(action=KEY), TimeoutError(KEY)]
        self.conn.getresponse.side_effect = bad
        for i in range(len(bad)):
            self.cli(*self.pilot, "--cases", "Y04", rc=2)
            self.assertEqual(self.conn.request.call_count, i+1)
            self.assertFalse(list(self.out.rglob("*.json")))
            self.assertFalse(list(self.out.rglob("*.zip")))

    def test_run_play_and_limit_isolated_on_resume(self):
        self.conn.getresponse.side_effect = [events(a) for a in ("KEEP","B","A","A")*2]
        opts = ["--provider", "anthropic", "--model", MODEL, "--effort", "adaptive"]
        cmd = ["run", "--cases", "Y04", "--out", str(self.out), *opts]
        self.cli(*cmd, "--max-tokens", "4096")
        self.assertIn("does not match", self.cli(*cmd, "--resume", rc=2))
        payload = json.loads(self.conn.request.call_args.args[2])
        self.assertNotIn("output_config", payload)
        self.assertEqual(payload["thinking"], {"type": "adaptive"})
        self.assertEqual(payload["max_tokens"], 4096)
        self.cli("play", "Y04", "--out", str(self.out/"single.json"), *opts)
        rows = json.loads(self.cli("report", str(self.out)))
        self.assertEqual({r["max_tokens"] for r in rows}, {4096, 8192})

    def test_claude_package_is_allowlisted(self):
        zip_path = self.out/"test.zip"
        build(zip_path, claude_api=True)
        with ZipFile(zip_path) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(set(z.namelist()), {"RC8-Claude-API/"+n for n in
                ("README.txt", "LICENSE", "Run-RC8.cmd", "Run-RC8.command", "RC8.pyz")})
            with ZipFile(BytesIO(z.read("RC8-Claude-API/RC8.pyz"))) as app:
                self.assertIn("magic_tower_eval/rc8/claude.py",app.namelist())
                self.assertTrue(all(n.endswith(".py") and KEY.encode() not in app.read(n) for n in app.namelist()))
