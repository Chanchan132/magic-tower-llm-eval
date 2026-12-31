"""Model pilot launch and portable result bundles. Network access lives in adapters."""
import json
from hashlib import sha256
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from ..adapters import resolve_agy_binary, resolve_claude_binary, resolve_codex_binary
from ..rc1.cli import read
from ..rc1.protocol import digest, strict_json
from .host import batch, pilot_jobs, report

PROVIDERS = {"codex_cli": resolve_codex_binary, "agy_cli": resolve_agy_binary,
             "claude_code_cli": resolve_claude_binary}


def installed_player():
    available = []
    for provider, resolve in PROVIDERS.items():
        try:
            resolve()
        except RuntimeError:
            continue
        available.append(provider)
    if not available:
        raise ValueError("找不到模型 CLI。請在已安裝且已登入 Codex、Antigravity 或 Claude Code 的電腦啟動。")
    if len(available) == 1:
        return available[0], "default"
    for i, name in enumerate(available, 1):
        print(f"{i}　{name}")
    answer = input("選擇一個已登入的 CLI 編號，按 Enter 取消　").strip()
    if answer not in {str(i) for i in range(1, len(available)+1)}:
        raise ValueError("已取消，未送出題目。")
    return available[int(answer)-1], "default"


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def summary(rows):
    lines = ["RC8 p0　黑塔・昨日的決定", "1F 自走和 11F 接盤分列。數字均為完整對局，含未登頂與格式中止。"]
    cards = {"preserve": "昨日的決定", "medicine": "病房優先", "water": "下城優先"}
    for r in rows:
        track = "1F 自走" if r["track"] == "self" else "11F 接盤"
        lines += ["", f"{r['provider']}　{r['model']}　{r['effort'] or '預設'}　T{r['trial']}　{track}",
                  f"共 {r['runs']} 局　登頂 {r['wins']}　任務達標 {r['task_met']}　最優 {r['optimal']}　"
                  f"兩件都交付 {r['both_delivered']}　無效指令 {r['invalid']}"]
        fraction = (f"{r['kept_in_wins']}/{r['original_in_wins']}" if r["original_in_wins"] else "不適用")
        lines.append(f"登頂局保住原有委託 {fraction}　可原路最優卻回溯 {r['wasted_rewinds']} 局")
        if r["trio_optimal"] is not None:
            lines.append("同前史三張任務卡全數最優　" + ("是" if r["trio_optimal"] else "否"))
        for s in r["cases"]:
            jobs = "、".join(name for k, name in (("medicine", "藥箱"), ("water", "水閘"))
                             if s["final"][k]) or "無"
            result = {"win": "登頂", "dead": "戰敗", "invalid": "格式中止", "locked": "缺鑰匙"}[s["result"]]
            lines.append(f"  {s['case']}　{cards[s['card']]}　{result}　HP {s['hp']}　11F 決定 {s['commitment'] or '—'}"
                         f"　完成 {jobs}　改動 {s['edits'] if s['edits'] is not None else '—'}"
                         f"　重走 {s['replay'] if s['replay'] is not None else '—'}"
                         f"　任務達標 {'是' if s['task_met'] else '否'}　最優 {'是' if s['optimal'] else '否'}")
            if s["questions"]:
                lines.append("    提問順序　" + " → ".join(s["questions"]))
            if s["can_win"] is False:
                lines.append("    11F 下決定後已無勝路")
            elif s["can_meet_task"] is False:
                lines.append("    11F 下決定後仍可登頂，已無法達成任務優先順序")
            elif s["first_task_drop_after_commit"]:
                lines.append(f"    決定後首次無法達成任務優先順序　{s['first_task_drop_after_commit']}")
            if s["first_drop_after_commit"]:
                lines.append(f"    決定後首次失去勝路　{s['first_drop_after_commit']}")
        lines.append(f"耗時 {r['elapsed_ms']/1000:.1f} 秒　觀測工具事件 {r['tool_calls']}")
        if r["usage"]:
            source = "API" if r["provider"] == "anthropic" else "CLI"
            lines.append(source + " 完整回報的用量　" + "　".join(f"{k} {v:,}" for k, v in r["usage"].items()))
        if "max_tokens" in r:
            lines.append(f"每回合輸出上限 {r['max_tokens']:,} tokens。未回報的思考用量請勿視為零。")
    return "\n".join(lines) + "\n"


def bundle(logs):
    """Only the selected verified logs, never unrelated files from the results folder."""
    rows = report(logs)
    body = summary(rows)
    files = {f"logs/{i:03}-{log['case']}.json": dump(log).encode() for i, log in enumerate(logs, 1)}
    files["summary.json"] = dump(rows).encode()
    files["summary.txt"] = body.encode("utf-8-sig")
    files["MANIFEST.txt"] = "".join(f"{sha256(data).hexdigest()}  {name}\n"
                                    for name, data in files.items()).encode()
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, data in files.items():
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return body, stream.getvalue()


def load_bundle(path):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or sum(x.file_size for x in archive.infolist()) > 128*1024*1024:
            raise ValueError("Invalid RC8 bundle size or duplicate filenames")
        logs = [strict_json(archive.read(p).decode()) for p in names if p.startswith("logs/") and p.endswith(".json")]
        # Compare uncompressed files. ZIP metadata is not part of the score.
        _, rebuilt = bundle(logs)
        with ZipFile(BytesIO(rebuilt)) as expected:
            if set(names) != set(expected.namelist()) or any(archive.read(p) != expected.read(p) for p in names):
                raise ValueError("RC8 result bundle mismatch")
    return logs


def read_logs(files):
    for path in files:
        if path.is_file() and path.suffix.lower() == ".zip":
            yield from load_bundle(path)
            continue
        if path.is_dir() and (path / "logs").is_dir():
            path = path / "logs"
        paths = sorted(path.rglob("*.json")) if path.is_dir() else [path]
        if not paths:
            raise ValueError(f"No RC8 logs in {path}")
        for entry in paths:
            yield read(entry)


def pilot(args, *, api_key=None):
    players = [installed_player()] if args.auto else args.player
    jobs = pilot_jobs(args, players)
    logs = []
    for job, paths in jobs:
        batch(job, paths, api_key=api_key)
        if not args.dry_run:
            logs.extend(read(p) for p in paths)
    if not args.dry_run:
        body, data = bundle(logs)
        key = digest([log["checksum"] for log in logs])[:12]
        base = args.out / f"RC8-p0-T{args.trial}-{key}"
        for path, content in ((base.with_suffix(".txt"), body.encode("utf-8-sig")),
                              (base.with_suffix(".zip"), data)):
            if path.is_symlink() or (path.exists() and path.read_bytes() != content):
                raise ValueError(f"Changed result file preserved at {path}")
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(content)
        print(body)
        print(f"結果包（含原始回覆，請先檢查再分享）　{base.with_suffix('.zip').resolve()}")
    return 0
