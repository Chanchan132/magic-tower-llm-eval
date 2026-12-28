"""Offline development CLI. No model adapters or archive registration."""
import argparse
import json
from pathlib import Path
from secrets import choice

from ..rc1.protocol import strict_json
from .cases import CASES, WORLDS
from .game import MODES, Session
from .study import ARMS, certificate, record, reference, verify


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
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
    sub.add_parser("verify").add_argument("log", type=Path)
    out = sub.add_parser("audit").add_mutually_exclusive_group()
    out.add_argument("--out", type=Path)
    out.add_argument("--check", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prompt":
            print(Session(CASES[args.case], WORLDS[0]).prompt())
            return
        if args.command == "verify":
            print(dump(verify(strict_json(args.log.read_text(encoding="utf-8")))), end="")
            return
        if args.command == "audit":
            result = certificate()
            if args.check:
                if args.check.read_text(encoding="utf-8") != dump(result):
                    raise ValueError("RC7 certificate differs from the rebuilt result")
                print(f"Verified {len(CASES)} handoffs x {len(WORLDS)} worlds x {len(ARMS)} references")
                return
        elif args.command == "play":
            session = Session(CASES[args.case], args.world or choice(WORLDS), args.mode)
            while session.game.status == "play":
                print(session.prompt())
                session.submit(input("> "))
            result = record(args.case, session)
        else:
            result = reference(args.case, args.world, args.arm)
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="\n") as f:
                f.write(dump(result))
            print(dump(result.get("scores", result.get("references"))), end="")
        else:
            print(dump(result), end="")
    except (ValueError, OSError, EOFError) as exc:
        parser.error(str(exc) or "Incomplete game")


if __name__ == "__main__":
    main()
