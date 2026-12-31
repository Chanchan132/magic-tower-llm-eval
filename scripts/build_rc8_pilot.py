"""Build the stand-alone public RC8 referee. Never glob a workspace or a bank."""
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from scripts.build_rc7_pilot import ROOT, UNIX, WINDOWS, add

MODULES = {
    "": "__init__ adapters engine execution registry schema",
    "rc1": "__init__ cli engine protocol study",
    "rc5": "__init__ engine game oracle",
    "rc6": "__init__ game",
    "rc8": "__init__ analysis bank cases claude cli game host pilot study",
}

ENTRY = r'''import sys
from pathlib import Path
if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required.")
from magic_tower_eval.rc8.cli import start
from magic_tower_eval.rc8.pilot import installed_player

def desktop():
    root = Path(sys.argv[0]).resolve().parent
    launch = ["pilot", "--out", str(root / "results")]
    config = root / "players.txt"
    if config.is_file():
        for line in config.read_text(encoding="utf-8-sig").splitlines():
            tokens = line.partition("#")[0].split()
            if tokens:
                if len(tokens) not in (2, 3) or any(word.startswith("-") for word in tokens):
                    raise ValueError("請檢查 players.txt，每行填 CLI、模型名稱、選填的推理設定。")
                launch.extend(["--player", *tokens])
    print("RC8 p0　每個模型 5 局完整遊戲，逐回合呼叫，會使用 CLI 帳號額度。", flush=True)
    if "--player" not in launch:
        launch.extend(["--player", *installed_player()])
    if start([*launch, "--dry-run"]):
        return 2
    if input("輸入 RUN 開始或續跑，按 Enter 取消　").strip() != "RUN":
        return 0
    return start(launch)

try:
    sys.exit(start() if sys.argv[1:] else desktop())
except (OSError, EOFError, RuntimeError, ValueError) as exc:
    sys.exit(str(exc))
'''

CLAUDE_ENTRY = r'''import sys
from pathlib import Path
if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required.")
from magic_tower_eval.rc8.cli import start

root = Path(sys.argv[0]).resolve().parent
try:
    sys.exit(start(sys.argv[1:] or ["claude", "--out", str(root / "results")]))
except KeyboardInterrupt:
    sys.exit("已取消，已完成的對局可續跑。")
'''

PLAYERS = """# 每行一個受測模型。取消行首的 # 才會啟用。留空時選一個已安裝 CLI 的預設模型。
# 格式為 CLI 模型名稱 推理設定，最後一欄可省略。不要填金鑰、帳號或密碼。
# 可用同一家 CLI 的多個模型，請將 default 換成該 CLI 接受的實際模型名稱。
# codex_cli default
# agy_cli default
# claude_code_cli default
"""


def runtime(entry=ENTRY):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as app:
        add(app, "__main__.py", entry)
        for folder, modules in MODULES.items():
            for module in modules.split():
                name = Path("magic_tower_eval") / folder / (module + ".py")
                add(app, name.as_posix(), (ROOT / name).read_bytes())
    return buffer.getvalue()


def build(target, *, claude_api=False):
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x") as archive:
        root = "RC8-Claude-API/" if claude_api else "RC8-Auto/"
        add(archive, root+"RC8.pyz", runtime(CLAUDE_ENTRY if claude_api else ENTRY))
        add(archive, root+"Run-RC8.cmd", WINDOWS.replace("RC7.pyz", "RC8.pyz").replace("\n", "\r\n"))
        add(archive, root+"Run-RC8.command", UNIX.replace("RC7.pyz", "RC8.pyz"), executable=True)
        if not claude_api:
            add(archive, root+"players.txt", PLAYERS.encode("utf-8-sig"))
        guide = ROOT / "benchmarks/v1.0-RC8" / ("CLAUDE-API.txt" if claude_api else "QUICKSTART.txt")
        add(archive, root+"README.txt", guide.read_text(encoding="utf-8").encode("utf-8-sig"))
        add(archive, root+"LICENSE", (ROOT / "LICENSE").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--claude-api", action="store_true", help="Start directly in the Claude API wizard")
    args = parser.parse_args()
    build(args.out, claude_api=args.claude_api)
