"""Automated multi-turn benchmark runner."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any, Sequence

from .adapters import ModelAdapter
from .engine import Session, retry_message
from .schema import SuiteSpec, TowerSpec


def _slugify(value: str) -> str:
    return re.sub(r"[^\w\-]+", "_", value, flags=re.UNICODE).strip("_") or "model"


def run_single(
    suite: SuiteSpec,
    tower: TowerSpec,
    adapter: ModelAdapter,
    *,
    model_label: str | None = None,
    allow_markdown: bool = True,
    max_turns: int | None = None,
    max_invalid_retries: int = 3,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one fresh multi-turn dialogue for `(suite, tower)` and return serialized log dict."""
    if suite.mode == "fog_v011":
        raise ValueError("Fog suites require the observation-only runner")
    label = model_label or adapter.model_name
    meta = dict(adapter.metadata())
    if extra_metadata:
        meta.update(extra_metadata)

    if max_turns is None:
        max_turns = max(32, 2 * len(tower.steps) + max_invalid_retries) if tower.use_hp_thresholds else 32

    session = Session(
        suite,
        tower,
        label,
        allow_markdown=allow_markdown,
        metadata=meta,
    )
    adapter.start_conversation(suite, tower)

    next_prompt = session.current_prompt()
    consecutive_invalid = 0
    turns = 0
    total_tool_calls = 0

    try:
        while not session.closed and turns < max_turns:
            turns += 1
            resp = adapter.reply(next_prompt, session)
            extra: dict[str, Any] = {"elapsed_ms": resp.elapsed_ms}
            if resp.usage:
                extra["usage"] = resp.usage
            if resp.tool_calls:
                extra["tool_calls"] = resp.tool_calls
                total_tool_calls += len(resp.tool_calls)

            accepted, result_text = session.submit(resp.text, extra=extra)
            if accepted:
                consecutive_invalid = 0
                next_prompt = result_text
            else:
                consecutive_invalid += 1
                if consecutive_invalid > max_invalid_retries:
                    break
                next_prompt = retry_message(result_text)
    finally:
        adapter.close()

    if total_tool_calls > 0 or adapter.provider_name in ("codex_cli", "agy_cli", "claude_code_cli"):
        session.metadata["tool_violations"] = total_tool_calls

    return session.to_dict()


def run_batch(
    targets: Sequence[tuple[SuiteSpec, TowerSpec]],
    adapter: ModelAdapter,
    *,
    out_dir: Path | None = None,
    model_label: str | None = None,
    repeats: int = 1,
    order_seed: int | None = None,
    allow_markdown: bool = True,
    max_turns: int | None = None,
    max_invalid_retries: int = 3,
) -> list[tuple[Path | None, dict[str, Any]]]:
    """Execute a batch of `(suite, tower)` runs and optionally write JSON logs to `out_dir`."""
    outputs: list[tuple[Path | None, dict[str, Any]]] = []
    rng = random.Random(order_seed) if order_seed is not None else None
    for rep in range(1, repeats + 1):
        ordered = list(targets)
        if rng is not None:
            rng.shuffle(ordered)
        for position, (suite, tower) in enumerate(ordered, 1):
            extra_meta = {"repeat": rep} if repeats > 1 else {}
            if rng is not None:
                extra_meta.update(order_seed=order_seed, position=position)
            log_data = run_single(
                suite,
                tower,
                adapter,
                model_label=model_label,
                allow_markdown=allow_markdown,
                max_turns=max_turns,
                max_invalid_retries=max_invalid_retries,
                extra_metadata=extra_meta,
            )
            saved_path: Path | None = None
            if out_dir is not None:
                sub = out_dir / suite.suite_id
                sub.mkdir(parents=True, exist_ok=True)
                ts = str(log_data["started"])[:19].replace(":", "-")
                ver_tag = suite.version.replace(".", "").replace("-", "")
                rep_suffix = f"_r{rep}" if repeats > 1 else ""
                shared_name = sum(1 for t in suite.towers if t.name == tower.name) > 1
                tower_tag = tower.id if shared_name else tower.name
                fname = f"{tower_tag}_v{ver_tag}_{_slugify(log_data['model'])}_{ts}{rep_suffix}.json"
                saved_path = sub / fname
                saved_path.write_text(
                    json.dumps(log_data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            outputs.append((saved_path, log_data))
    return outputs
