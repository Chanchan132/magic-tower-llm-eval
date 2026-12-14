"""Manual play, provider runs and host-only v0.13 analysis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import sys

from ..adapters import ModelAdapter, build_adapter
from ..report import collect_json_files
from . import timing as r1
from .engine import Session
from .oracle import audit, calibration, grade, summarize
from .report import markdown
from .runner import Run, prompt, through_adapter


def render(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def register(sub: argparse._SubParsersAction, *, timing: bool = False) -> None:
    name = "bell13r1" if timing else "bell13"
    choices = list(r1.SEEDS) if timing else ["A", "B"]
    root = sub.add_parser(name, help="v0.13R1 critical timing, three 11F handoffs" if timing
                          else "v0.13 paired Bell Towers, 11F handoff by default")
    commands = root.add_subparsers(dest="operation", required=True)
    root.set_defaults(func=execute, timing=timing, blind=False, seed=None)
    commands.add_parser("check", help="Host only: check the exact handoff boundaries")
    inspect = commands.add_parser("audit", help="Verify and analyse saved sessions")
    inspect.add_argument("paths", nargs="+", type=Path)
    show = commands.add_parser("prompt", help="Print only the opening player text")
    show.add_argument("--diagnostic", action="store_true", help="Separate post-test question")
    answer = commands.add_parser("grade", help="Grade a separate post-test JSON response")
    play = commands.add_parser("play", help="Interactive referee or one command per stdin line")
    auto = commands.add_parser("run", help="Run through a model adapter, one dialogue per tower")
    for p in (show, answer, play):
        p.add_argument("tower", choices=choices)
    answer.add_argument("response", type=Path)
    if not timing:
        for p in (show, play, auto):
            p.add_argument("--blind", action="store_true", help="Start from 1F instead of 11F")
        for p in (play, auto):
            p.add_argument("--seed", type=int, help="Referee seed (same for both towers)")
    for p in (play, auto):
        p.add_argument("--out", type=Path, required=True, help="JSON file for play, directory for run")
    play.add_argument("--model", default="manual")
    provider_arguments(auto, timing, choices)
    if timing:
        diag = commands.add_parser("diagnose", help="Separate provider calls after the main study")
        diag.add_argument("--out", type=Path, required=True, help="Separate diagnostics directory")
        provider_arguments(diag, timing, choices)


def provider_arguments(auto: argparse.ArgumentParser, timing: bool, choices: list[str]) -> None:
    auto.add_argument("--cases" if timing else "--towers", dest="towers",
                      nargs="+", choices=choices, default=choices)
    auto.add_argument("--provider", required=True,
                      choices=("codex", "codex_cli", "agy", "agy_cli", "claude", "claude_code",
                               "claude_code_cli", "openai", "openrouter", "openai_compat",
                               "gemini", "anthropic"))
    auto.add_argument("--model", required=True)
    auto.add_argument("--label")
    for name in ("reasoning-effort", "thinking-level", "base-url", "api-key-env",
                 "codex-bin", "agy-bin", "claude-bin"):
        auto.add_argument("--" + name)
    auto.add_argument("--timeout", type=int, default=600)
    auto.add_argument("--temperature", type=float)
    auto.add_argument("--max-tokens", type=int)
    auto.add_argument("--model-seed", type=int, help="Optional provider sampling seed")


def save(run: Run, path: Path) -> None:
    data = run.log()
    analysis = (r1.audit if isinstance(run, r1.TimingRun) else audit)(data)
    scores = analysis["scores"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(render(data) + "\n")
    with path.with_suffix(".audit.md").open("x", encoding="utf-8") as f:
        f.write(markdown(analysis))
    print(f"{path}  {scores['outcome']}  HP {scores['final_hp']}  "
          f"rewinds {scores['backtracks']}  seed {run.game.seed}", file=sys.stderr)


def new_run(args: argparse.Namespace, tower: str, seed: int, model: str) -> Run:
    if args.timing:
        return r1.TimingRun(tower, model)
    return Run(tower, seed, model, handoff=not args.blind)


def diagnose(case: str, name: str, adapter: ModelAdapter, path: Path) -> None:
    """Archive the raw answer even if it cannot be scored. Do not silently retry."""
    question = r1.diagnostic(case)
    try:
        adapter.start_conversation(None, None)
        reply = adapter.reply(question, None)
    finally:
        adapter.close()
    record = {"case": case, "model": name, "prompt": question, "raw": reply.text,
              "provider": adapter.provider_name, "elapsed_ms": reply.elapsed_ms,
              "usage": reply.usage, "tool_calls": reply.tool_calls}
    try:
        answer = json.loads(reply.text)
        record["grade"] = r1.grade(case, answer)
        record["answer"] = answer
    except (ValueError, TypeError) as exc:
        record["error"] = str(exc)
    with path.open("x", encoding="utf-8") as f:
        f.write(render(record) + "\n")
    if "error" in record:
        raise ValueError(f"ungraded response saved in {path}: {record['error']}")
    print(f"{path}  reported tool calls: {len(reply.tool_calls)}", file=sys.stderr)


def run_provider(args: argparse.Namespace, seed: int) -> None:
    from ..cli import _load_dotenv

    _load_dotenv()
    if len(set(args.towers)) != len(args.towers):
        raise ValueError("duplicate tower")
    diagnostic = args.operation == "diagnose"
    if diagnostic:
        suffix = "diagnostic"
    elif args.timing:
        suffix = "handoff"
    else:
        suffix = ("blind" if args.blind else "handoff") + f"-{seed}"
    paths = {k: args.out / f"{k}-{suffix}.json" for k in args.towers}
    for path in paths.values():
        if any(path.with_suffix(ext).exists() for ext in (".json", ".audit.md", ".telemetry")):
            raise ValueError(f"output exists, choose another directory: {path}")
    args.out.mkdir(parents=True, exist_ok=True)
    effort = args.thinking_level or args.reasoning_effort
    name = args.label or (f"{args.model} ({effort})" if effort else args.model)
    for tower, path in paths.items():
        adapter = build_adapter(
            args.provider, args.model, seed=args.model_seed, timeout=args.timeout,
            base_url=args.base_url, api_key_env=args.api_key_env, temperature=args.temperature,
            reasoning_effort=args.reasoning_effort, thinking_level=args.thinking_level,
            max_tokens=args.max_tokens, codex_bin=args.codex_bin, agy_bin=args.agy_bin,
            claude_bin=args.claude_bin,
        )
        if diagnostic:
            diagnose(tower, name, adapter, path)
            continue
        run = new_run(args, tower, seed, name)
        stats = through_adapter(run, adapter)
        save(run, path)
        with path.with_suffix(".telemetry").open("x", encoding="utf-8") as f:
            f.write(render(stats) + "\n")
        print(f"reported tool calls: {stats['tool_violations']}", file=sys.stderr)


def execute(args: argparse.Namespace) -> int:
    op = args.operation
    timing = args.timing
    try:
        if op == "check":
            print(render([r1.calibration(k) for k in r1.SEEDS] if timing else [calibration(k) for k in "AB"]))
        elif op == "audit":
            paths = collect_json_files(args.paths)
            if not paths:
                raise ValueError("no logs")
            analyse = r1.audit if timing else audit
            reports = [{"file": str(p), **analyse(json.loads(p.read_text(encoding="utf-8")))}
                       for p in paths]
            output = {"first_handoff_decision": summarize(reports), "runs": reports}
            if timing:
                output["timing_by_model"] = r1.summarize(reports)
            print(render(output))
        elif op == "prompt":
            if args.diagnostic and args.blind:
                raise ValueError("the independent diagnostic uses the 11F handoff")
            if timing:
                print(r1.diagnostic(args.tower) if args.diagnostic else
                      r1.TimingRun(args.tower, "preview").observation())
            else:
                print(prompt(Session(args.tower, 0, handoff=not args.blind), diagnostic=args.diagnostic))
        elif op == "grade":
            response = json.loads(args.response.read_text(encoding="utf-8-sig"))
            if timing and isinstance(response, dict) and "raw" in response:
                if response.get("case") != args.tower or response.get("prompt") != r1.diagnostic(args.tower):
                    raise ValueError("diagnostic case or prompt mismatch")
                answer = json.loads(response["raw"])
                computed = r1.grade(args.tower, answer)
                if answer != response.get("answer") or computed != response.get("grade"):
                    raise ValueError("diagnostic answer or grade mismatch")
                print(render(computed))
            else:
                print(render((r1.grade if timing else grade)(args.tower, response)))
        else:
            seed = 0 if timing else (secrets.randbits(63) if args.seed is None else args.seed)
            if op in ("run", "diagnose"):
                run_provider(args, seed)
            else:
                if args.out.suffix != ".json":
                    raise ValueError("--out needs a .json filename")
                if args.out.exists() or args.out.with_suffix(".audit.md").exists():
                    raise ValueError(f"output exists: {args.out}")
                run = new_run(args, args.tower, seed, args.model)
                while not run.game.outcome:
                    print(run.observation(), flush=True)
                    run.submit(input())
                save(run, args.out)
        return 0
    except (ValueError, TypeError, KeyError, OSError, EOFError, RuntimeError) as exc:
        name = "bell13r1" if args.timing else "bell13"
        print(f"{name}: {exc or 'incomplete input'}", file=sys.stderr)
        return 1
