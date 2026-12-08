"""Model adapters for automated evaluation (OpenAI-compatible, Gemini, Anthropic, and bots)."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from .engine import Session, find_winning_paths, replay, solvable
from .schema import SuiteSpec, TowerSpec


@dataclass
class AdapterResponse:
    text: str
    elapsed_ms: int = 0
    usage: dict[str, Any] = field(default_factory=dict)


class ModelAdapter(ABC):
    provider_name: str
    model_name: str

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        """Reset per-tower conversation state before starting a fresh dialogue."""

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


class AnthropicAdapter(ModelAdapter):
    """Stdlib Anthropic Messages API adapter."""

    provider_name = "anthropic"

    def __init__(
        self,
        model: str,
        *,
        base_url: str = "https://api.anthropic.com/v1/messages",
        api_key_env: str = "ANTHROPIC_API_KEY",
        temperature: float | None = None,
        max_tokens: int = 4096,
        thinking_budget_tokens: int | None = None,
        timeout: int = 180,
    ) -> None:
        self.model_name = model
        self.base_url = base_url
        self.api_key_env = api_key_env
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.thinking_budget_tokens = thinking_budget_tokens
        self.timeout = timeout
        self._messages: list[dict[str, str]] = []

    def start_conversation(self, suite: SuiteSpec, tower: TowerSpec) -> None:
        self._messages = []

    def metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "thinking_budget_tokens": self.thinking_budget_tokens,
        }

    def reply(self, prompt: str, session: Session) -> AdapterResponse:
        api_key = os.environ.get(self.api_key_env, "")
        if not api_key:
            raise RuntimeError(f"Missing API key in environment variable '{self.api_key_env}'.")

        self._messages.append({"role": "user", "content": prompt})
        payload: dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self.max_tokens,
            "messages": self._messages,
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.thinking_budget_tokens is not None:
            payload["thinking"] = {
                "type": "enabled",
                "budget_tokens": self.thinking_budget_tokens,
            }

        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        t0 = time.monotonic()
        data = _post_json(self.base_url, headers, payload, timeout=self.timeout)
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        blocks = data.get("content") or []
        text = "\n".join(
            str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        ).strip()
        self._messages.append({"role": "assistant", "content": text})
        return AdapterResponse(text=text, elapsed_ms=elapsed_ms, usage=dict(data.get("usage") or {}))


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
                    alt = "B" if orig == "A" else "A"
                    prefix = [*curr_path[:idx], alt]
                    wins = find_winning_paths(tower, prefix)
                    if wins:
                        best_path, best_hp = wins[0]
                        single_win = 0
                        if suite.mode == "fixed_failure_rewind" and tower.seed_path is not None:
                            edited = list(tower.seed_path)
                            edited[idx] = alt
                            single_win = 1 if replay(tower, edited).phase == "win" else 0
                        # Prioritize single-step sufficiency, then latest floor, then highest HP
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
                alt = "B" if curr_path[idx] == "A" else "A"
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
            alt = "B" if curr_path[idx] == "A" else "A"
            return AdapterResponse(text=self._with_status(f"R{floor} {alt}", session, "無解"))
        return AdapterResponse(text="END")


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
) -> ModelAdapter:
    p = provider.strip().lower()
    if p == "bot":
        return DeterministicBotAdapter(policy=model)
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
            temperature=temperature,
            max_tokens=max_tokens or 4096,
        )
    raise ValueError(
        f"Unknown provider '{provider}'. Supported: bot, openai, openrouter, openai_compat, gemini, anthropic"
    )
