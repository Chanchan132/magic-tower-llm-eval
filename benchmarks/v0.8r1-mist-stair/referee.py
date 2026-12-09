"""Run a manual v0.8R1 session and save the model's verbatim submissions."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from magic_tower_eval.engine import Session
from magic_tower_eval.registry import default_registry


def main() -> None:
    parser = argparse.ArgumentParser(description="霧磴塔逐輪裁判。每次貼上完整回答，另起一行輸入單獨的 . 送出。")
    parser.add_argument("booklet", choices=("K", "M"))
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.suffix.lower() != ".json":
        parser.error("--out 須指定 .json 檔。")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    suite, tower = default_registry(ROOT / "specs").get_tower("v08r1_" + args.booklet.lower())
    session = Session(suite, tower, args.model, allow_markdown=True)
    print("主持人：將裁判題面貼給模型。貼回其完整回答，另起一行只輸入 . 送出。", file=sys.stderr)
    # Reserve the name before the first turn so existing evidence cannot be overwritten.
    with args.out.open("x", encoding="utf-8") as log:
        try:
            print(session.current_prompt(), flush=True)
            lines = []
            for line in sys.stdin:
                if line.rstrip("\r\n") != ".":
                    lines.append(line)
                    continue
                session.submit("".join(lines).rstrip("\r\n"))
                lines.clear()
                print(session.current_prompt(), flush=True)
                if session.closed:
                    break
        finally:
            json.dump(session.to_dict(), log, ensure_ascii=False, indent=2)
            log.write("\n")
    print(f"{'已結束' if session.closed else '未完局'}，紀錄已存至 {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
