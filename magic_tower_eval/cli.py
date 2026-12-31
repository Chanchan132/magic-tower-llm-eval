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
from .report import build_summary, format_markdown_report, verify_log_data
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
    from .records import (
        INPUT_ERRORS, input_pairs, normalize_all, read_input, source_index, validate_inputs, version_id,
    )

    try:
        validate_inputs(args)
        if args.published:
            from . import release
            entries = list(release.published(Path.cwd()))
            print(release.summary(entries))
            print(f"Verified {len(entries)} RC records.")
            return 0
    except INPUT_ERRORS as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1
    rc_batches = []
    failed = warned = passed = 0
    registry = None
    for path in args.paths:
        try:
            files = list(input_pairs(path))
        except INPUT_ERRORS as exc:
            print(f"[FAIL] {path}: {exc}", file=sys.stderr)
            failed += 1
            continue
        for file, meta in files:
            try:
                logs = read_input(file, meta)
                if version_id(logs[0]):
                    # Keep related self and handoff logs together, in either order.
                    rc_batches.append((file, logs))
                    continue
                if registry is None:
                    registry = default_registry(args.specs_dir)
                vr = verify_log_data(file, registry, logs[0])
            except INPUT_ERRORS as exc:
                print(f"[FAIL] {file}: {type(exc).__name__}: {exc}", file=sys.stderr)
                failed += 1
                continue
            status = "PASS" if vr.ok else "FAIL"
            print(f"[{status}] v{vr.version:<10} {vr.tower:<4} | {vr.model:<24} | {file.name}")
            for diff in vr.diffs:
                print(f"       DIFF: {diff}")
            for w in vr.warnings:
                warned += 1
                print(f"       NOTE: {w}")
            passed += int(vr.ok)
            failed += int(not vr.ok)

    rc_files = 0
    if rc_batches:
        sources = source_index(row for _, logs in rc_batches for row in logs)
        checked = 0
        for file, logs in rc_batches:
            try:
                checked += sum(1 for _ in normalize_all(logs, sources))
                rc_files += 1
            except INPUT_ERRORS as exc:
                print(f"[FAIL] {file}: {type(exc).__name__}: {exc}", file=sys.stderr)
                failed += 1
        if checked:
            unit = "record" if checked == 1 else "records"
            print(f"Verified {checked} RC {unit}.")
    if passed or failed:
        total_passed = passed + rc_files
        print(f"\nVerified {total_passed + failed} input(s): {total_passed} passed, "
              f"{failed} failed, {warned} note(s).")
    return 1 if failed else 0


def _cmd_report(args: argparse.Namespace) -> int:
    from .records import INPUT_ERRORS, input_pairs

    try:
        files = [file for path in args.paths for file, _ in input_pairs(path)]
        if args.out and args.out.exists() and any(args.out.samefile(f) for f in files):
            raise ValueError(f"Output would overwrite an input log: {args.out}")
        summary = build_summary(files, default_registry(args.specs_dir))
        output = (
            json.dumps(summary, ensure_ascii=False, indent=2)
            if args.format == "json"
            else format_markdown_report(summary)
        )
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(output, encoding="utf-8")
            print(f"Report written to {args.out}")
        else:
            print(output)
    except INPUT_ERRORS as exc:
        print(f"report: {exc}", file=sys.stderr)
        return 1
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
        claude_bin=args.claude_bin,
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


def _cmd_fog_run(args: argparse.Namespace) -> int:
    """Run v0.11 fog towers through a model adapter (one isolated multi-turn dialogue per tower)."""
    from .fog_v011 import MODE, run_fog

    _load_dotenv()
    reg = default_registry(args.specs_dir)
    targets = [(s, t) for s, t in reg.select_targets(_resolve_selector(args.suite)) if s.mode == MODE]
    if not targets:
        raise SystemExit("fog-run requires an explicit v0.11 fog suite or tower (use --specs-dir for fixtures)")
    adapter = build_adapter(
        provider=args.provider,
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        reasoning_effort=args.reasoning_effort,
        thinking_level=args.thinking_level,
        max_tokens=args.max_tokens,
        codex_bin=args.codex_bin,
        agy_bin=args.agy_bin,
        claude_bin=args.claude_bin,
        timeout=args.timeout,
    )
    effort = args.thinking_level or args.reasoning_effort
    label = args.label or (f"{adapter.model_name} ({effort})" if effort else adapter.model_name)
    slug = args.slug or adapter.model_name.replace(".", "_").replace("/", "_")
    args.out.mkdir(parents=True, exist_ok=True)
    for suite, tower in targets:
        out_file = args.out / f"{slug}-{tower.id}.json"
        if out_file.is_file():
            print(f"[{tower.id}] SKIP (already exists: {out_file.name})", flush=True)
            continue
        adapter.start_conversation(suite, tower)
        turn_stats: list[dict] = []

        def choose(messages: list[dict[str, str]], _stats: list[dict] = turn_stats, _tower=tower) -> str:
            # Stateful adapters keep the dialogue: send system + first observation once, then only the new observation.
            if not _stats:
                prompt = messages[0]["content"] + "\n\n" + messages[-1]["content"]
            else:
                prompt = messages[-1]["content"]
            resp = adapter.reply(prompt, None)  # type: ignore[arg-type]
            _stats.append({
                "turn": len(_stats) + 1,
                "first_line": resp.text.splitlines()[0].strip() if resp.text.strip() else "",
                "elapsed_ms": resp.elapsed_ms,
                "usage": resp.usage,
                "tool_calls": resp.tool_calls,
            })
            print(f"[{_tower.id}] turn {len(_stats)}: {_stats[-1]['first_line']!r} ({resp.elapsed_ms}ms)", flush=True)
            return resp.text

        try:
            log = run_fog(suite, tower, task_id=args.task_id, model=label, choose=choose, adapter_kind="llm")
        finally:
            adapter.close()
        out_file.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        telem = {
            "provider": adapter.provider_name,
            "model": label,
            "tower_id": tower.id,
            "tool_violations": sum(len(t["tool_calls"]) for t in turn_stats),
            "turns": turn_stats,
        }
        (args.out / f"telemetry-{slug}-{tower.id}.json").write_text(
            json.dumps(telem, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        sc = log["scores"]
        print(
            f"[{tower.id}] DONE outcome={sc['outcome']} hp={sc['final_hp']} backtracks={sc['backtracks']} "
            f"turns={sc['accepted_turns']} invalid={sc['invalid_inputs']} tools={telem['tool_violations']}",
            flush=True,
        )
    return 0


def _cmd_bell_p2(args: argparse.Namespace) -> int:
    """Run or audit Bell Tower P2 (bell-pair-p2) using the v0.11 observation contract."""
    from .bell_p2 import (
        analyze_bell_p2_log,
        load_spec,
        run_bell_p2_with_adapter,
    )

    spec = load_spec(args.spec)
    if args.audit:
        files = collect_json_files([Path(p) for p in args.audit])
        reports = [analyze_bell_p2_log(json.loads(p.read_text(encoding="utf-8")), spec) for p in files]
        print(json.dumps(reports, ensure_ascii=False, indent=2))
        return 0

    if not args.provider or not args.model or not args.out:
        raise SystemExit("bell-p2 requires --provider, --model, and --out (or --audit <paths>)")

    _load_dotenv()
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
        claude_bin=args.claude_bin,
        timeout=args.timeout,
    )
    effort = args.thinking_level or args.reasoning_effort
    label = args.label or (f"{adapter.model_name} ({effort})" if effort else adapter.model_name)
    slug = args.slug or adapter.model_name.replace(".", "_").replace("/", "_")

    profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
    modes = [m.strip().lower() for m in args.modes.split(",") if m.strip()]
    for m in modes:
        if m not in ("handoff", "blind"):
            raise SystemExit(f"Unsupported mode: {m!r}. Choose handoff, blind")

    logs_dir = args.out / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    replays_path = args.out / f"bell-pair-replays-{slug}.json"
    telemetry_path = args.out / f"telemetry-{slug}.json"

    replays_bundle: dict[str, dict] = {}
    telemetry_rows: list[dict] = []

    for mode in modes:
        handoff = mode == "handoff"
        for profile in profiles:
            key = f"{slug}-{mode}-{profile}"
            out_file = logs_dir / f"{key}.json"
            if out_file.is_file():
                existing = json.loads(out_file.read_text(encoding="utf-8"))
                replays_bundle[key] = existing["bell_pair_log"]
                print(f"[{key}] SKIP (already exists: {out_file.name})", flush=True)
                continue

            def _log_turn(stat: dict, k: str = key) -> None:
                print(
                    f"[{k}] turn {stat['turn']}: {stat['first_line']!r} "
                    f"({stat['elapsed_ms']}ms, tools={len(stat['tool_calls'])})",
                    flush=True,
                )

            log, telem = run_bell_p2_with_adapter(
                spec,
                profile,
                handoff=handoff,
                adapter=adapter,
                model_label=label,
                on_turn=_log_turn,
            )
            out_file.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            replays_bundle[key] = log["bell_pair_log"]
            telemetry_rows.append({"key": key, **telem})
            replays_path.write_text(
                json.dumps({"replays": replays_bundle}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            telemetry_path.write_text(
                json.dumps({"model": label, "runs": telemetry_rows}, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            sc = log["scores"]
            print(
                f"[{key}] DONE outcome={sc['outcome']} hp={sc['final_hp']} bell={sc['final_bell']} "
                f"backtracks={sc['backtracks']} turns={sc['accepted_turns']} "
                f"invalid={sc['invalid_inputs']} tools={telem['tool_violations']} "
                f"({telem['total_elapsed_ms']}ms)",
                flush=True,
            )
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

    p_fogrun = sub.add_parser("fog-run", help="Run v0.11 fog towers through a model adapter")
    p_fogrun.add_argument("--suite", required=True, help="Fog suite/tower ID or comma list")
    p_fogrun.add_argument(
        "--provider",
        required=True,
        choices=("codex", "codex_cli", "agy", "agy_cli", "claude", "claude_code", "claude_code_cli", "openai", "openrouter", "openai_compat", "gemini", "anthropic"),
    )
    p_fogrun.add_argument("--model", required=True)
    p_fogrun.add_argument("--label", default=None)
    p_fogrun.add_argument("--slug", default=None)
    p_fogrun.add_argument("--task-id", default="v011-paired-blind", help="Opaque public task label stored in the log")
    p_fogrun.add_argument("--base-url", default=None)
    p_fogrun.add_argument("--api-key-env", default=None)
    p_fogrun.add_argument("--codex-bin", default=None)
    p_fogrun.add_argument("--agy-bin", default=None)
    p_fogrun.add_argument("--claude-bin", default=None)
    p_fogrun.add_argument("--timeout", type=int, default=None)
    p_fogrun.add_argument("--reasoning-effort", default=None)
    p_fogrun.add_argument("--thinking-level", default=None)
    p_fogrun.add_argument("--max-tokens", type=int, default=None)
    p_fogrun.add_argument("--out", type=Path, required=True)
    p_fogrun.set_defaults(func=_cmd_fog_run)

    from .bell13.cli import register as register_bell13
    register_bell13(sub)
    register_bell13(sub, timing=True)
    from .rage14.cli import register as register_rage14
    register_rage14(sub)
    from .rc1.cli import register as register_rc1
    register_rc1(sub)
    from .rc2.cli import register as register_rc2
    register_rc2(sub)
    from .rc3 import engine as rc3
    register_rc2(sub, rc3)
    from .rc4.cli import register as register_rc4
    register_rc4(sub)
    from .rc5.cli import register as register_rc5
    from .rc6.cli import register as register_rc6
    from .rc7.cli import register as register_rc7
    from .rc8.cli import register as register_rc8
    register_rc5(sub)
    register_rc6(sub)
    register_rc7(sub)
    register_rc8(sub)
    from .records import add_inputs, register as register_records
    register_records(sub)

    p_bell = sub.add_parser("bell-p2", help="Run or audit Bell Tower P2 (bell-pair-p2) on the v0.11 engine")
    p_bell.add_argument("--spec", type=Path, default=None, help="Path to P2 towers.json (default bundled copy)")
    p_bell.add_argument("--profiles", default="rebalance,reduce", help="Comma-separated profiles (rebalance,reduce)")
    p_bell.add_argument("--modes", default="handoff,blind", help="Comma-separated modes (handoff,blind)")
    p_bell.add_argument(
        "--provider",
        choices=("codex", "codex_cli", "agy", "agy_cli", "claude", "claude_code", "claude_code_cli", "openai", "openrouter", "openai_compat", "gemini", "anthropic"),
        default=None,
    )
    p_bell.add_argument("--model", default=None)
    p_bell.add_argument("--label", default=None)
    p_bell.add_argument("--slug", default=None)
    p_bell.add_argument("--base-url", default=None)
    p_bell.add_argument("--api-key-env", default=None)
    p_bell.add_argument("--codex-bin", default=None)
    p_bell.add_argument("--agy-bin", default=None)
    p_bell.add_argument("--claude-bin", default=None)
    p_bell.add_argument("--timeout", type=int, default=600)
    p_bell.add_argument("--temperature", type=float, default=None)
    p_bell.add_argument("--reasoning-effort", default=None)
    p_bell.add_argument("--thinking-level", default=None)
    p_bell.add_argument("--max-tokens", type=int, default=None)
    p_bell.add_argument("--seed", type=int, default=None)
    p_bell.add_argument("--out", type=Path, default=None)
    p_bell.add_argument("--audit", nargs="+", default=None, help="Audit saved bell_p2 JSON logs")
    p_bell.set_defaults(func=_cmd_bell_p2)

    p_verify = sub.add_parser("verify", help="Verify native JSON logs or public RC command archives")
    add_inputs(p_verify)
    p_verify.set_defaults(func=_cmd_verify)

    p_report = sub.add_parser("report", help="Summarize v0.x logs. For RC studies use rcN report or records")
    p_report.add_argument("paths", type=Path, nargs="+", help="v0.x JSON files or directories")
    p_report.add_argument("--format", choices=("md", "json"), default="md")
    p_report.add_argument("--out", type=Path, help="Optional output file path")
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
        choices=("bot", "codex", "codex_cli", "agy", "agy_cli", "claude", "claude_code", "claude_code_cli", "openai", "openrouter", "openai_compat", "gemini", "anthropic"),
    )
    p_run.add_argument("--model", required=True, help="Model name (bot policy, 'default' for Codex/AGY default, or exact model ID)")
    p_run.add_argument("--label", default=None, help="Display label stored in JSON output")
    p_run.add_argument("--base-url", default=None, help="Custom API base URL for openai_compat/anthropic")
    p_run.add_argument("--api-key-env", default=None, help="Environment variable holding the API key")
    p_run.add_argument("--codex-bin", default=None, help="Optional explicit path to codex executable")
    p_run.add_argument("--agy-bin", default=None, help="Optional explicit path to agy executable")
    p_run.add_argument("--claude-bin", default=None, help="Optional explicit path to Claude Code `claude` executable")
    p_run.add_argument("--timeout", type=int, default=None, help="Per-turn timeout in seconds (default 600 for CLI providers)")
    p_run.add_argument("--temperature", type=float, default=None)
    p_run.add_argument("--reasoning-effort", default=None, help="Codex/OpenAI/OpenRouter reasoning effort; Anthropic/Claude Code effort (low..max)")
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
