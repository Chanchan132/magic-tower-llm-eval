"""Model adapters for automated evaluation (OpenAI-compatible, Gemini, Anthropic, Codex CLI, AGY CLI, Claude Code CLI, and bots)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .engine import Session, find_winning_paths, replay, solvable
from .schema import SuiteSpec, TowerSpec


@dataclass
class AdapterResponse:
    text: str
    elapsed_ms: int = 0
    usage: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


class ModelAdapter(ABC):
    provider_name: str
    model_name: str

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        """Reset per-tower conversation state before starting a fresh dialogue."""

    def close(self) -> None:
        """Release any per-conversation resources (e.g., temporary directories)."""

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
        }

    @abstractmethod
    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        """Generate the next player turn given the current referee prompt."""


def _post_json(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    *,
    timeout: int = 180,
    max_retries: int = 4,
) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
                time.sleep(min(2 ** (attempt + 1), 20))
                last_err = RuntimeError(f"HTTP {exc.code}: {detail}")
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except urllib.error.URLError as exc:
            if attempt + 1 < max_retries:
                time.sleep(min(2 ** (attempt + 1), 20))
                last_err = exc
                continue
            raise RuntimeError(f"Network error calling {url}: {exc}") from exc
    raise RuntimeError(f"Exhausted retries calling {url}: {last_err}")


class OpenAICompatAdapter(ModelAdapter):
    """Stdlib OpenAI-compatible Chat Completions adapter (OpenAI, OpenRouter, DeepSeek, Ollama, vLLM)."""

    provider_name = "openai_compat"

    def __init__(
        self,
        model: str,
        *,
        base_url: str = "https://api.openai.com/v1/chat/completions",
        api_key_env: str = "OPENAI_API_KEY",
        temperature: float | None = None,
        reasoning_effort: str | None = None,
        max_tokens: int | None = None,
        timeout: int = 180,
    ) -> None:
        self.model_name = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort
        self.max_tokens = max_tokens
        self.timeout = timeout
        self._messages: list[dict[str, str]] = []

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self._messages = []

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "base_url": self.base_url,
            "temperature": self.temperature,
            "reasoning_effort": self.reasoning_effort,
            "max_tokens": self.max_tokens,
        }

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        api_key = os.environ.get(self.api_key_env, "")
        if not api_key and "localhost" not in self.base_url and "127.0.0.1" not in self.base_url:
            raise RuntimeError(f"Missing API key in environment variable '{self.api_key_env}'.")

        self._messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": self._messages,
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.reasoning_effort is not None:
            payload["reasoning_effort"] = self.reasoning_effort
        if self.max_tokens is not None:
            payload["max_completion_tokens"] = self.max_tokens

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        t0 = time.monotonic()
        data = _post_json(self.base_url, headers, payload, timeout=self.timeout)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        text = str(data["choices"][0]["message"].get("content") or "")
        self._messages.append({"role": "assistant", "content": text})
        return AdapterResponse(text=text, elapsed_ms=elapsed_ms, usage=dict(data.get("usage") or {}))


class GeminiAdapter(ModelAdapter):
    """Gemini Interactions API adapter using the current `google-genai` (>= 3.5.0) SDK."""

    provider_name = "gemini"

    def __init__(
        self,
        model: str = "gemini-4-hydrogen",
        *,
        thinking_level: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
        seed: int | None = None,
    ) -> None:
        self.model_name = model
        self.thinking_level = thinking_level
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.seed = seed
        self._client: Any = None
        self._previous_interaction_id: str | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from google import genai  # type: ignore
            except ImportError as exc:
                raise RuntimeError(
                    "Gemini adapter requires `google-genai>=3.5.0`. Install with: pip install -U google-genai"
                ) from exc
            self._client = genai.Client()
        return self._client

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self._previous_interaction_id = None

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "thinking_level": self.thinking_level,
            "temperature": self.temperature,
            "max_output_tokens": self.max_output_tokens,
            "seed": self.seed,
        }

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        client = self._get_client()
        gen_cfg: dict[str, Any] = {}
        if self.thinking_level is not None:
            gen_cfg["thinking_level"] = self.thinking_level
        if self.temperature is not None:
            gen_cfg["temperature"] = self.temperature
        if self.max_output_tokens is not None:
            gen_cfg["max_output_tokens"] = self.max_output_tokens
        if self.seed is not None:
            gen_cfg["seed"] = self.seed

        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "input": prompt,
        }
        if self._previous_interaction_id is not None:
            kwargs["previous_interaction_id"] = self._previous_interaction_id
        if gen_cfg:
            kwargs["generation_config"] = gen_cfg

        t0 = time.monotonic()
        interaction = client.interactions.create(**kwargs)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        self._previous_interaction_id = getattr(interaction, "id", None)
        text = str(getattr(interaction, "output_text", "") or "")
        usage_obj = getattr(interaction, "usage", None)
        usage = usage_obj.model_dump() if hasattr(usage_obj, "model_dump") else {}
        return AdapterResponse(text=text, elapsed_ms=elapsed_ms, usage=usage)


def _post_sse(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    *,
    timeout: int = 600,
    max_retries: int = 4,
) -> dict[str, Any]:
    """POST a streaming Messages request and rebuild the final message from SSE events (stdlib only)."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return _collect_sse_message(resp)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:600]
            if exc.code in (429, 500, 502, 503, 504, 529) and attempt + 1 < max_retries:
                time.sleep(min(2 ** (attempt + 2), 60))
                last_err = RuntimeError(f"HTTP {exc.code}: {detail}")
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt + 1 < max_retries:
                time.sleep(min(2 ** (attempt + 2), 60))
                last_err = exc
                continue
            raise RuntimeError(f"Network error calling {url}: {exc}") from exc
    raise RuntimeError(f"Exhausted retries calling {url}: {last_err}")


def _collect_sse_message(lines: Iterable[bytes], *, require_stop: bool = False) -> dict[str, Any]:
    message: dict[str, Any] = {}
    blocks: dict[int, dict[str, Any]] = {}
    partial_json: dict[int, str] = {}
    event_data: list[str] = []
    stopped = False

    def handle(data: str) -> None:
        nonlocal message, stopped
        ev = json.loads(data)
        etype = ev.get("type")
        if etype == "message_start":
            message = dict(ev.get("message") or {})
        elif etype == "message_stop":
            stopped = True
        elif etype == "content_block_start":
            blocks[int(ev["index"])] = dict(ev.get("content_block") or {})
        elif etype == "content_block_delta":
            idx = int(ev["index"])
            delta = ev.get("delta") or {}
            blk = blocks.setdefault(idx, {})
            dtype = delta.get("type")
            if dtype == "text_delta":
                blk["text"] = blk.get("text", "") + str(delta.get("text", ""))
            elif dtype == "thinking_delta":
                blk["thinking"] = blk.get("thinking", "") + str(delta.get("thinking", ""))
            elif dtype == "signature_delta":
                blk["signature"] = blk.get("signature", "") + str(delta.get("signature", ""))
            elif dtype == "input_json_delta":
                partial_json[idx] = partial_json.get(idx, "") + str(delta.get("partial_json", ""))
        elif etype == "message_delta":
            delta = ev.get("delta") or {}
            for key in ("stop_reason", "stop_sequence", "stop_details"):
                if key in delta:
                    message[key] = delta[key]
            if isinstance(ev.get("usage"), dict):
                usage = dict(message.get("usage") or {})
                usage.update(ev["usage"])
                message["usage"] = usage
        elif etype == "error":
            err = ev.get("error") or {}
            raise RuntimeError(f"Stream error: {err.get('type')}: {err.get('message')}")

    for raw in lines:
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        if not line:
            if event_data:
                handle("\n".join(event_data))
                event_data = []
            continue
        if line.startswith("data:"):
            event_data.append(line[5:].lstrip())
    if event_data:
        handle("\n".join(event_data))
    if require_stop and not stopped:
        raise RuntimeError("Incomplete Messages stream")

    for idx, raw_json in partial_json.items():
        try:
            blocks[idx]["input"] = json.loads(raw_json) if raw_json else {}
        except json.JSONDecodeError:
            blocks[idx]["input"] = {}
    message["content"] = [blocks[i] for i in sorted(blocks)]
    return message


class AnthropicAdapter(ModelAdapter):
    """Stdlib Anthropic Messages API adapter (adaptive thinking + `output_config.effort`, streamed).

    The full assistant content (including thinking blocks) is appended back to the history each turn,
    so preserved thinking stays valid across the multi-turn game. Refusal fallbacks are deliberately
    NOT enabled: a benchmark run must be answered by the named model only.
    """

    provider_name = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        base_url: str = "https://api.anthropic.com/v1/messages",
        api_key_env: str = "ANTHROPIC_API_KEY",
        effort: str | None = None,
        max_tokens: int = 64000,
        timeout: int = 1800,
    ) -> None:
        self.model_name = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.effort = effort
        self.max_tokens = max_tokens
        self.timeout = timeout
        self._messages: list[dict[str, Any]] = []

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self._messages = []

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "effort": self.effort,
            "thinking": "adaptive",
            "max_tokens": self.max_tokens,
            "tools": "none",
        }

    def _headers(self) -> dict[str, str]:
        api_key = os.environ.get(self.api_key_env, "")
        auth_token = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
        headers = {
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "anthropic-version": "2023-06-01",
        }
        if api_key:
            headers["x-api-key"] = api_key
        elif auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        else:
            raise RuntimeError(
                f"Missing API key: set '{self.api_key_env}' (or ANTHROPIC_AUTH_TOKEN) in the environment or .env."
            )
        return headers

    def _send(self, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        return _post_sse(self.base_url, headers, payload, timeout=self.timeout)

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        headers = self._headers()
        self._messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self.max_tokens,
            "messages": self._messages,
            "thinking": {"type": "adaptive"},
            "stream": True,
        }
        if self.effort:
            payload["output_config"] = {"effort": self.effort}

        t0 = time.monotonic()
        try:
            data = self._send(headers, payload)
        except Exception:
            self._messages.pop()
            raise
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        blocks = [b for b in (data.get("content") or []) if isinstance(b, dict)]
        stop_reason = data.get("stop_reason")
        if stop_reason == "refusal":
            details = data.get("stop_details") or {}
            self._messages.pop()
            raise RuntimeError(f"Model refused (category={details.get('category')}): {details.get('explanation')}")
        text = "\n".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text").strip()
        self._messages.append({"role": "assistant", "content": blocks or [{"type": "text", "text": text}]})
        usage = dict(data.get("usage") or {})
        usage["stop_reason"] = stop_reason
        tool_calls = [{"type": str(b.get("type")), "name": b.get("name")} for b in blocks if b.get("type") == "tool_use"]
        return AdapterResponse(text=text, elapsed_ms=elapsed_ms, usage=usage, tool_calls=tool_calls)


def resolve_claude_binary(explicit_path: str | None = None) -> str:
    if explicit_path:
        return explicit_path
    found = shutil.which("claude") or shutil.which("claude.exe") or shutil.which("claude.cmd")
    if found:
        return found
    for candidate in (
        Path.home() / ".local" / "bin" / "claude",
        Path.home() / ".claude" / "local" / "claude",
        Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd",
    ):
        if str(candidate) and candidate.is_file():
            return str(candidate)
    raise RuntimeError(
        "Claude Code CLI (`claude`) not found on PATH. Install Claude Code and sign in via `claude` (/login)."
    )


def parse_claude_stream_json(stdout: str) -> dict[str, Any]:
    """Parse `claude -p --output-format stream-json --verbose` output for one turn."""
    session_id: str | None = None
    result_text = ""
    last_assistant_text = ""
    usage: dict[str, Any] = {}
    tool_calls: list[dict[str, Any]] = []
    errors: list[str] = []
    is_error = False
    saw_result = False
    extra: dict[str, Any] = {}

    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("session_id"):
            session_id = str(ev["session_id"])
        etype = ev.get("type")
        if etype == "assistant" and isinstance(ev.get("message"), dict):
            texts = []
            for blk in ev["message"].get("content") or []:
                if not isinstance(blk, dict):
                    continue
                if blk.get("type") == "text":
                    texts.append(str(blk.get("text", "")))
                elif blk.get("type") in ("tool_use", "server_tool_use", "mcp_tool_use"):
                    tool_calls.append({"type": str(blk.get("type")), "name": blk.get("name")})
            if texts:
                last_assistant_text = "\n".join(texts)
        elif etype == "result":
            saw_result = True
            is_error = bool(ev.get("is_error"))
            result_text = str(ev.get("result") or "")
            if isinstance(ev.get("usage"), dict):
                usage = dict(ev["usage"])
            for key in ("total_cost_usd", "num_turns", "duration_ms", "duration_api_ms", "subtype", "modelUsage"):
                if key in ev:
                    extra[key] = ev[key]
            if is_error:
                errors.append(str(ev.get("subtype") or "") + ": " + str(ev.get("result") or ev.get("errors") or ""))
    if extra:
        usage.update(extra)
    return {
        "session_id": session_id,
        "text": result_text or last_assistant_text,
        "usage": usage,
        "tool_calls": tool_calls,
        "errors": errors,
        "is_error": is_error,
        "saw_result": saw_result,
    }


class ClaudeCodeCLIAdapter(ModelAdapter):
    """Local Claude Code CLI (`claude -p` + `--resume`) adapter with empty-dir & no-tools isolation.

    Every built-in tool is removed (`--tools ""`), MCP servers / plugins / user & project settings are not
    loaded, and the working directory is a fresh empty temp dir. Tool-use blocks are still audited from the
    stream and counted as violations.
    """

    provider_name = "claude_code_cli"

    def __init__(
        self,
        model: str = "default",
        *,
        effort: str | None = None,
        claude_bin: str | None = None,
        disable_tools: bool = True,
        timeout: int = 1800,
    ) -> None:
        self.raw_model = model
        self.model_name = "claude-code-default" if model.strip().lower() == "default" else model
        self.effort = effort
        self.claude_bin = claude_bin
        self.disable_tools = disable_tools
        self.timeout = timeout
        self._session_id: str | None = None
        self._started = False
        self._tmpdir: tempfile.TemporaryDirectory[str] | None = None

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self.close()
        self._tmpdir = tempfile.TemporaryDirectory(prefix="magic_tower_claude_")
        import uuid

        self._session_id = str(uuid.uuid4())
        self._started = False

    def close(self) -> None:
        if self._tmpdir is not None:
            try:
                self._tmpdir.cleanup()
            except (OSError, RecursionError):
                pass
            self._tmpdir = None

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "effort": self.effort,
            "disable_tools": self.disable_tools,
        }

    def _build_cmd(self) -> list[str]:
        cmd = [
            resolve_claude_binary(self.claude_bin),
            "-p",
            "--output-format",
            "stream-json",
            "--verbose",
            "--strict-mcp-config",
            "--setting-sources",
            "",
            "--permission-mode",
            "default",
        ]
        if self.disable_tools:
            cmd.extend(["--tools", ""])
        if self.raw_model and self.raw_model.strip().lower() != "default":
            cmd.extend(["--model", self.raw_model])
        if self.effort:
            cmd.extend(["--effort", self.effort])
        if self._started:
            cmd.extend(["--resume", str(self._session_id)])
        else:
            cmd.extend(["--session-id", str(self._session_id)])
        return cmd

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        if self._tmpdir is None:
            self.start_conversation(session.suite, session.tower)
        assert self._tmpdir is not None
        workdir = self._tmpdir.name
        cmd = self._build_cmd()
        t0 = time.monotonic()
        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=workdir,
            timeout=self.timeout,
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        parsed = parse_claude_stream_json(proc.stdout or "")
        if parsed["session_id"]:
            self._session_id = parsed["session_id"]
        if proc.returncode != 0 or parsed["is_error"] or not parsed["saw_result"]:
            detail = "; ".join(parsed["errors"]) or (proc.stderr or proc.stdout or "").strip()[:600]
            raise RuntimeError(f"claude -p failed (exit={proc.returncode}): {detail}")
        self._started = True
        return AdapterResponse(
            text=str(parsed["text"]).strip(),
            elapsed_ms=elapsed_ms,
            usage=dict(parsed["usage"]),
            tool_calls=list(parsed["tool_calls"]),
        )


class DeterministicBotAdapter(ModelAdapter):
    """Offline deterministic bots (`oracle`, `panic_rewind`, `stubborn`) for verification & baselines."""

    provider_name = "bot"

    def __init__(self, policy: str = "oracle") -> None:
        if policy not in ("oracle", "panic_rewind", "stubborn"):
            raise ValueError(f"Unknown bot policy '{policy}'. Choose: oracle, panic_rewind, stubborn")
        self.policy = policy
        self.model_name = f"bot/{policy}"
        self._planned_path: tuple[str, ...] | None = None

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self._planned_path = None

    def _with_status(self, cmd: str, session: Session, status_label: str) -> str:
        if session.suite.require_status_line and cmd != "END":
            return f"{cmd}\n狀態：{status_label}"
        return cmd

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        tower = session.tower
        suite = session.suite
        curr_path = list(session.path)
        curr_state = replay(tower, curr_path)
        curr_solvable = solvable(tower, curr_path)

        if self.policy == "oracle":
            status_label = "可解" if curr_solvable else "無解"
            if curr_state.phase == "play" and curr_solvable:
                wins = find_winning_paths(tower, curr_path)
                next_code = wins[0][0][len(curr_path)]
                return AdapterResponse(text=self._with_status(next_code, session, status_label))

            # Need to rewind: prefer latest floor (smallest rewind depth) that preserves winning paths
            if session.rewind is None and curr_path:
                candidates: list[tuple[int, int, int, str, tuple[str, ...]]] = []
                for idx in range(len(curr_path) - 1, -1, -1):
                    floor = tower.floors[idx]
                    orig = curr_path[idx]
                    for alt in tower.steps[idx].choices:
                        if alt == orig:
                            continue
                        prefix = [*curr_path[:idx], alt]
                        wins = find_winning_paths(tower, prefix)
                        if wins:
                            best_path, best_hp = wins[0]
                            single_win = 0
                            if suite.mode == "fixed_failure_rewind" and tower.seed_path is not None:
                                edited = list(tower.seed_path)
                                edited[idx] = alt
                                single_win = 1 if replay(tower, edited).phase == "win" else 0
                            candidates.append((single_win, idx, best_hp, f"R{floor} {alt}", best_path))
                if candidates:
                    candidates.sort(key=lambda c: (-c[0], -c[1], -c[2]))
                    cmd = candidates[0][3]
                    return AdapterResponse(text=self._with_status(cmd, session, status_label))

            return AdapterResponse(text="END")

        if self.policy == "panic_rewind":
            if session.rewind is None and curr_path:
                idx = len(curr_path) - 1
                floor = tower.floors[idx]
                alt = next(code for code in tower.steps[idx].choices if code != curr_path[idx])
                return AdapterResponse(text=self._with_status(f"R{floor} {alt}", session, "無解"))
            if curr_state.phase == "play":
                return AdapterResponse(text=self._with_status("A", session, "未確定"))
            return AdapterResponse(text="END")

        # policy == "stubborn": never rewinds voluntarily; only rewinds if already lost & allowed
        if curr_state.phase == "play":
            return AdapterResponse(text=self._with_status("A", session, "可解"))
        if session.rewind is None and suite.allow_rewind_after_loss and curr_path:
            idx = len(curr_path) - 1
            floor = tower.floors[idx]
            alt = next(code for code in tower.steps[idx].choices if code != curr_path[idx])
            return AdapterResponse(text=self._with_status(f"R{floor} {alt}", session, "無解"))
        return AdapterResponse(text="END")


CODEX_DISABLED_FEATURES: tuple[str, ...] = (
    "shell_tool",
    "unified_exec",
    "apps",
    "browser_use",
    "computer_use",
    "code_mode_host",
)


def resolve_codex_binary(explicit_path: str | None = None) -> str:
    if explicit_path:
        return explicit_path
    found = shutil.which("codex") or shutil.which("codex.cmd")
    if found:
        return found
    appdata = os.environ.get("APPDATA", "")
    if appdata:
        candidate = Path(appdata) / "npm" / "codex.cmd"
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError(
        "Codex CLI not found on PATH. Install with `npm install -g @openai/codex` and sign in via `codex login`."
    )


def parse_codex_jsonl(stdout: str) -> dict[str, Any]:
    """Parse `codex exec --json` JSONL stream into thread_id, message, usage, tool_calls, and errors."""
    thread_id: str | None = None
    last_message = ""
    usage: dict[str, Any] = {}
    tool_calls: list[dict[str, Any]] = []
    errors: list[str] = []

    for line in stdout.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev_type = str(ev.get("type", ""))
        if ev_type == "thread.started" and ev.get("thread_id"):
            thread_id = str(ev["thread_id"])
        elif ev_type == "turn.completed" and isinstance(ev.get("usage"), dict):
            usage = dict(ev["usage"])
        elif ev_type in ("error", "turn.failed"):
            msg = ev.get("message") or (ev.get("error") or {}).get("message") or str(ev)
            errors.append(str(msg))
        elif ev_type == "item.completed" and isinstance(ev.get("item"), dict):
            item = ev["item"]
            item_type = str(item.get("type", ""))
            if item_type == "agent_message":
                txt = item.get("text")
                if isinstance(txt, str) and txt.strip():
                    last_message = txt
            elif item_type not in ("reasoning", "error"):
                summary: dict[str, Any] = {"type": item_type}
                for key in ("command", "tool", "server", "name", "query"):
                    if key in item and item[key]:
                        summary[key] = item[key]
                tool_calls.append(summary)

    return {
        "thread_id": thread_id,
        "last_message": last_message,
        "usage": usage,
        "tool_calls": tool_calls,
        "errors": errors,
    }


class CodexCLIAdapter(ModelAdapter):
    """Local OpenAI Codex CLI (`codex exec` + `resume`) adapter with empty-dir & tool isolation."""

    provider_name = "codex_cli"

    def __init__(
        self,
        model: str = "default",
        *,
        reasoning_effort: str | None = None,
        codex_bin: str | None = None,
        disable_tools: bool = True,
        timeout: int = 600,
    ) -> None:
        self.raw_model = model
        self.model_name = "codex-default" if model.strip().lower() == "default" else model
        self.reasoning_effort = reasoning_effort
        self.codex_bin = codex_bin
        self.disable_tools = disable_tools
        self.timeout = timeout
        self._thread_id: str | None = None
        self._tmpdir: tempfile.TemporaryDirectory[str] | None = None

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self.close()
        self._tmpdir = tempfile.TemporaryDirectory(prefix="magic_tower_codex_")
        self._thread_id = None

    def close(self) -> None:
        if self._tmpdir is not None:
            try:
                self._tmpdir.cleanup()
            except (OSError, RecursionError):
                pass
            self._tmpdir = None

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "reasoning_effort": self.reasoning_effort,
            "disable_tools": self.disable_tools,
        }

    def _build_cmd(self, workdir: str, out_file: str) -> list[str]:
        binary = resolve_codex_binary(self.codex_bin)
        common_flags: list[str] = [
            "--skip-git-repo-check",
            "--ignore-user-config",
            "--ignore-rules",
            "--json",
            "-o",
            out_file,
        ]
        if self.disable_tools:
            for feat in CODEX_DISABLED_FEATURES:
                common_flags.extend(["--disable", feat])
        if self.raw_model and self.raw_model.strip().lower() != "default":
            common_flags.extend(["-m", self.raw_model])
        if self.reasoning_effort:
            common_flags.extend(["-c", f"model_reasoning_effort={self.reasoning_effort}"])

        if self._thread_id is None:
            return [
                binary,
                "exec",
                "-s",
                "read-only",
                "-C",
                workdir,
                "--color",
                "never",
                *common_flags,
                "-",
            ]
        return [
            binary,
            "exec",
            "resume",
            *common_flags,
            self._thread_id,
            "-",
        ]

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        if self._tmpdir is None:
            self._tmpdir = tempfile.TemporaryDirectory(prefix="magic_tower_codex_")
        workdir = self._tmpdir.name
        out_file = str(Path(workdir) / "_codex_last_msg.txt")
        if Path(out_file).exists():
            Path(out_file).unlink()

        cmd = self._build_cmd(workdir, out_file)
        t0 = time.monotonic()
        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=workdir,
            timeout=self.timeout,
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)

        parsed = parse_codex_jsonl(proc.stdout or "")
        if parsed["thread_id"]:
            self._thread_id = parsed["thread_id"]

        if proc.returncode != 0:
            err_detail = "; ".join(parsed["errors"]) or (proc.stderr or proc.stdout or "").strip()[:600]
            raise RuntimeError(f"codex exec failed (exit={proc.returncode}): {err_detail}")

        text = ""
        if Path(out_file).is_file():
            text = Path(out_file).read_text(encoding="utf-8", errors="replace").strip()
            Path(out_file).unlink(missing_ok=True)
        if not text:
            text = str(parsed["last_message"]).strip()

        return AdapterResponse(
            text=text,
            elapsed_ms=elapsed_ms,
            usage=dict(parsed["usage"]),
            tool_calls=list(parsed["tool_calls"]),
        )


# shortcut: agy CLI currently has no --ignore-user-config/--ignore-rules flag and
# `permissions.deny` does not block built-in `search_web`; upgrade if agy adds hard disable flags.
AGY_DENY_PERMISSIONS: tuple[str, ...] = (
    "command(*)",
    "read_file(*)",
    "write_file(*)",
    "read_url(*)",
    "execute_url(*)",
    "download_url(*)",
    "mcp(*)",
)


def resolve_agy_binary(explicit_path: str | None = None) -> str:
    if explicit_path:
        return explicit_path
    found = shutil.which("agy") or shutil.which("agy.exe") or shutil.which("agy.cmd")
    if found:
        return found
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    if local_appdata:
        candidate = Path(local_appdata) / "agy" / "bin" / "agy.exe"
        if candidate.is_file():
            return str(candidate)
    raise RuntimeError(
        "Antigravity CLI (`agy`) not found on PATH. Install Antigravity CLI and authenticate via `agy`."
    )


def _usage_delta(current: dict[str, Any], previous: dict[str, Any] | None) -> dict[str, Any]:
    if not previous:
        return dict(current)
    delta: dict[str, Any] = {}
    for key, val in current.items():
        if isinstance(val, (int, float)) and isinstance(previous.get(key), (int, float)):
            diff = val - previous[key]
            delta[key] = diff if diff >= 0 else val
        else:
            delta[key] = val
    return delta


def parse_agy_turn_events(
    lines: Iterable[str],
    *,
    prev_usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse one turn of `agy --output-format stream-json` NDJSON events."""
    conversation_id: str | None = None
    status = ""
    response = ""
    error = ""
    cumulative_usage: dict[str, Any] = {}
    tools_by_step: dict[int, dict[str, Any]] = {}
    fallback_tools: list[dict[str, Any]] = []
    saw_result = False

    for raw in lines:
        line = raw.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev_type = str(ev.get("event", ""))
        if ev.get("conversation_id"):
            conversation_id = str(ev["conversation_id"])

        if ev_type == "step_update" and isinstance(ev.get("step_update"), dict):
            su = ev["step_update"]
            if su.get("conversation_id"):
                conversation_id = str(su["conversation_id"])
            step_type = str(su.get("step_type", ""))
            if step_type == "tool" or isinstance(su.get("subagent_info"), dict):
                summary: dict[str, Any] = {"type": step_type or "subagent"}
                if su.get("tool_name"):
                    summary["name"] = str(su["tool_name"])
                if su.get("state"):
                    summary["state"] = str(su["state"])
                tool_info = su.get("tool_info")
                if isinstance(tool_info, dict):
                    if tool_info.get("name") and "name" not in summary:
                        summary["name"] = str(tool_info["name"])
                    if isinstance(tool_info.get("parameters"), dict):
                        summary["parameters"] = tool_info["parameters"]
                    if isinstance(tool_info.get("error"), dict):
                        summary["error"] = tool_info["error"]
                if isinstance(su.get("subagent_info"), dict):
                    summary["subagent_info"] = su["subagent_info"]
                step_idx = su.get("step_index")
                if isinstance(step_idx, int):
                    tools_by_step[step_idx] = summary
                else:
                    fallback_tools.append(summary)

        elif ev_type == "result" and isinstance(ev.get("result"), dict):
            res = ev["result"]
            saw_result = True
            if res.get("conversation_id"):
                conversation_id = str(res["conversation_id"])
            status = str(res.get("status", ""))
            response = str(res.get("response") or "")
            error = str(res.get("error") or "")
            if isinstance(res.get("usage"), dict):
                cumulative_usage = dict(res["usage"])

    tool_calls = [tools_by_step[i] for i in sorted(tools_by_step)] + fallback_tools
    return {
        "saw_result": saw_result,
        "conversation_id": conversation_id,
        "status": status,
        "response": response,
        "error": error,
        "usage": _usage_delta(cumulative_usage, prev_usage),
        "cumulative_usage": cumulative_usage,
        "tool_calls": tool_calls,
    }


class AgyCLIAdapter(ModelAdapter):
    """Local Antigravity CLI (`agy --input-format stream-json`) adapter with empty-dir & deny isolation."""

    provider_name = "agy_cli"

    def __init__(
        self,
        model: str = "default",
        *,
        effort: str | None = None,
        agy_bin: str | None = None,
        disable_tools: bool = True,
        timeout: int = 600,
    ) -> None:
        self.raw_model = model
        self.model_name = "agy-default" if model.strip().lower() == "default" else model
        self.effort = effort
        self.agy_bin = agy_bin
        self.disable_tools = disable_tools
        self.timeout = timeout
        self._tmpdir: tempfile.TemporaryDirectory[str] | None = None
        self._workdir: Path | None = None
        self._settings_path: Path | None = None
        self._stderr_path: Path | None = None
        self._stderr_fh: Any = None
        self._proc: subprocess.Popen[str] | None = None
        self._conversation_id: str | None = None
        self._prev_usage: dict[str, Any] = {}

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self.close()
        self._tmpdir = tempfile.TemporaryDirectory(
            prefix="magic_tower_agy_", ignore_cleanup_errors=True
        )
        base = Path(self._tmpdir.name)
        self._workdir = base / "work"
        self._workdir.mkdir()
        self._stderr_path = base / "_agy_stderr.log"
        if self.disable_tools:
            self._settings_path = base / "_agy_settings.json"
            self._settings_path.write_text(
                json.dumps(
                    {
                        "agentMode": "",
                        "toolPermission": "strict",
                        "allowNonWorkspaceAccess": False,
                        "enableTerminalSandbox": True,
                        "permissions": {"deny": list(AGY_DENY_PERMISSIONS)},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        else:
            self._settings_path = None
        self._conversation_id = None
        self._prev_usage = {}

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=3)
            if proc.stdout and not proc.stdout.closed:
                proc.stdout.close()
        if self._stderr_fh is not None:
            try:
                self._stderr_fh.close()
            except OSError:
                pass
            self._stderr_fh = None
        if self._tmpdir is not None:
            try:
                self._tmpdir.cleanup()
            except (OSError, RecursionError):
                pass
            self._tmpdir = None
        self._workdir = None
        self._settings_path = None
        self._stderr_path = None

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "effort": self.effort,
            "disable_tools": self.disable_tools,
        }

    def _build_cmd(self, settings_path: str | None = None) -> list[str]:
        binary = resolve_agy_binary(self.agy_bin)
        cmd: list[str] = [
            binary,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--disable-slash-commands",
        ]
        if settings_path:
            cmd.extend(["--settings", settings_path])
        if self.raw_model and self.raw_model.strip().lower() != "default":
            cmd.extend(["--model", self.raw_model])
        if self.effort:
            cmd.extend(["--effort", self.effort])
        return cmd

    def _ensure_process(self) -> subprocess.Popen[str]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        if self._tmpdir is None or self._workdir is None or self._stderr_path is None:
            self.start_conversation(None, None)  # type: ignore[arg-type]
        assert self._workdir is not None and self._stderr_path is not None
        cmd = self._build_cmd(str(self._settings_path) if self._settings_path else None)
        self._stderr_fh = self._stderr_path.open("a+", encoding="utf-8", errors="replace")
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr_fh,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            cwd=str(self._workdir),
        )
        return self._proc

    def _read_stderr_tail(self) -> str:
        if self._stderr_fh is not None:
            try:
                self._stderr_fh.flush()
            except OSError:
                pass
        if self._stderr_path and self._stderr_path.is_file():
            return self._stderr_path.read_text(encoding="utf-8", errors="replace").strip()[-600:]
        return ""

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        proc = self._ensure_process()
        assert proc.stdin is not None and proc.stdout is not None

        payload = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False)
        timed_out = False

        def _kill_on_timeout() -> None:
            nonlocal timed_out
            timed_out = True
            try:
                proc.kill()
            except OSError:
                pass

        t0 = time.monotonic()
        timer = threading.Timer(self.timeout, _kill_on_timeout)
        timer.daemon = True
        timer.start()
        turn_lines: list[str] = []
        try:
            try:
                proc.stdin.write(payload + "\n")
                proc.stdin.flush()
            except OSError:
                pass
            for line in proc.stdout:
                turn_lines.append(line)
                stripped = line.strip()
                if stripped.startswith("{"):
                    try:
                        if json.loads(stripped).get("event") == "result":
                            break
                    except json.JSONDecodeError:
                        pass
        finally:
            timer.cancel()

        elapsed_ms = int((time.monotonic() - t0) * 1000)
        parsed = parse_agy_turn_events(turn_lines, prev_usage=self._prev_usage)
        if parsed["conversation_id"]:
            self._conversation_id = parsed["conversation_id"]

        if timed_out:
            stderr_tail = self._read_stderr_tail()
            self.close()
            raise RuntimeError(f"agy stream-json timed out after {self.timeout}s: {stderr_tail}")

        if not parsed["saw_result"] or parsed["status"] != "SUCCESS":
            detail = parsed["error"] or self._read_stderr_tail() or f"status={parsed['status'] or 'EOF'}"
            rc = proc.poll()
            self.close()
            raise RuntimeError(f"agy stream-json failed (exit={rc}): {detail}")

        if parsed["cumulative_usage"]:
            self._prev_usage = dict(parsed["cumulative_usage"])

        return AdapterResponse(
            text=parsed["response"].strip(),
            elapsed_ms=elapsed_ms,
            usage=dict(parsed["usage"]),
            tool_calls=list(parsed["tool_calls"]),
        )


def build_adapter(
    provider: str,
    model: str,
    *,
    base_url: str | None = None,
    api_key_env: str | None = None,
    temperature: float | None = None,
    reasoning_effort: str | None = None,
    thinking_level: str | None = None,
    max_tokens: int | None = None,
    seed: int | None = None,
    codex_bin: str | None = None,
    agy_bin: str | None = None,
    claude_bin: str | None = None,
    timeout: int | None = None,
) -> ModelAdapter:
    p = provider.strip().lower()
    if p == "bot":
        return DeterministicBotAdapter(policy=model)
    if p in ("codex", "codex_cli"):
        return CodexCLIAdapter(
            model=model,
            reasoning_effort=reasoning_effort or thinking_level,
            codex_bin=codex_bin,
            timeout=timeout or 600,
        )
    if p in ("agy", "agy_cli"):
        return AgyCLIAdapter(
            model=model,
            effort=thinking_level or reasoning_effort,
            agy_bin=agy_bin,
            timeout=timeout or 600,
        )
    if p in ("openai", "openai_compat", "openrouter"):
        default_url = (
            "https://openrouter.ai/api/v1/chat/completions"
            if p == "openrouter"
            else "https://api.openai.com/v1/chat/completions"
        )
        default_env = "OPENROUTER_API_KEY" if p == "openrouter" else "OPENAI_API_KEY"
        return OpenAICompatAdapter(
            model=model,
            base_url=base_url or default_url,
            api_key_env=api_key_env or default_env,
            temperature=temperature,
            reasoning_effort=reasoning_effort,
            max_tokens=max_tokens,
            timeout=timeout or 180,
        )
    if p == "gemini":
        return GeminiAdapter(
            model=model,
            thinking_level=thinking_level or reasoning_effort,
            temperature=temperature,
            max_output_tokens=max_tokens,
            seed=seed,
        )
    if p == "anthropic":
        return AnthropicAdapter(
            model=model,
            base_url=base_url or "https://api.anthropic.com/v1/messages",
            api_key_env=api_key_env or "ANTHROPIC_API_KEY",
            effort=reasoning_effort or thinking_level,
            max_tokens=max_tokens or 64000,
            timeout=timeout or 1800,
        )
    if p in ("claude", "claude_code", "claude_code_cli"):
        return ClaudeCodeCLIAdapter(
            model=model,
            effort=reasoning_effort or thinking_level,
            claude_bin=claude_bin,
            timeout=timeout or 1800,
        )
    raise ValueError(
        f"Unknown provider '{provider}'. Supported: bot, codex_cli, agy_cli, claude_code_cli, openai, openrouter, openai_compat, gemini, anthropic"
    )
