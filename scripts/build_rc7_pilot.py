"""Build the RC7 model pilot as a self-contained Python zipapp with desktop launchers."""
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
# Include only runtime modules. No saved answers, settings, credentials or logs.
MODULES = {
    "": "__init__ adapters engine execution registry schema",
    "rc1": "__init__ cli engine protocol study",
    "rc5": "__init__ engine game oracle",
    "rc7": "__init__ __main__ analysis bank cases cli game host pilot study",
}

ENTRY = """import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Python 3.11 or newer is required.")
from magic_tower_eval.rc7.cli import configure, main
import argparse

parser = argparse.ArgumentParser(prog="RC7.pyz")
configure(parser)
args = sys.argv[1:]
if not args:
    print("RC7 p0　使用已登入的模型 CLI，每題一個新對話，最多兩次首答。會使用該帳號的額度。", flush=True)
    args = ["pilot", "--auto", "--out", str(Path(sys.argv[0]).resolve().parent / "results")]
sys.exit(main(parser.parse_args(args)))
"""

WINDOWS = r"""@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
where py >nul 2>&1
if errorlevel 1 (
  python -I -X utf8 RC7.pyz
) else (
  py -3 -I -X utf8 RC7.pyz
)
set "status=%errorlevel%"
popd
pause
exit /b %status%
"""

UNIX = """#!/bin/sh
cd "$(dirname "$0")" || exit 1
python3 -I -X utf8 RC7.pyz
status=$?
printf '\\nPress Enter to close '
read -r answer
exit "$status"
"""

README = """RC7 p0　黑塔・最後一問｜兩題自動施測

先解壓縮，使用有 Python 3.11 以上版本、已安裝並登入模型 CLI 的電腦。
支援 Codex、Antigravity、Claude Code。瀏覽器登入狀態與 CLI 可能不同。

Windows　雙擊 Run-RC7.cmd
macOS　雙擊 Run-RC7.command，或在終端機執行 sh Run-RC7.command
Linux　於解壓後的資料夾執行 python3 -I -X utf8 RC7.pyz

啟動後會使用 CLI 帳號額度。只有一個 CLI 時直接使用它的預設模型。
有多個 CLI 時選一個已登入的編號。每題只送一次玩家可見的文字，採獨立對話。
請勿把這份壓縮檔、程式或結果上傳給受測模型。

結果在 results 資料夾。RC7-T1- 開頭的文字檔是可分享的成績摘要。
logs 內有原始回覆與計時，請先檢查內容再決定是否分享。
這是兩題首答測試，沒有測量實際通關率。default 是 CLI 的模型設定名稱。
重新啟動會驗算並跳過已經存檔的題目。若在存檔前中斷，重試可能再消耗額度。
登入失效請先在本機重新登入相應的 CLI，例如 codex login，然後重開啟動檔。
如果出現工具事件，紀錄保留供稽核並停止計分。請檢查 CLI 設定後另開試次。

進階操作

下面的 pilot 與 run 會呼叫模型。Windows 可將 python3 換成 py -3。
自選模型時，將 default 替換成該 CLI 實際接受的模型名稱。可重複 --player。
同一個 default 設定若已換成其他模型，請使用明確名稱或更換 --trial。

python3 RC7.pyz pilot --player codex_cli default --player claude_code_cli default --out results
python3 RC7.pyz pilot --player agy_cli default --trial 2 --out results
python3 RC7.pyz verify results/logs
python3 RC7.pyz report results/logs

完整對局需要多次呼叫，請自行決定是否另外啟動。
python3 RC7.pyz run --stage game --provider codex_cli --model default --out games
python3 RC7.pyz report games

所有原始碼都在 RC7.pyz，可用 ZIP 閱讀器開啟。使用 Apache 2.0 授權。
"""


def add(archive, name, data, executable=False):
    info = ZipInfo(name)
    info.create_system = 3
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def runtime(entry=ENTRY):
    app = BytesIO()
    with ZipFile(app, "w") as archive:
        add(archive, "__main__.py", entry)
        for folder, modules in MODULES.items():
            for module in modules.split():
                name = Path("magic_tower_eval") / folder / (module + ".py")
                add(archive, name.as_posix(), (ROOT / name).read_bytes())
    return app.getvalue()


def build(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x") as archive:
        add(archive, "RC7-Auto/RC7.pyz", runtime())
        add(archive, "RC7-Auto/Run-RC7.cmd", WINDOWS.replace("\n", "\r\n"))
        add(archive, "RC7-Auto/Run-RC7.command", UNIX, executable=True)
        add(archive, "RC7-Auto/README.txt", README.encode("utf-8-sig"))
        add(archive, "RC7-Auto/LICENSE", (ROOT / "LICENSE").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    build(parser.parse_args().out)
