"""Host-only interface. Never send the case name, seed or log to the player."""
import json
from pathlib import Path
import sys

from .engine import CASES, PUBLIC, certificate
from .protocol import DIAG, checkpoint, strict_json
from .study import BOTS, context, run, setup, summarize, verify


def register(sub):
    p = sub.add_parser("rc1", help="v1.0-RC1 Faultline Tower")
    commands = p.add_subparsers(dest="operation", required=True)
    for op in ("check", "prompt", "bots", "play", "diagnose", "report", "verify"):
        c = commands.add_parser(op)
        c.set_defaults(func=main)
        if op in ("report", "verify"):
            c.add_argument("files", type=Path, nargs="+")
            continue
        c.add_argument("--seed", type=int)
        if op == "check":
            continue
        c.add_argument("--out", type=Path, required=op in ("play", "diagnose"))
        if op == "bots":
            continue
        c.add_argument("case", choices=tuple(CASES), nargs="?")
        origin = c.add_mutually_exclusive_group()
        origin.add_argument("--source", type=Path, help="Verified self run")
        if op != "diagnose":
            origin.add_argument("--self", dest="blind", action="store_true")
        if op == "prompt":
            c.add_argument("--diagnostic", action="store_true")
            continue
        mode = c.add_mutually_exclusive_group()
        mode.add_argument("--provider")
        if op == "play":
            mode.add_argument("--bot", choices=BOTS)
        else:
            mode.add_argument("--answer", type=Path)
        c.add_argument("--model")
        c.add_argument("--trial", type=int, default=1)
        c.add_argument("--reasoning-effort")
        c.add_argument("--base-url")
        c.add_argument("--api-key-env")
        c.add_argument("--timeout", type=int)


def read(path):
    return strict_json(path.read_text(encoding="utf-8-sig"))


def emit(payload, path=None):
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, indent=2)
    if path:
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("x", encoding="utf-8") as f:
            f.write(text + "\n")
        print(path)
    else:
        print(text)


def controls(seeds=PUBLIC):
    return [run(seed, case, "handoff", name, provider="control")
            for name in BOTS for seed in seeds for case in CASES]


def execute(args):
    op = args.operation
    if op in ("report", "verify"):
        files = [p for path in args.files for p in
                 (sorted(path.rglob("*.json")) if path.is_dir() else [path])]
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
    seeds = PUBLIC if args.seed is None else (args.seed,)
    if op == "check":
        emit([certificate(s) for s in seeds])
        return
    if op == "bots":
        logs = controls(seeds)
        if args.out:
            for row in logs:
                emit(row, args.out / "{seed}-{tower}-{model}.json".format(**row))
        emit(summarize(logs))
        return
    if args.out and args.out.exists():
        raise ValueError("Output exists. Use a fresh path.")
    diag = op == "diagnose" or getattr(args, "diagnostic", False)
    origin = None
    if args.source:
        if args.case or args.seed is not None:
            raise ValueError("A source fixes the seed and case")
        src = read(args.source)
        if verify(src)[0]:
            raise ValueError("Source verification failed")
        seed, case, origin = src["seed"], src["tower"], context(src)
        track = "matched_diagnosis" if diag else "matched"
    else:
        if not args.case:
            raise ValueError("Provide a case or --source")
        seed, case = seeds[0], args.case
        track = "diagnosis" if diag else "self" if args.blind else "handoff"
        if diag and getattr(args, "blind", False):
            raise ValueError("Use --source for a self checkpoint")
    game = setup(seed, case, track, origin)
    if op == "prompt":
        emit(checkpoint(game.t, game.old) + "\n" + DIAG if diag else game.observation(), args.out)
        return
    policy = getattr(args, "bot", None)
    provider = "control" if policy else args.provider or "manual"
    if args.provider and (args.provider.lower() in ("control", "bot", "manual") or not args.model):
        raise ValueError("Use --bot for controls and --model with a model provider")
    if policy and (track != "handoff" or args.model or args.reasoning_effort or args.trial != 1):
        raise ValueError("Use controls on the fixed checkpoint without model options")
    adapter, counts = None, None
    if args.provider:
        from ..adapters import build_adapter
        adapter = build_adapter(provider, args.model, reasoning_effort=args.reasoning_effort,
                                timeout=args.timeout, api_key_env=args.api_key_env, base_url=args.base_url)
        counts = []

    def respond(prompt):
        if adapter:
            response = adapter.reply(prompt, None)
            counts.append(len(response.tool_calls))
            return response.text
        if getattr(args, "answer", None):
            return args.answer.read_text(encoding="utf-8-sig")
        print(prompt, flush=True)
        return sys.stdin.read() if diag else input()

    try:
        if adapter:
            adapter.start_conversation(None, None)
        row = run(seed, case, track, policy or args.model or "manual", respond,
                  provider=provider, origin=origin, effort=args.reasoning_effort,
                  trial=args.trial, tool_counts=counts)
    finally:
        if adapter:
            adapter.close()
    errors, scores = verify(row, src if origin else None)
    if errors:
        raise ValueError(errors)
    emit(row, args.out)
    emit(scores)


def main(args):
    try:
        execute(args)
    except (ValueError, OSError, EOFError, KeyError, TypeError, AttributeError) as e:
        raise SystemExit(f"rc1: {e}") from e
    return 0
