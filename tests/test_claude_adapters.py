import json
import unittest

from magic_tower_eval.adapters import (
    AnthropicAdapter,
    ClaudeCodeCLIAdapter,
    _collect_sse_message,
    build_adapter,
    parse_claude_stream_json,
)


def _sse(events):
    out = []
    for ev in events:
        out += [f"event: {ev['type']}\n".encode(), f"data: {json.dumps(ev, ensure_ascii=False)}\n".encode(), b"\n"]
    return out


class ClaudeAdapterTests(unittest.TestCase):
    def test_sse_rebuilds_thinking_and_text_blocks(self):
        msg = _collect_sse_message(
            _sse(
                [
                    {"type": "message_start", "message": {"role": "assistant", "content": [], "usage": {"input_tokens": 7}}},
                    {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}},
                    {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "sig"}},
                    {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}},
                    {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "C\n狀態"}},
                    {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "：可解"}},
                    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {"output_tokens": 9}},
                ]
            )
        )
        self.assertEqual(msg["stop_reason"], "end_turn")
        self.assertEqual(msg["content"][0], {"type": "thinking", "thinking": "", "signature": "sig"})
        self.assertEqual(msg["content"][1]["text"], "C\n狀態：可解")
        self.assertEqual(msg["usage"], {"input_tokens": 7, "output_tokens": 9})

    def test_stream_json_parse_counts_tool_use(self):
        lines = [
            {"type": "system", "subtype": "init", "session_id": "s1", "tools": []},
            {"type": "assistant", "session_id": "s1", "message": {"content": [{"type": "tool_use", "name": "Bash"}]}},
            {"type": "result", "subtype": "success", "is_error": False, "result": "B", "usage": {"output_tokens": 2}},
        ]
        parsed = parse_claude_stream_json("\n".join(json.dumps(x) for x in lines))
        self.assertEqual(parsed["session_id"], "s1")
        self.assertEqual(parsed["text"], "B")
        self.assertEqual(parsed["tool_calls"], [{"type": "tool_use", "name": "Bash"}])

    def test_build_adapters_pass_effort(self):
        api = build_adapter("anthropic", "claude-opus-5-5", reasoning_effort="xhigh")
        self.assertIsInstance(api, AnthropicAdapter)
        self.assertEqual(api.metadata()["effort"], "xhigh")
        cli = build_adapter("claude_code_cli", "claude-sonnet-5-5", reasoning_effort="max", claude_bin="claude")
        self.assertIsInstance(cli, ClaudeCodeCLIAdapter)
        cli._session_id = "abc"
        cmd = cli._build_cmd()
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertEqual(cmd[cmd.index("--effort") + 1], "max")
        self.assertIn("--session-id", cmd)
        cli._started = True
        self.assertIn("--resume", cli._build_cmd())


if __name__ == "__main__":
    unittest.main()
