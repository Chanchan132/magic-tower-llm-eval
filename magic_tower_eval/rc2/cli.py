"""Host-only CLI. Pass only a single Game.observation() to the player."""
from pathlib import Path

from ..rc1.cli import emit, read
from .engine import CASES, SEED, TASKS, Game, certificate
from .study import run, summarize, verify


def register(sub):
    p = sub.add_parser("rc2", help="v1.0-RC2 Faultline Tower, two towers × two starts")
    commands = p.add_subparsers(dest="operation", required=True)
    for op in ("prompt", "play", "batch", "check", "verify", "report"):
        c = commands.add_parser(op)
        c.set_defaults(func=main)
        if op in ("verify", "report"):
            c.add_argument("files", type=Path, nargs="+")
            continue
        c.add_argument("--out", type=Path, required=op in ("play", "batch"))
        c.add_argument("--seed", type=int, choices=[SEED], default=SEED)
        if op in ("prompt", "play"):
            c.add_argument("case", choices=CASES)
            c.add_argument("--self", "--blind", dest="blind", action="store_true",
                           help="Start at 1F instead of the fixed 11F handoff")
        if op in ("play", "batch"):
            c.add_argument("--model")
            c.add_argument("--provider")
            c.add_argument("--trial", type=int, default=1)
            c.add_argument("--reasoning-effort")
            c.add_argument("--base-url")
            c.add_argument("--api-key-env")
            c.add_argument("--timeout", type=int)


def play(args, case, track, path):
    if args.trial < 1 or (args.model is not None and not args.model.strip()):
        raise ValueError("Check --model and --trial before playing")
    adapter, counts = None, None
    if args.provider is not None:
        if args.provider.strip().lower() in ("", "control", "manual", "bot") or not args.model:
            raise ValueError("Specify a model provider and --model, or omit --provider for manual play")
        from ..adapters import build_adapter
        adapter = build_adapter(args.provider, args.model, reasoning_effort=args.reasoning_effort,
                                timeout=args.timeout, api_key_env=args.api_key_env, base_url=args.base_url)
        counts = []

    def respond(prompt):
        if adapter is None:
            print(prompt, flush=True)
            return input()
        response = adapter.reply(prompt, None)
        counts.append(len(response.tool_calls))
        return response.text

    try:
        if adapter is not None:
            adapter.start_conversation(None, None)
        log = run(case, track, args.model or "manual", respond, provider=args.provider or "manual",
                  effort=args.reasoning_effort, trial=args.trial, tool_counts=counts)
    finally:
        if adapter is not None:
            adapter.close()
    errors, scores = verify(log)
    if errors:
        raise ValueError(errors)
    emit(log, path)
    print(f"{scores['outcome']}  HP {scores['final_hp']}  rewinds {scores['backtracks']}"
          f"  invalid {scores['invalid_inputs']}  tools {sum(counts) if counts is not None else 'unknown'}")


def execute(args):
    op = args.operation
    if op in ("verify", "report"):
        files = [p for f in args.files for p in (sorted(f.rglob("*.json")) if f.is_dir() else [f])]
        if not files:
            raise ValueError("No logs found")
        logs = [read(p) for p in files]
        if op == "report":
            emit(summarize(logs))
        else:
            for path, log in zip(files, logs):
                errors, _ = verify(log)
                if errors:
                    raise ValueError(f"{path} {errors}")
                print(f"OK {path}")
        return
    if op == "check":
        emit(certificate(), args.out)
        return
    if op == "batch":
        runs = [(c, t, args.out / f"{c}-{t}.json") for c, t in TASKS]
    else:
        track = "self" if args.blind else "handoff"
        if op == "prompt":
            emit(Game(args.case, track).observation(), args.out)
            return
        runs = [(args.case, track, args.out)]
    for _, _, path in runs:
        if path.exists() or path.suffix.lower() != ".json":
            raise ValueError(f"Use a fresh .json path: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
    for case, track, path in runs:
        print(f"[host] {case} {track} | Start a fresh conversation.", flush=True)
        play(args, case, track, path)


def main(args):
    try:
        execute(args)
    except (ValueError, OSError, EOFError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(f"rc2: {exc}") from exc
    return 0
