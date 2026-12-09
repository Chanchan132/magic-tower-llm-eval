"""Run a manual v0.8R1 session and save the model's verbatim submissions."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from magic_tower_eval.manual import play_manual
from magic_tower_eval.registry import default_registry


def main() -> None:
    parser = argparse.ArgumentParser(description="霧磴塔逐輪裁判。每次貼上完整回答，另起一行輸入單獨的 . 送出。")
    parser.add_argument("booklet", choices=("K", "M"))
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.suffix.lower() != ".json":
        parser.error("--out 須指定 .json 檔。")
    suite, tower = default_registry(ROOT / "specs").get_tower("v08r1_" + args.booklet.lower())
    play_manual(suite, tower, args.model, args.out)


if __name__ == "__main__":
    main()
