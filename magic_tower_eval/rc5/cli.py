"""Offline RC5 entry points. No provider or model API is called."""
import sys
from pathlib import Path
from dataclasses import asdict
from ..rc1.cli import read, emit
from .engine import VERSION, SLOTS, options, apply, generate
from .bots import BOTS, FORK_CONTROLS
from .oracle import audit
from .study import CASES, FORK, setup, run, report, verify


def register(sub):
    rc = sub.add_parser("rc5", help="Black Tower · offline prototype (no model API)")
    commands = rc.add_subparsers(dest="operation", required=True)
    for op in ("generate", "check", "prompt", "play", "bots", "verify", "report"):
        parser = commands.add_parser(op)
        parser.set_defaults(func=main)
        if op in ("verify", "report"):
            parser.add_argument("files", type=Path, nargs="+")
            if op == "report":
                parser.add_argument("--out", type=Path)
            continue
        parser.add_argument("--seed", type=int, default=4259 if op == "generate" else 4203)
        parser.add_argument("--barrier", type=int, choices=(8, 10), default=10)
        parser.add_argument("--out", type=Path, required=op in ("play", "bots"))
        if op == "generate":
            parser.add_argument("--count", type=int, default=1)
            parser.add_argument("--limit", type=int, default=30)
            parser.add_argument("--active-hp", action="store_true",
                                help="Both 7F and 11F HP checks must exclude a key-qualified history")
            parser.add_argument("--drug-fork", action="store_true",
                                help="One tower must require both accepting and refusing Drug on different histories")
            parser.add_argument("--point-flip", action="store_true",
                                help="Require a matched 2x2 Drug fork with a single-point allocation change")
        if op in ("prompt", "play", "bots"):
            parser.add_argument("--mode", choices=("hint", "full"), default="hint")
        if op in ("prompt", "play"):
            parser.add_argument("case", choices=CASES + FORK)
        if op == "bots":
            parser.add_argument("--suite", choices=("blind", "handoff", "all", "fork"), default="all",
                                help="all = blind + handoff. fork is a separate matched study.")


def possible_hp_block(t, state, i=0):
    """Cheap early rejection. The complete certificate also checks both gates."""
    slot = SLOTS[i]
    if not state.hp:
        return False
    if slot == "7E":
        return state.keys >= 2 and not options(state, slot)
    return any(possible_hp_block(t, apply(t, state, slot, m), i+1)
               for m in options(state, slot))


def screen(start, barrier, count, limit, active_hp=False, drug_fork=False, point_flip=False):
    if not 1 <= count <= limit:
        raise ValueError("Expected 1 <= count <= limit")
    pairs, rejected = [], []
    for seed in range(start, start+limit):
        t = generate(seed, barrier)
        if active_hp and not possible_hp_block(t, t.start):
            rejected.append(dict(seed=seed, issues=["inactive_Drug_hp"]))
            continue
        check = audit(t)
        reasons = check.issues()
        wins = [s.wins for s in check.sides.values()]
        if min(wins) < 10 or max(wins) > min(wins) * 5:
            reasons.append("route_count_filter")
        if active_hp and not all(check.hp_blocks.values()):
            reasons.append("inactive_hp")
        if drug_fork and not any(s.drug_fork() for s in check.sides.values()):
            reasons.append("no_Drug_fork")
        if point_flip and not check.fork():
            reasons.append("no_point_flip")
        if reasons:
            rejected.append(dict(seed=seed, issues=reasons))
        else:
            pairs.append(dict(spec=asdict(t), certificate=check.certificate(t)))
        if len(pairs) == count:
            break
    return dict(version=VERSION, requested=count, complete=len(pairs) == count,
                active_hp=active_hp, drug_fork=drug_fork, point_flip=point_flip,
                pairs=pairs, rejected=rejected)


def execute(args):
    op = args.operation
    if op in ("verify", "report"):
        files = [p for f in args.files for p in (sorted(f.rglob("*.json")) if f.is_dir() else [f])]
        logs = [read(f) for f in files]
        result = report(logs)
        if op == "verify":
            print(f"OK {result['verified']} RC5 replays")
        else:
            emit(result, args.out)
        return 0
    if op == "generate":
        screened = screen(args.seed, args.barrier, args.count, args.limit,
                          args.active_hp, args.drug_fork, args.point_flip)
        emit(screened, args.out)
        return 0 if screened["complete"] else 1
    t = generate(args.seed, args.barrier)
    if op == "check":
        check = audit(t)
        emit(check.certificate(t), args.out)
        return int(bool(check.issues()))
    if op == "prompt":
        emit(setup(t, args.case, args.mode).observation(), args.out)
        return 0
    if op == "play":
        if args.out.exists():
            raise ValueError("Use a new log path")

        def ask(obs):
            print(obs, flush=True)
            return input()

        log = run(t, args.case, args.mode, reply=ask)
        scores = verify(log)
        emit(log, args.out)
        print(f"[host] {scores['result']} HP {scores['hp']}")
        return 0
    cases = {"all": CASES, "fork": FORK, "blind": CASES[:2], "handoff": CASES[2:]}[args.suite]
    actors = (*BOTS, *FORK_CONTROLS) if args.suite == "fork" else BOTS
    logs = [run(t, c, args.mode, bot) for bot in actors for c in cases]
    result = report(logs)
    names = [args.out / f"{t.seed}-{t.barrier}-{args.mode}-{row['actor']}-{row['case']}.json"
             for row in logs]
    if any(path.exists() for path in names):
        raise ValueError("Output exists, use a new directory")
    for row, path in zip(logs, names):
        emit(row, path)
    print(f"OK {result['verified']} replays (includes privileged oracle)")
    return 0


def main(args):
    try:
        return execute(args)
    except (KeyError, ValueError, OSError, TypeError, StopIteration, EOFError, IndexError, AttributeError) as exc:
        print(f"RC5: {type(exc).__name__} {exc}", file=sys.stderr)
        return 2
