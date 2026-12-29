"""RC7 development CLI. Only run and pilot may start a provider."""
import json
import sys
from pathlib import Path
from secrets import choice
from subprocess import TimeoutExpired

from ..execution import player_options
from ..rc1.protocol import strict_json
from .bank import load
from .cases import CASES, WORLDS
from .game import MODES, Session
from .host import STAGES, batch, report
from .pilot import add_pilot, pilot
from .study import ARMS, certificate, record, reference, verify


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def register(sub):
    configure(sub.add_parser("rc7", help="Black Tower · single-question development pilot"))


def configure(parser):
    parser.set_defaults(func=main)
    sub = parser.add_subparsers(dest="operation", required=True)
    add_pilot(sub.add_parser("pilot", help="Automatically run and score H01/H02, resuming saved replies"))
    run = sub.add_parser("run", help="One fresh model conversation per case")
    run.add_argument("--cases", nargs="+", help="Defaults to H01 H02, or all frozen private questions")
    run.add_argument("--bank", type=Path, help="Certified private p1 folder")
    run.add_argument("--dry-run", action="store_true", help="Plan only. Never call a model")
    run.add_argument("--resume", action="store_true", help="Verify existing games and skip them")
    run.add_argument("--stage", choices=STAGES, default="question",
                     help="question sends exactly one prompt per case. game continues until termination")
    run.add_argument("--world", choices=WORLDS, help="Only for games. Random if omitted")
    run.add_argument("--mode", choices=MODES, default="ask")
    run.add_argument("--out", type=Path, required=True)
    player_options(run)
    for name in ("prompt", "play", "reference"):
        cmd = sub.add_parser(name)
        cmd.add_argument("case", choices=CASES)
        if name != "prompt":
            cmd.add_argument("--world", choices=WORLDS, required=name == "reference")
            cmd.add_argument("--out", type=Path)
        if name == "play":
            cmd.add_argument("--mode", choices=MODES, default="ask")
        if name == "reference":
            cmd.add_argument("--arm", required=True, choices=ARMS)
    for op in ("verify", "report"):
        cmd = sub.add_parser(op)
        cmd.add_argument("--bank", type=Path, help="Certified private p1 folder")
        cmd.add_argument("files", type=Path, nargs="+")
        if op == "report":
            cmd.add_argument("--out", type=Path)
    out = sub.add_parser("audit").add_mutually_exclusive_group()
    out.add_argument("--out", type=Path)
    out.add_argument("--check", type=Path)


def read_logs(files):
    for path in files:
        paths = sorted(path.rglob("*.json")) if path.is_dir() else [path]
        if not paths:
            raise ValueError(f"No RC7 logs in {path}")
        for p in paths:
            value = strict_json(p.read_text(encoding="utf-8"))
            if isinstance(value, list):
                if not value:
                    raise ValueError("Empty RC7 archive")
                yield from value
            else:
                yield value


def main(args):
    try:
        bank = load(args.bank) if getattr(args, "bank", None) else None
        if args.operation == "pilot":
            return pilot(args)
        if args.operation == "run":
            return batch(args, bank)
        if args.operation == "prompt":
            print(Session(CASES[args.case], WORLDS[0]).prompt())
            return 0
        if args.operation == "verify":
            scores = [verify(log, bank) for log in read_logs(args.files)]
            print(dump(scores[0] if len(scores) == 1 else scores), end="")
            return 0
        if args.operation == "report":
            result = report(read_logs(args.files), bank)
        elif args.operation == "audit":
            result = certificate()
            if args.check:
                if args.check.read_text(encoding="utf-8") != dump(result):
                    raise ValueError("RC7 certificate differs from the rebuilt result")
                print(f"Verified {len(CASES)} handoffs x {len(WORLDS)} worlds x {len(ARMS)} references")
                return 0
        elif args.operation == "play":
            session = Session(CASES[args.case], args.world or choice(WORLDS), args.mode)
            while session.game.status == "play":
                print(session.prompt())
                session.submit(input("> "))
            result = record(args.case, session)
        else:
            result = reference(args.case, args.world, args.arm)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            with args.out.open("x", encoding="utf-8", newline="\n") as f:
                f.write(dump(result))
            if args.operation == "report":
                print(args.out)
            else:
                print(dump(result.get("scores", result.get("references"))), end="")
        else:
            print(dump(result), end="")
        return 0
    except TimeoutExpired:
        print("RC7: model CLI timed out. No score for the interrupted case", file=sys.stderr)
    except RuntimeError as exc:
        if "access token could not be refreshed" in str(exc).lower():
            print("RC7: Codex 登入已失效。請在同一台電腦執行 codex login，再啟動施測。未完成題目不計分。", file=sys.stderr)
        else:
            print("RC7:", str(exc), file=sys.stderr)
    except (ValueError, OSError, EOFError, TypeError, KeyError, AttributeError) as exc:
        print("RC7:", str(exc) or "Incomplete game", file=sys.stderr)
    return 2
