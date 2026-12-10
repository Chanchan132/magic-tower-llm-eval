"""Command-line interface for magic-tower-llm-eval."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .adapters import build_adapter
from .engine import (
    iter_outcomes,
    find_winning_paths,
    first_lost_floor,
    min_winning_changes,
    solvable,
)
from .manual import play_manual
from .registry import default_registry
from .report import build_summary, collect_json_files, format_markdown_report, verify_log_file
from .runner import run_batch

SUITE_ALIASES: dict[str, str] = {
    "blind": "v08_blind",
    "handoff": "v0.8-handoff",
    "handoff-1": "v08_handoff_1",
    "handoff-2": "v08_handoff_2",
}


def _resolve_selector(selector: str | None) -> str | None:
    if not selector:
        return selector
    tokens = [SUITE_ALIASES.get(tok.strip().lower(), tok.strip()) for tok in selector.split(",") if tok.strip()]
    return ",".join(tokens)


def _cmd_list(args: argparse.Namespace) -> int:
    reg = default_registry(args.specs_dir)
    for suite in reg.suites:
        flags: list[str] = [suite.mode]
        if not suite.allow_rewind_after_loss:
            flags.append("no-post-death-rewind")
        if suite.require_status_line:
            flags.append("status-line")
        print(f"[{suite.suite_id}] {suite.title} ({', '.join(flags)})")
        for tower in suite.towers:
            wins = find_winning_paths(tower)
            detail = f"floors={list(tower.floors)}, winning_paths={len(wins)}"
            if tower.seed_path is not None:
                detail += f", seed={''.join(tower.seed_path)}, min_edits={min_winning_changes(tower)}"
            if tower.checkpoint is not None:
                detail += f", checkpoint={''.join(tower.checkpoint)}, checkpoint_solvable={solvable(tower, tower.checkpoint)}"
            print(f"  - {tower.id} ({tower.name}): {detail}")
    return 0


def _cmd_play(args: argparse.Namespace) -> int:
    suite, tower = default_registry(args.specs_dir).get_tower(args.tower)
    if suite.mode == "fog_v011":
        raise SystemExit("Fog suites require the observation-only runner")
    if args.out.suffix.lower() != ".json":
        raise SystemExit("--out must end with .json")
    play_manual(suite, tower, args.model, args.out)
    return 0


def _cmd_solve(args: argparse.Namespace) -> int:
    reg = default_registry(args.specs_dir)
    targets = reg.select_targets(_resolve_selector(args.suite))
    for suite, tower in targets:
        wins = find_winning_paths(tower)
        print(f"=== [{suite.suite_id}] {tower.name} ({tower.id}) ===")
        print(f"Floors: {list(tower.floors)} | Mode: {suite.mode}")
        if tower.seed_path is not None:
            print(
                f"Seed: {''.join(tower.seed_path)} | first_unsolvable_floor={first_lost_floor(tower, tower.seed_path)}"
                f" | min_winning_changes={min_winning_changes(tower)}"
            )
        if tower.checkpoint is not None:
            print(
                f"Checkpoint: {''.join(tower.checkpoint)} | solvable_without_rewind={solvable(tower, tower.checkpoint)}"
                f" | first_unsolvable_floor={first_lost_floor(tower, tower.checkpoint)}"
            )
        preview = wins[:20]
        win_str = ", ".join(f"{''.join(p)}(HP={hp})" for p, hp in preview) if wins else "無"
        if len(wins) > len(preview):
            win_str += f", ... (+{len(wins) - len(preview)} more)"
        print(f"Winning paths ({len(wins)}): {win_str}")
        if args.all_branches:
            for row in iter_outcomes(tower):
                print(
                    f"  {row['path']} -> {row['phase']} ({row['reason']}) @ {row['floor']}F"
                    f" | HP={row['hp']} ATK={row['atk']} KEYS={row['keys']}"
                )
        print()
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    reg = default_registry(args.specs_dir)
    files = collect_json_files([Path(p) for p in args.paths])
    if not files:
        print("No JSON files found.", file=sys.stderr)
        return 1

    failed = 0
    warned = 0
    for path in files:
        vr = verify_log_file(path, reg)
        status = "PASS" if vr.ok else "FAIL"
        print(f"[{status}] v{vr.version:<10} {vr.tower:<4} | {vr.model:<24} | {path.name}")
        for diff in vr.diffs:
            print(f"       DIFF: {diff}")
        for w in vr.warnings:
            warned += 1
            print(f"       NOTE: {w}")
        if not vr.ok:
            failed += 1

    print(f"\nVerified {len(files)} file(s): {len(files) - failed} passed, {failed} failed, {warned} note(s).")
    return 1 if failed else 0


def _cmd_report(args: argparse.Namespace) -> int:
    reg = default_registry(args.specs_dir)
    files = collect_json_files([Path(p) for p in args.paths])
    if not files:
        print("No JSON files found.", file=sys.stderr)
        return 1
    summary = build_summary(files, reg)
    output = (
        json.dumps(summary, ensure_ascii=False, indent=2)
        if args.format == "json"
        else format_markdown_report(summary)
    )
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Report written to {out_path}")
    else:
        print(output)
    return 0


def _load_dotenv() -> None:
    """Load key=value pairs from .env (cwd or repo root) without overriding existing env vars."""
    candidates = [Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"]
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.resolve()
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        for raw_line in resolved.read_text(encoding="utf-8-sig").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip().lstrip("\ufeff")
            val = val.strip().strip('"').strip("'")
            if key and not os.environ.get(key):
                os.environ[key] = val


def _cmd_run(args: argparse.Namespace) -> int:
    _load_dotenv()
    reg = default_registry(args.specs_dir)
    targets = reg.select_targets(_resolve_selector(args.suite))
    adapter = build_adapter(
        provider=args.provider,
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        temperature=args.temperature,
        reasoning_effort=args.reasoning_effort,
        thinking_level=args.thinking_level,
        max_tokens=args.max_tokens,
        seed=args.seed,
        codex_bin=args.codex_bin,
        agy_bin=args.agy_bin,
        timeout=args.timeout,
    )
    out_dir = Path(args.out) if args.out else None
    effort = args.thinking_level or args.reasoning_effort
    auto_label = args.label or (f"{adapter.model_name} ({effort})" if effort else adapter.model_name)
    results = run_batch(
        targets,
        adapter,
        out_dir=out_dir,
        model_label=auto_label,
        repeats=args.repeats,
        order_seed=args.order_seed,
        allow_markdown=not args.strict_format,
        max_turns=args.max_turns,
        max_invalid_retries=args.max_invalid_retries,
    )
    for saved, log_data in results:
        sc = log_data["scores"]
        dest = f" -> {saved}" if saved else ""
        print(
            f"[v{log_data['version']}] {log_data.get('tower_id') or log_data['tower']} | {log_data['model']} | "
            f"final={sc['final']} HP={sc['hp']} path={''.join(log_data['path'])}{dest}"
        )
    return 0


def _cmd_fog_bots(args: argparse.Namespace) -> int:
    """Run observation-only bots against explicitly selected fog fixtures."""
    from .fog_bots import BOT_POLICIES
    from .fog_v011 import MODE, run_fog

    targets = default_registry(args.specs_dir).select_targets(args.suite)
    if not targets or any(suite.mode != MODE for suite, _ in targets):
        raise SystemExit("fog-bots requires an explicit v0.11 fog suite or tower")
    models = BOT_POLICIES if args.bot == "all" else (args.bot,)
    args.out.mkdir(parents=True, exist_ok=False)
    for i, (suite, tower) in enumerate(targets, 1):
        for label in models:
            log = run_fog(suite, tower, task_id="offline-fog", model=label,
                          adapter_kind="bot", choose=BOT_POLICIES[label]().choose)
            path = args.out / f"{i:03d}-{label}.json"
            path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
            sc = log["scores"]
            print(f"{tower.name} | {label}: {sc['outcome']} | HP {sc['final_hp']}"
                  f" | rewinds {sc['backtracks']} | {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="magic-tower-eval",
        description="Magic Tower LLM Eval — deterministic solver, verifier, and multi-provider runner",
    )
    parser.add_argument("--specs-dir", default=None, help="Optional custom specs directory")
    sub = parser.add_subparsers(dest="command", required=True)

    p_play = sub.add_parser("play", help="Play one tower by pasting model replies and save a JSON log")
    p_play.add_argument("--tower", required=True)
    p_play.add_argument("--model", required=True)
    p_play.add_argument("--out", required=True, type=Path)
    p_play.set_defaults(func=_cmd_play)

    p_list = sub.add_parser("list", help="List available benchmark suites and towers")
    p_list.set_defaults(func=_cmd_list)

    p_solve = sub.add_parser("solve", help="Independently solve and enumerate outcomes for suites/towers")
    p_solve.add_argument("--suite", default="all", help="Suite/tower ID, alias (blind, handoff, handoff-1, handoff-2), comma list, or 'all'")
    p_solve.add_argument("--all-branches", action="store_true", help="Print every branch outcome")
    p_solve.set_defaults(func=_cmd_solve)

    p_fog = sub.add_parser("fog-bots", help="Run observation-only v0.11 offline bot policies")
    p_fog.add_argument("--suite", required=True, help="Explicit fog suite or tower ID")
    p_fog.add_argument("--bot", choices=("all", "local-greedy", "cautious", "scout"), default="all")
    p_fog.add_argument("--out", required=True, type=Path, help="New output directory")
    p_fog.set_defaults(func=_cmd_fog_bots)

    p_verify = sub.add_parser("verify", help="Verify saved JSON run logs against the independent Python engine")
    p_verify.add_argument("paths", nargs="+", help="JSON files or directories")
    p_verify.set_defaults(func=_cmd_verify)

    p_report = sub.add_parser("report", help="Generate a Markdown or JSON summary report from run logs")
    p_report.add_argument("paths", nargs="+", help="JSON files or directories")
    p_report.add_argument("--format", choices=("md", "json"), default="md")
    p_report.add_argument("--out", default=None, help="Optional output file path")
    p_report.set_defaults(func=_cmd_report)

    p_run = sub.add_parser("run", help="Run automated multi-turn evaluation against Codex CLI, AGY CLI, APIs, or bots")
    p_run.add_argument(
        "--suite",
        default="all",
        help="Suite/tower ID, alias (blind, handoff, handoff-1, handoff-2), comma list, or 'all'",
    )
    p_run.add_argument(
        "--provider",
        required=True,
        choices=("bot", "codex", "codex_cli", "agy", "agy_cli", "openai", "openrouter", "openai_compat", "gemini", "anthropic"),
    )
    p_run.add_argument("--model", required=True, help="Model name (bot policy, 'default' for Codex/AGY default, or exact model ID)")
    p_run.add_argument("--label", default=None, help="Display label stored in JSON output")
    p_run.add_argument("--base-url", default=None, help="Custom API base URL for openai_compat/anthropic")
    p_run.add_argument("--api-key-env", default=None, help="Environment variable holding the API key")
    p_run.add_argument("--codex-bin", default=None, help="Optional explicit path to codex executable")
    p_run.add_argument("--agy-bin", default=None, help="Optional explicit path to agy executable")
    p_run.add_argument("--timeout", type=int, default=None, help="Per-turn timeout in seconds (default 600 for CLI providers)")
    p_run.add_argument("--temperature", type=float, default=None)
    p_run.add_argument("--reasoning-effort", default=None, help="Codex/OpenAI/OpenRouter reasoning effort")
    p_run.add_argument("--thinking-level", default=None, help="AGY/Gemini thinking level")
    p_run.add_argument("--max-tokens", type=int, default=None)
    p_run.add_argument("--seed", type=int, default=None)
    p_run.add_argument("--repeats", type=int, default=1)
    p_run.add_argument("--order-seed", type=int, help="Shuffle target order reproducibly within each repeat")
    p_run.add_argument("--max-turns", type=int, help="Override the turn budget (32 for legacy towers; allows a full rewind on long towers)")
    p_run.add_argument("--max-invalid-retries", type=int, default=3)
    p_run.add_argument("--strict-format", action="store_true", help="Disable lenient markdown stripping on tokens")
    p_run.add_argument("--out", default=None, help="Directory to save JSON logs")
    p_run.set_defaults(func=_cmd_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
