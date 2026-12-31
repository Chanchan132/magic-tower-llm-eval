"""Build the private RC8 p1 kit from a frozen local bank. No answers, keys or logs."""
import argparse
from pathlib import Path
from zipfile import ZipFile

from magic_tower_eval.rc8.bank import load
from scripts.build_rc7_pilot import ROOT, UNIX, WINDOWS, add
from scripts.build_rc8_pilot import PLAYERS, runtime

ENTRY = r'''import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required.")

from magic_tower_eval.rc8.cli import start
from magic_tower_eval.rc8.pilot import PROVIDERS, choose_scope, installed_player

ROOT = Path(sys.argv[0]).resolve().parent
PREVIOUS = [
    ["codex_cli", "gpt-6.3-astra", "max"],
    ["codex_cli", "gpt-6.2-sol", "max"],
    ["agy_cli", "gemini-4-hydrogen", "xhigh"],
    ["agy_cli", "gemini-helium", "xhigh"],
    ["agy_cli", "gemini-4-neon", "xhigh"],
]


def launch(argv):
    if argv and argv[0] in ("pilot", "claude") and not any(a == "--out" or a.startswith("--out=") for a in argv):
        argv = [*argv, "--out", str(ROOT / "results")]
    return start(argv, default_bank=ROOT / "bank.json")


def select_players():
    players = []
    for line in (ROOT / "players.txt").read_text(encoding="utf-8-sig").splitlines():
        tokens = line.partition("#")[0].split()
        if tokens:
            if (tokens[0] not in PROVIDERS or len(tokens) not in (2, 3)
                    or any(t.startswith("-") or "sk-ant-" in t.lower() for t in tokens)):
                raise ValueError("請檢查 players.txt，每行填 CLI、模型名稱、選填的推理設定。請勿填入金鑰。")
            players.append(tokens)
    if players:
        return players
    print("1　選一個已登入 CLI 的預設模型（預設）")
    print("2　沿用先前四個模型　Astra、Sol、Hydrogen、Helium")
    print("3　上述四個模型加上 Neon")
    choice = input("模型組合　").strip() or "1"
    if choice == "1":
        return [installed_player()]
    if choice in ("2", "3"):
        return PREVIOUS[:4] if choice == "2" else PREVIOUS
    raise ValueError("請選 1、2 或 3。")


def desktop():
    print("RC8 p1　黑塔・昨日的決定　｜　CLI 自動施測")
    print("每局逐回合呼叫模型，會使用 CLI 帳號額度。每題獨立對話。")
    players = select_players()
    args = ["pilot", "--scope", choose_scope()]
    for player in players:
        args.extend(["--player", *player])
    if launch([*args, "--dry-run"]):
        return 2
    if input("確認模型與待測局數，輸入 RUN 開始或續跑，按 Enter 取消　").strip() != "RUN":
        return 0
    for provider in dict.fromkeys(p[0] for p in players):
        PROVIDERS[provider]()
    return launch(args)


try:
    sys.exit(launch(sys.argv[1:]) if sys.argv[1:] else desktop())
except KeyboardInterrupt:
    sys.exit("已取消。已完成的對局可續跑。")
except (OSError, EOFError, RuntimeError, ValueError) as exc:
    sys.exit(str(exc))
'''

CONFIG = PLAYERS.replace("留空時選一個已安裝 CLI 的預設模型。", "留空時可在選單選擇單一 CLI 或先前的四或五個模型。")


def build(target, bank_path):
    bank = load(bank_path)
    bank.audit()
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x") as archive:
        root = "RC8-p1-Host/"
        add(archive, root + "RC8.pyz", runtime(ENTRY))
        add(archive, root + "bank.json", bank_path.read_bytes())
        add(archive, root + "players.txt", CONFIG.encode("utf-8-sig"))
        for name, cmd in (("Run-RC8", "RC8.pyz"), ("Claude-API", "RC8.pyz claude"),
                          ("Check-RC8", "RC8.pyz audit")):
            add(archive, root + name + ".cmd", WINDOWS.replace("RC7.pyz", cmd).replace("\n", "\r\n"))
            add(archive, root + name + ".command", UNIX.replace("RC7.pyz", cmd), executable=True)
        guide = ROOT / "benchmarks/v1.0-RC8/P1-HOST.txt"
        add(archive, root + "README.txt", guide.read_text(encoding="utf-8").encode("utf-8-sig"))
        add(archive, root + "LICENSE", (ROOT / "LICENSE").read_bytes())
    target.chmod(0o600)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.out, args.bank)
