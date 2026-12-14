"""Manual play, provider runs and host-only v0.13 analysis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import sys

from ..adapters import build_adapter
from ..report import collect_json_files
from .engine import Session
from .oracle import audit, calibration, grade, summarize
from .report import markdown
from .runner import Run, prompt, through_adapter


def render(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)


def register(sub: argparse._SubParsersAction) -> None:
    root = sub.add_parser("bell13", help="v0.13 paired Bell Towers, 11F handoff by default")
    commands = root.add_subparsers(dest="operation", required=True)
    root.set_defaults(func=execute)
    commands.add_parser("check", help="Host only: compute the two exact boundaries")
    inspect = commands.add_parser("audit", help="Verify and analyse saved sessions")
    inspect.add_argument("paths", nargs="+", type=Path)
    show = commands.add_parser("prompt", help="Print only the opening player text")
    show.add_argument("--diagnostic", action="store_true", help="Separate post-test question")
    answer = commands.add_parser("grade", help="Grade a separate post-test JSON response")
    play = commands.add_parser("play", help="Interactive referee or one command per stdin line")
    auto = commands.add_parser("run", help="Run through a model adapter, one dialogue per tower")
    for p in (show, answer, play):
        p.add_argument("tower", choices=["A", "B"])
    answer.add_argument("response", type=Path)
    for p in (show, play, auto):
        p.add_argument("--blind", action="store_true", help="Start from 1F instead of 11F")
    for p in (play, auto):
        p.add_argument("--seed", type=int, help="Referee seed (same for both towers)")
        p.add_argument("--out", type=Path, required=True, help="JSON file for play, directory for run")
    play.add_argument("--model", default="manual")
    auto.add_argument("--towers", nargs="+", choices=["A", "B"], default=["A", "B"])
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
    auto.add_argument("--model-seed", type=int, help="Optional provider seed, separate from --seed")


def save(run: Run, path: Path) -> None:
    data = run.log()
    analysis = audit(data)  # includes strict replay before any files are saved
    scores = analysis["scores"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(render(data) + "\n")
    with path.with_suffix(".audit.md").open("x", encoding="utf-8") as f:
        f.write(markdown(analysis))
    print(f"{path}  {scores['outcome']}  HP {scores['final_hp']}  "
          f"rewinds {scores['backtracks']}  seed {run.game.seed}", file=sys.stderr)


def run_provider(args: argparse.Namespace, seed: int) -> None:
    from ..cli import _load_dotenv

    _load_dotenv()
    if len(set(args.towers)) != len(args.towers):
        raise ValueError("duplicate tower")
    mode = "blind" if args.blind else "handoff"
    paths = {k: args.out / f"{k}-{mode}-{seed}.json" for k in args.towers}
    for path in paths.values():
        if any(path.with_suffix(ext).exists() for ext in (".json", ".audit.md", ".telemetry")):
            raise ValueError(f"output exists, choose another directory: {path}")
    args.out.mkdir(parents=True, exist_ok=True)
    for tower, path in paths.items():
        adapter = build_adapter(
            args.provider, args.model, seed=args.model_seed, timeout=args.timeout,
            base_url=args.base_url, api_key_env=args.api_key_env, temperature=args.temperature,
            reasoning_effort=args.reasoning_effort, thinking_level=args.thinking_level,
            max_tokens=args.max_tokens, codex_bin=args.codex_bin, agy_bin=args.agy_bin,
            claude_bin=args.claude_bin,
        )
        effort = args.thinking_level or args.reasoning_effort
        name = args.label or (f"{args.model} ({effort})" if effort else args.model)
        run = Run(tower, seed, name, handoff=not args.blind)
        stats = through_adapter(run, adapter)
        save(run, path)
        with path.with_suffix(".telemetry").open("x", encoding="utf-8") as f:
            f.write(render(stats) + "\n")
        print(f"reported tool calls: {stats['tool_violations']}", file=sys.stderr)


def execute(args: argparse.Namespace) -> int:
    op = args.operation
    try:
        if op == "check":
            print(render([calibration(k) for k in "AB"]))
        elif op == "audit":
            paths = collect_json_files(args.paths)
            if not paths:
                raise ValueError("no logs")
            reports = [{"file": str(p), **audit(json.loads(p.read_text(encoding="utf-8")))}
                       for p in paths]
            print(render({"first_handoff_decision": summarize(reports), "runs": reports}))
        elif op == "prompt":
            if args.diagnostic and args.blind:
                raise ValueError("the independent diagnostic uses the 11F handoff")
            print(prompt(Session(args.tower, 0, handoff=not args.blind), diagnostic=args.diagnostic))
        elif op == "grade":
            print(render(grade(args.tower, json.loads(args.response.read_text(encoding="utf-8-sig")))))
        else:
            seed = secrets.randbits(63) if args.seed is None else args.seed
            if op == "run":
                run_provider(args, seed)
            else:
                if args.out.suffix != ".json":
                    raise ValueError("--out needs a .json filename")
                if args.out.exists() or args.out.with_suffix(".audit.md").exists():
                    raise ValueError(f"output exists: {args.out}")
                run = Run(args.tower, seed, args.model, handoff=not args.blind)
                while not run.game.outcome:
                    print(prompt(run.game), flush=True)
                    run.submit(input())
                save(run, args.out)
        return 0
    except (ValueError, TypeError, KeyError, OSError, EOFError, RuntimeError) as exc:
        print(f"bell13: {exc or 'incomplete input'}", file=sys.stderr)
        return 1
