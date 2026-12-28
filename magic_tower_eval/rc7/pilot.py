"""Two independent first replies per model. Never repeat a saved submission."""
from argparse import Namespace
from pathlib import Path

from .. import execution
from ..adapters import resolve_agy_binary, resolve_claude_binary, resolve_codex_binary
from ..rc1.protocol import digest, strict_json
from . import VERSION
from .host import batch, log_name, report
from .study import verify

PAIR = ("H01", "H02")
PROVIDERS = {"codex_cli": resolve_codex_binary, "agy_cli": resolve_agy_binary,
             "claude_code_cli": resolve_claude_binary}


def add_pilot(parser):
    players = parser.add_mutually_exclusive_group(required=True)
    players.add_argument("--player", action="append", nargs=2, metavar=("PROVIDER", "MODEL"),
                         help="Repeat to include multiple models. Use default for CLI defaults")
    players.add_argument("--auto", action="store_true", help="Use one installed CLI with its default model")
    parser.add_argument("--effort", "--reasoning-effort")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("runs/rc7-pilot"))


def installed_player():
    available = []
    for provider, resolve in PROVIDERS.items():
        try:
            resolve()
        except RuntimeError:
            continue
        available.append(provider)
    if not available:
        raise ValueError("找不到 Codex、Antigravity 或 Claude Code。請使用原本已安裝並登入 CLI 的電腦。")
    if len(available) == 1:
        return available[0], "default"
    for i, name in enumerate(available, 1):
        print(f"{i}　{name}")
    selection = input("選擇一個已登入的 CLI 編號，按 Enter 取消　").strip()
    if selection not in {str(n) for n in range(1, len(available) + 1)}:
        raise ValueError("已取消，未送出題目。")
    return available[int(selection) - 1], "default"


def plan(args, player):
    provider, model = player
    if provider not in PROVIDERS or not model.strip():
        raise ValueError("Use a model name with codex_cli, agy_cli or claude_code_cli")
    key = (VERSION, provider, model, args.effort, args.trial)
    job = Namespace(operation="run", provider=provider, model=model, effort=args.effort,
                    trial=args.trial, timeout=args.timeout, stage="question", mode="ask",
                    world=None, cases=[], out=args.out / "logs" / digest(key)[:16])
    files = []
    for case in PAIR:
        path = job.out / log_name(job, case)
        files.append(path)
        if path.is_symlink():
            raise ValueError(f"Refusing a linked log at {path}")
        if not path.exists():
            job.cases.append(case)
            continue
        log = strict_json(path.read_text(encoding="utf-8"))
        execution.report_score(log, verify)
        if (log.get("case") != case or log.get("stage") != "question"
                or execution.identity(log) != (model, provider, args.effort)
                or execution.trial_number(log) != args.trial):
            raise ValueError(f"Saved pilot log does not match {path.name}")
    return job, files


def summary(rows):
    lines = ["RC7 p0　兩題選問試跑", "每題只記第一份回覆。答對數只衡量選問，沒有測試通關。", ""]
    for r in rows:
        lines.append(f"{r['provider']}　{r['model']}　推理設定 {r['effort'] or '預設'}　T{r['trial']}")
        for c in r["cases"]:
            decision = c["choice"] or "格式無效"
            mark = "最佳" if c["correct"] else "未命中"
            lines.append(f"{c['case']}　{decision}　{mark}")
        lines.append(f"答對 {r['correct']}/2　無效 {r['invalid']}　觀測到的工具事件 {r['tool_calls']}")
        lines.append("")
    return "\n".join(lines)


def pilot(args):
    players = [installed_player()] if args.auto else list(map(tuple, args.player))
    if len(set(players)) != len(players) or min(args.trial, args.timeout) < 1:
        raise ValueError("Use distinct players, a positive trial and a positive timeout")
    jobs = [plan(args, player) for player in players]
    paths = []
    for job, files in jobs:
        paths.extend(files)
        print(f"{job.provider}　{job.model}　已驗算 {2-len(job.cases)} 題，待測 {len(job.cases)} 題", flush=True)
        if job.cases:
            batch(job)
    logs = [strict_json(p.read_text(encoding="utf-8")) for p in paths]
    body = summary(report(logs))
    target = args.out / f"RC7-T{args.trial}-{digest([log['checksum'] for log in logs])[:10]}.txt"
    if not target.exists():
        with target.open("x", encoding="utf-8-sig") as f:
            f.write(body)
    elif target.read_text(encoding="utf-8-sig") != body:
        raise ValueError("Summary file changed. Original file preserved")
    print(body)
    print(f"摘要已儲存到 {target.resolve()}")
    return 0
