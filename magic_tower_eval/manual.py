"""Run an interactive referee from a declared suite and preserve the submitted text."""
import json
import sys
from pathlib import Path

from .engine import Session
from .schema import SuiteSpec, TowerSpec


def play_manual(suite: SuiteSpec, tower: TowerSpec, model: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    session = Session(suite, tower, model, allow_markdown=True)
    print("主持人：將裁判題面貼給模型。貼回其完整回答，另起一行只輸入 . 送出。", file=sys.stderr)
    # Reserve the name before the first turn so existing evidence cannot be overwritten.
    with out.open("x", encoding="utf-8") as log:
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
    print(f"{'已結束' if session.closed else '未完局'}，紀錄已存至 {out}", file=sys.stderr)
