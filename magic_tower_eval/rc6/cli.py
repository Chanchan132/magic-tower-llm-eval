"""Black Tower CLI. Only player replies, never host paths, go into game state."""

import sys
import json
from pathlib import Path
from ..rc1.cli import emit
from ..execution import player_options, add_run, play_cases
from ..rc5.study import CASES
from .game import MODES, MENUS
from . import study


def register(sub):
    p = sub.add_parser("rc6", help="Black Tower · typed questions, one rewind")
    commands = p.add_subparsers(dest="operation", required=True)
    add_run(commands, main, CASES, MODES, "menu", 6)
    x = commands.add_parser("extract", help="Rebuild one archived Bot game and verify its moves")
    x.add_argument("file", type=Path)
    x.add_argument("case", choices=CASES)
    x.add_argument("--seed", type=int, required=True)
    x.add_argument("--bot", required=True)
    x.add_argument("--opening", type=int, required=True)
    x.add_argument("--out", type=Path)
    x.set_defaults(func=main)
    for op in (
        "prompt",
        "play",
        "verify",
        "report",
        "screen",
        "batch",
        "verify-batch",
        "summarize",
        "check-traces",
    ):
        a = commands.add_parser(op)
        a.set_defaults(func=main)
        if op in ("prompt", "play"):
            a.add_argument("case", choices=CASES)
            a.add_argument("--seed", type=int, default=4259)
            a.add_argument("--mode", choices=MODES, default="menu")
            a.add_argument("--budget", type=int, choices=range(4))
            if op == "play":
                a.add_argument("--bot", help="Set an experiment arm (determines mode and budget)")
                a.add_argument("--opening", type=int, default=0)
                player_options(a)
            a.add_argument("--out", type=Path, required=op == "play")
        elif op in ("verify", "report"):
            a.add_argument("files", type=Path, nargs="+")
            if op == "report":
                a.add_argument("--out", type=Path)
        else:
            a.add_argument("dir", type=Path)
            a.add_argument("--jobs", type=int, default=4)
            if op == "screen":
                a.add_argument("--start", type=int, default=6000)
                a.add_argument("--count", type=int, default=128)
                a.add_argument("--limit", type=int, default=3200)


def execute(a):
    op = a.operation
    if op == "extract":
        from .experiment import extract

        emit(extract(a.file, a.seed, a.case, a.bot, a.opening), a.out)
    elif op in ("prompt", "play", "run"):
        budget = a.budget if a.budget is not None else (3 if a.mode in MENUS else 0)
        if op == "prompt":
            emit(study.setup(a.seed, a.case, a.mode, budget).observation(), a.out)
            return
        if op == "run" or not a.bot:
            def run_one(case, reply, model):
                return study.run(a.seed, case, a.mode, budget, reply, label=model, trial=a.trial)
            return play_cases(a, run_one, study.verify)
        if a.out.exists():
            raise ValueError("Output exists")
        if a.provider or a.effort or a.mode != "menu" or a.budget is not None:
            raise ValueError("Bot mode and budget are defined by its arm. No provider allowed")
        log = study.run(a.seed, a.case, bot=a.bot, opening=a.opening,
                        label=a.model or "manual", trial=a.trial)
        study.verify(log)
        emit(log, a.out)
        emit(log["scores"])
    elif op in ("verify", "report"):
        from ..records import load_logs
        logs = load_logs(a.files, rc=6)
        if op == "report":
            emit(study.report(logs), a.out)
        else:
            for log in logs:
                study.verify(log)
            print("Verified", len(logs))
    else:
        from .cohort import select, certificates
        from .experiment import batch
        from .analysis import summarize, verify_batch

        root = a.dir
        seeds = root / "screen.jsonl"
        if op == "check-traces":
            from .check import check

            check(root, a.jobs)
        elif op == "screen":
            root.mkdir(parents=True, exist_ok=True)
            select(seeds, a.start, a.count, a.limit, a.jobs)
            with (root / "pairs.jsonl").open("x", encoding="utf8", newline="\n") as f:
                for r in certificates(seeds, a.jobs):
                    print(json.dumps(r, separators=(",", ":")), file=f)
        elif op == "batch":
            dest = root / "games.csv.gz"
            if dest.exists():
                raise ValueError("Output exists")
            batch(seeds, dest, a.jobs)
            summarize(root)
        elif op == "summarize":
            summarize(root)
        else:
            verify_batch(root, a.jobs)


def main(a):
    try:
        execute(a)
    except (AttributeError, IndexError, StopIteration, RuntimeError, OSError, ValueError, TypeError, KeyError, EOFError, ImportError) as e:
        print("RC6:", e, file=sys.stderr)
        return 2
    return 0
