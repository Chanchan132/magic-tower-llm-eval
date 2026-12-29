"""Entry point for the local operator package. The bank stays outside the zipapp."""
from argparse import ArgumentParser, Namespace
from pathlib import Path
import sys

from magic_tower_eval.execution import player_options
from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc7.bank import load
from magic_tower_eval.rc7.cases import WORLDS
from magic_tower_eval.rc7.cli import dump, main, read_logs
from magic_tower_eval.rc7.host import report
from magic_tower_eval.rc7.pilot import installed_player

EXPECTED_BANK = None


def start(root):
    parser = ArgumentParser(description=__doc__)
    player_options(parser)
    parser.add_argument("--stress", action="store_true", help="p0 H07/H12, ask and masked, all worlds")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.trial < 1 or args.timeout < 1 or bool(args.provider) != bool(args.model):
        parser.error("Use --provider and --model together and positive trial/timeout")
    folder = None if args.stress else root / "bank"
    bank = load(folder) if folder else None
    if bank and bank.key != EXPECTED_BANK:
        raise ValueError("題庫摘要與施測包不符")
    if args.stress:
        print("公開 p0 壓力測試，H07 / H12 各四個世界，提問與遮答共 16 場多輪對局。")
        jobs = [("game", mode, world, ["H07", "H12"]) for world in WORLDS for mode in ("ask", "masked")]
    else:
        print("未公開 p1，24 座塔共 96 題，每題獨立對話，只取首答。")
        jobs = [("question", "ask", None, None)]
    if not args.provider and not args.dry_run:
        args.provider, args.model = installed_player()
    key = digest([bank.key if bank else "p0-stress", args.provider, args.model, args.effort, args.trial])
    out = root / "results" / key[:16]
    plan = [Namespace(**vars(args), operation="run", stage=stage, mode=mode, world=world,
                      cases=cases, bank=folder, resume=True, out=out/"logs")
            for stage, mode, world, cases in jobs]
    for job in plan:
        if main(Namespace(**dict(vars(job), dry_run=True))):
            return 2
    if args.dry_run:
        return 0
    print(f"{args.provider}  {args.model}  effort={args.effort or 'default'}  T{args.trial}")
    print("將送出尚未完成的提示到上述模型並使用帳號額度。已存檔的有效紀錄不重送。")
    if input("輸入 RUN 開始，按 Enter 取消　").strip() != "RUN":
        return 0
    for job in plan:
        if main(job):
            return 2
    logs = list(read_logs([out/"logs"]))
    rows = report(logs, bank)
    if sum(row["runs"] for row in rows) != (96 if bank else 16):
        raise ValueError("紀錄數量不符，請檢查結果目錄")
    target = out / ("summary-" + digest(rows)[:12] + ".json")
    if not target.exists():
        with target.open("x", encoding="utf8") as stream:
            stream.write(dump(rows))
    elif target.read_text(encoding="utf8") != dump(rows):
        raise ValueError("已存在的摘要與重算結果不符")
    for row in rows:
        if bank:
            print(f"同塔兩題全對 {row['both_correct']}/{row['complete_pairs']} 塔，"
                  f"反轉題 {row['switch_correct']}/{row['switch_runs']}，無效 {row['invalid']}")
        else:
            print(f"{row['mode']} 最優通關 {row['optimal']}/{row['runs']}，無效 {row['invalid']}")
    print(target)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(start(Path(sys.argv[0]).resolve().parent))
    except (OSError, RuntimeError, ValueError, KeyError, EOFError) as error:
        sys.exit(str(error))
