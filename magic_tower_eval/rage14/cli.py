"""CLI for player prompts, interactive play, replay and local paired bots."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import secrets
import sys

from .bots import BOTS, Bot
from .engine import CASES, Run, verify
from .study import check, sweep


def register(sub: argparse._SubParsersAction) -> None:
    root = sub.add_parser("rage14", help="v0.14 prototype: paired Rage Tower")
    ops = root.add_subparsers(dest="operation", required=True)
    root.set_defaults(func=execute)
    ops.add_parser("prompt", help="Print the common 1F opening only")
    play = ops.add_parser("play", help="Play from 1F with a human, model relay or scripted bot")
    play.add_argument("case", choices=CASES)
    play.add_argument("--bot", choices=BOTS)
    play.add_argument("--model", default="manual")
    play.add_argument("--seed", type=int, help="Host only. Defaults to a fresh hidden seed")
    play.add_argument("--out", type=Path, required=True)
    audit = ops.add_parser("audit", help="Verify one completed game by replay")
    audit.add_argument("path", type=Path)
    for name, help_text in (("check", "Host only: exact bounds, ablations and hit interventions"),
                            ("bots", "Paired replay sweep of seven policies")):
        op = ops.add_parser(name, help=help_text)
        op.add_argument("--out", type=Path, help="Save results to a NEW JSON file")
        if name == "bots":
            op.add_argument("--start", type=int, default=0)
            op.add_argument("--count", type=int, default=1000, help="Seeds per case and bot")
            op.add_argument("--csv", type=Path, help="Optional NEW per-game CSV")


def dump(obj, path=None):
    text = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2)
    if path is None:
        print(text)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as f:
            f.write(text + "\n")


def play(args):
    seed = secrets.randbits(63) if args.seed is None else args.seed
    bot = Bot(args.bot) if args.bot else None
    run = Run(args.case, seed, f"bot/{bot.name}" if bot else args.model)
    g = run.game
    while not g.outcome:
        if bot:
            cmd = bot.act(g.state, g.visible)
        else:
            print(run.observation(), flush=True)
            cmd = input()
        run.submit(cmd)
    data = run.log()
    errors, scores = verify(data)
    if errors:
        raise ValueError(errors)
    dump(data, args.out)
    dump({"scores": scores, "last_fights": g.trace[-1]["fights"] if g.trace else []})


def execute(args: argparse.Namespace) -> int:
    try:
        if getattr(args, "out", None) is not None:
            if args.out.suffix.lower() != ".json" or args.out.exists():
                raise ValueError("--out requires a new .json path")
        op = args.operation
        if op == "prompt":
            print(Run("K", 0, "preview").observation())
        elif op == "play":
            play(args)
        elif op == "audit":
            errors, scores = verify(json.loads(args.path.read_text(encoding="utf-8-sig")))
            if errors:
                raise ValueError(errors)
            dump(scores)
        elif op == "check":
            dump(check(), args.out)
        elif op == "bots":
            if args.csv:
                if args.csv.suffix.lower() != ".csv":
                    raise ValueError("--csv requires a new .csv path")
                args.csv.parent.mkdir(parents=True, exist_ok=True)
                with args.csv.open("x", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(("case", "bot", "seed", "outcome", "hp", "rewinds",
                                     "hero_hits_at_15", "rage_counters", "boss_crits"))
                    data = sweep(args.start, args.count, record=writer.writerow)
            else:
                data = sweep(args.start, args.count)
            dump(data, args.out)
        return 0
    except (ValueError, OSError, EOFError) as exc:
        print(f"rage14: {exc or 'incomplete input'}", file=sys.stderr)
        return 1
