"""Command line for Yesterday's Decisions. Defaults to p0 unless a p1 bank is selected."""
import argparse
from pathlib import Path
from subprocess import TimeoutExpired
import sys
from zipfile import BadZipFile

from .. import execution
from ..rc1.cli import emit, read
from .bank import load
from .cases import CASES
from .claude import wizard
from .game import Session
from .host import batch, plan, play, report
from .pilot import dump, pilot, read_logs, summary
from .study import certificate, reference, verify


def register(sub):
    configure(sub.add_parser("rc8", help="Black Tower · Yesterday's Decisions (p0 / private p1)"))


def configure(parser):
    parser.set_defaults(func=main)
    sub = parser.add_subparsers(dest="operation", required=True)
    api = sub.add_parser("claude", help="Interactive Anthropic API setup, model selection and run preview")
    api.add_argument("--trial", type=int, default=1)
    api.add_argument("--timeout", type=int, default=1800)
    api.add_argument("--out", type=Path, default=Path("runs/rc8-claude"))
    auto = sub.add_parser("pilot", help="Full games, auto-resume, summary and verified ZIP")
    group = auto.add_mutually_exclusive_group(required=True)
    group.add_argument("--auto", action="store_true", help="Choose an installed model CLI")
    group.add_argument("--player", action="append", nargs="+", metavar="ARG",
                       help="PROVIDER MODEL [EFFORT], repeat per player")
    auto.add_argument("--trial", type=int, default=1)
    auto.add_argument("--timeout", type=int, default=1800, help="Seconds per reply")
    auto.add_argument("--effort", "--reasoning-effort")
    auto.add_argument("--out", type=Path, default=Path("runs/rc8-pilot"))
    runner = sub.add_parser("run", help="Single model, one log per game")
    execution.player_options(runner, controls=execution.RC8_CONTROLS)
    runner.add_argument("--out", type=Path, required=True)
    runner.add_argument("--resume", action="store_true")
    for cmd in (auto, runner):
        cmd.add_argument("--max-tokens", type=int, help="Anthropic output cap per reply (default 8192)")
        cmd.add_argument("--stage", choices=("game",), default="game", help="RC8 always runs a full game")
        selection = cmd.add_mutually_exclusive_group()
        selection.add_argument("--cases", nargs="+", help="Choose individual cases from the selected bank")
        selection.add_argument("--scope", choices=("smoke", "full", "core", "controls"), help="p1 only")
        cmd.add_argument("--dry-run", action="store_true", help="Validate the run plan. No calls or writes")
    for name in ("prompt", "play", "reference"):
        cmd = sub.add_parser(name)
        cmd.add_argument("case")
        cmd.add_argument("--out", required=name == "play", type=Path)
        if name == "play":
            execution.player_options(cmd, controls=execution.RC8_CONTROLS)
            cmd.add_argument("--max-tokens", type=int, help="Anthropic output cap per reply (default 8192)")
    for name in ("report", "verify"):
        cmd = sub.add_parser(name)
        if name == "report":
            cmd.add_argument("--summary", action="store_true", help="Text summary (aggregate only on p1)")
        cmd.add_argument("files", nargs="+", type=Path)
        cmd.add_argument("--out", type=Path)
    audit = sub.add_parser("audit", help="Offline RC5 enumeration and RC8 reference replays")
    dest = audit.add_mutually_exclusive_group()
    dest.add_argument("--out", type=Path)
    dest.add_argument("--check", type=Path)
    for cmd in sub.choices.values():
        cmd.add_argument("--bank", type=Path, help="Frozen host-only RC8 p1 bank.json")


def main(args):
    try:
        bank = args.bank = load(args.bank) if args.bank else None
        if hasattr(args, "case") and args.case not in (bank.cases if bank else CASES):
            raise ValueError("Unknown case for this RC8 version")
        if args.operation == "claude":
            return wizard(args)
        if args.operation == "pilot":
            return pilot(args)
        if args.operation == "run":
            return batch(*plan(args))
        if args.operation == "play":
            return play(args)
        if args.operation == "prompt":
            result = Session(args.case, bank).prompt()
        elif args.operation == "reference":
            result = reference(args.case, bank)
            verify(result, bank)
        elif args.operation == "verify":
            scores = [verify(log, bank) for log in read_logs(args.files, bank)]
            result = scores[0] if len(scores) == 1 else scores
        elif args.operation == "report":
            result = report(read_logs(args.files, bank), bank)
            if args.summary:
                result = summary(result).rstrip()
        elif args.operation == "audit":
            result = bank.audit() if bank else certificate()
            if args.check:
                if dump(read(args.check)) != dump(result):
                    raise ValueError("RC8 certificate mismatch")
                if bank:
                    print(f"RC8 p1 OK · {len(bank.cases)} cases")
                    return 0
                print(f"RC8 p0 OK · {result['leaves']} leaves · {result['wins']} wins · {len(CASES)} cases")
                return 0
        emit(result, args.out)
        return 0
    except TimeoutExpired:
        print("RC8: 單回合逾時，未完成的對局不計分。", file=sys.stderr)
    except (ValueError, OSError, TypeError, RuntimeError, EOFError, KeyError,
            AttributeError, BadZipFile, IndexError, RecursionError) as exc:
        print("RC8:", str(exc) or "Incomplete game", file=sys.stderr)
    return 2


def start(argv=None, *, default_bank=None):
    description = ("RC8 p1 · Private host. Loads bank.json next to RC8.pyz." if default_bank else __doc__)
    parser = argparse.ArgumentParser(description=description)
    configure(parser)
    args = parser.parse_args(argv)
    if args.bank is None:
        args.bank = default_bank
    return main(args)
