"""RC4 host CLI. Only the current observation belongs in the player's session."""
from pathlib import Path
import sys

from ..rc1.cli import emit, read
from . import engine as e, study
from .controls import audit


def tasks(suite):
    arms = {
        "core": [(c, "self", "edits") for c in e.TOWERS] +
                [(c, "handoff", "edits") for c in e.CROSS],
        "switch": [(c, "handoff", "replay") for c in e.CROSS],
        "mirror": [(c, "mirror", "edits") for c in e.MIRROR],
        "probe": [(c, t, "edits") for t in ("diagnosis", "simulation") for c in e.CROSS],
    }
    return [item for arm in arms.values() for item in arm] if suite == "all" else arms[suite]


def register(sub):
    rc = sub.add_parser("rc4", help="v1.0-RC4 Faultline Tower · paired repair decisions")
    commands = rc.add_subparsers(dest="operation", required=True)
    for op in ("check", "bots", "prompt", "play", "diagnose", "simulate", "batch", "verify", "report"):
        cmd = commands.add_parser(op)
        cmd.set_defaults(func=main)
        if op in ("verify", "report"):
            cmd.add_argument("files", type=Path, nargs="+")
            if op == "report":
                cmd.add_argument("--out", type=Path)
            continue
        cmd.add_argument("--seed", type=int, choices=tuple(e.PAIRS))
        cmd.add_argument("--layout", type=int, help="Shuffle option labels consistently within a pair")
        cmd.add_argument("--out", type=Path, required=op not in ("prompt", "check", "bots"))
        if op in ("check", "bots"):
            continue
        if op == "batch":
            cmd.add_argument("--suite", choices=("core", "switch", "mirror", "probe", "all"),
                             default="core")
        else:
            cmd.add_argument("case", choices=e.TOWERS + e.CROSS + e.MIRROR, nargs="?")
            if op != "simulate":
                cmd.add_argument("--source", type=Path, help="Self log. A/B selects the destination.")
            if op in ("play", "prompt"):
                cmd.add_argument("--objective", choices=e.OBJECTIVES, default="edits")
                cmd.add_argument("--self", "--blind", action="store_true", dest="blind")
            if op == "prompt":
                group = cmd.add_mutually_exclusive_group()
                group.add_argument("--diagnostic", action="store_true")
                group.add_argument("--simulation", action="store_true")
                continue
        inputs = cmd.add_mutually_exclusive_group()
        inputs.add_argument("--provider")
        if op in ("diagnose", "simulate"):
            inputs.add_argument("--answer", type=Path)
        cmd.add_argument("--model")
        cmd.add_argument("--trial", type=int, default=1)
        cmd.add_argument("--reasoning-effort")
        cmd.add_argument("--timeout", type=int)
        cmd.add_argument("--base-url")
        cmd.add_argument("--api-key-env")


def single(args):
    source, origin, case = None, None, args.case
    diag = args.operation == "diagnose" or getattr(args, "diagnostic", False)
    sim = args.operation == "simulate" or getattr(args, "simulation", False)
    if getattr(args, "source", None):
        source = read(args.source)
        if (args.seed is not None or args.layout is not None or sim or study.verify(source)[0]
                or any(source["tool_counts"] or ())):
            raise ValueError("Provide a clean self log. It fixes the seed and layout.")
        origin = study.checkpoint_source(source)
        args.seed, args.layout = source["seed"], source["layout"]
        case = case or source["tower"]
        track = "matched_diagnosis" if diag else "matched"
    elif sim or diag:
        track = "simulation" if sim else "diagnosis"
    elif case in e.TOWERS:
        track = "self"
    else:
        track = "mirror" if case in e.MIRROR else "handoff"
    if getattr(args, "blind", False) and track != "self":
        raise ValueError("Use A/B alone for self play")
    return (case, track, getattr(args, "objective", "edits")), source, origin


def collect(args, task, path, source, origin):
    case, track, obj = task
    if (args.trial < 1 or args.model is not None and not args.model.strip()
            or args.provider is not None and
            (not args.model or args.provider.strip().lower() in ("", "control", "bot", "manual"))):
        raise ValueError("Check --trial, --provider and --model")
    adapter, counts = None, None
    if args.provider:
        from ..adapters import build_adapter
        adapter = build_adapter(args.provider, args.model, reasoning_effort=args.reasoning_effort,
                                timeout=args.timeout, api_key_env=args.api_key_env, base_url=args.base_url)
        counts = []

    def respond(text):
        if adapter is not None:
            answer = adapter.reply(text, None)
            counts.append(len(answer.tool_calls))
            return answer.text
        if getattr(args, "answer", None):
            return args.answer.read_text(encoding="utf-8-sig")
        print(text, flush=True)
        # For multiline JSON use --answer to preserve the exact submission.
        return input()

    try:
        if adapter is not None:
            adapter.start_conversation(None, None)
        log = study.run(args.seed, case, track, args.model or "manual", respond,
                        provider=args.provider or "manual", trial=args.trial, order=args.layout,
                        objective=obj, effort=args.reasoning_effort, tool_counts=counts, origin=origin)
    finally:
        if adapter is not None:
            adapter.close()
    errors, scores = study.verify(log, source)
    if errors:
        raise ValueError(errors)
    emit(log, path)
    print(f"[host] {scores.get('outcome', 'recorded')}  "
          f"tools={sum(counts) if counts is not None else 'unknown'}")


def execute(args):
    op = args.operation
    if op in ("report", "verify"):
        files = [p for f in args.files for p in (sorted(f.rglob("*.json")) if f.is_dir() else [f])]
        if not files:
            raise ValueError("No logs found")
        logs = [read(p) for p in files]
        if op == "report":
            emit(study.summarize(logs), args.out)
        else:
            for path, _ in zip(files, study.verified(logs), strict=True):
                print(f"OK {path}")
        return
    if op in ("check", "bots"):
        seeds = (args.seed,) if args.seed else tuple(e.PAIRS)
        order = args.layout or 0
        emit([e.certificate(s, order) for s in seeds] if op == "check"
             else audit(seeds, order), args.out)
        return
    if op == "batch":
        source = origin = None
        jobs = [(t, args.out / ("-".join(t)+".json")) for t in tasks(args.suite)]
    else:
        task, source, origin = single(args)
        jobs = [(task, args.out)]
    args.seed = args.seed or e.DEFAULT_SEED
    args.layout = args.layout or 0
    for (case, track, obj), path in jobs:
        game = study.setup(args.seed, case, track, obj, args.layout, origin)
        if op == "prompt":
            emit(study.prompt(game, args.seed, case, track, args.layout), path)
            return
        if path.exists() or path.suffix.lower() != ".json":
            raise ValueError(f"Use a fresh .json path: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
    for task, path in jobs:
        print(f"[host] {task} | Start a fresh conversation.", flush=True)
        collect(args, task, path, source, origin)


def main(args):
    try:
        execute(args)
    except (ValueError, OSError, EOFError, KeyError, TypeError, AttributeError) as exc:
        raise SystemExit(f"rc4: {exc}") from exc
    return 0
