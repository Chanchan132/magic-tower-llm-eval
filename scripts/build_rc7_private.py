"""Build a private operator kit from a certified folder. Never publish this ZIP."""
import argparse
from pathlib import Path
from zipfile import ZipFile

from magic_tower_eval.rc7.bank import load
from .build_rc7_pilot import ROOT, UNIX, WINDOWS, add, runtime

GUIDE = """RC7 p1 主持人專用
請保密整個資料夾，含 bank、答案與 results，勿貼入模型或上傳公開倉庫。
需要 Python 3.11 以上及已登入的 Codex、Antigravity 或 Claude Code CLI。
解壓縮後，Windows 雙擊 Run-P1.cmd，macOS 雙擊 Run-P1.command。
Linux 或終端機使用 python3 P1.pyz。Windows 可用 py -3 代替 python3。
確認帳號設定與費用，輸入 RUN 才會開始。先檢查 96 題只需執行
python3 P1.pyz --dry-run

正式比較請明確固定模型和預算。把 default 換成實際模型代號。
python3 P1.pyz --provider codex_cli --model default --effort high --trial 1
python3 P1.pyz --provider agy_cli --model default --effort high --trial 1

每題首答獨立計分，無效答案保留。主成績為反轉題同塔兩題全對的塔數除以 24。
四個可能世界共用同一題，不能當成四份獨立首答。另有 48 題對照，最佳選問有並列。
results 下每組模型、預算和試次有獨立目錄。摘要與逐題檔案分開存放。
中斷後用相同參數續跑。已存檔會先驗證，未寫入的對話可能再次產生用量。
使用 default 時若 CLI 設定已變，請指定明確模型或換試次。
僅將當前公開盤面交給模型。正式施測請隔離模型工作目錄與主持人檔案。
工具事件會中止計分。事件稽核本身無法證明模型從未存取外部資料。

選配的 p0 公開壓力測試會另外進行 16 場多輪遊戲，費用可能很高。
python3 P1.pyz --stress --dry-run
python3 P1.pyz --stress --provider codex_cli --model default --effort medium
兩組首題相同，模型分開作答。請先比對兩組選問，勿把選問不同的差距全歸因於遮答。
不要將這組結果併入 p1。Codex 多輪用量按每場最後累積值，agy 按已記錄增量。
"""


def build(folder, target):
    bank = load(folder)
    entry = (ROOT/"scripts/rc7_private_runner.py").read_text(encoding="utf8")
    entry = entry.replace("EXPECTED_BANK = None", f"EXPECTED_BANK = {bank.key!r}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, "x") as archive:
        def put(name, data, executable=False):
            add(archive, "RC7-p1/" + name, data, executable)
        put("P1.pyz", runtime(entry))
        put("Run-P1.cmd", WINDOWS.replace("RC7.pyz", "P1.pyz").replace("\n", "\r\n"))
        put("Run-P1.command", UNIX.replace("RC7.pyz", "P1.pyz"), True)
        put("README.txt", GUIDE.encode("utf-8-sig"))
        put("LICENSE", (ROOT/"LICENSE").read_bytes())
        for name in ("plan", "bank", "freeze", "keys", "audit"):
            put("bank/"+name+".json", (folder/(name+".json")).read_bytes())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    build(args.folder, args.out)
