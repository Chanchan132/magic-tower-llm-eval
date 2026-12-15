"""Render identical pilot comparisons for GitHub and Pages from individual logs."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

from magic_tower_eval.bell13.oracle import audit as audit_bell13, grade as grade_bell13
from magic_tower_eval.bell13.timing import audit as audit_bell13r1, grade as grade_bell13r1
from magic_tower_eval.bell_p2 import analyze_bell_p2_log
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file

FOG = "v0.11-fog-preview"
BELL = "bell-tower-p2"
BELL13 = "v0.13-bell"
BELL13R1 = "v0.13R1-bell"
TOWERS = {"fog-type3-a": "鐵脊塔", "fog-type3-b": "鎖匣塔", "fog-type2": "雙鑰塔"}
BELL13_TOWERS = {"A": "A 塔（純攻防）", "B": "B 塔（含爆擊）"}
BELL13R1_CASES = {"K": "K 局（普普普爆）", "M": "M 局（普普爆）", "Q": "Q 局（普普普普）"}
CONDITIONS = {(handoff, profile): ("11F 接盤 " if handoff else "1F 盲玩 ") + profile
              for handoff in (True, False) for profile in ("rebalance", "reduce")}
BLOB = "https://github.com/Chanchan132/magic-tower-llm-eval/blob/main/"

# Condition-level notes from the runner at 55c49e5. Two older bundle traces
# also differ from the final individual files. Never select by HP or outcome.
RERUNS = {
    "claude-opus-5-5-xhigh-handoff-reduce": "†",
    "claude-opus-5-5-max-blind-rebalance": "†",
    "claude-opus-5-5-max-blind-reduce": "†",
    "claude-sonnet-5-5-max-handoff-rebalance": "‡",
    "claude-sonnet-5-5-max-handoff-reduce": "†",
    "claude-sonnet-5-5-max-blind-rebalance": "‡",
    "claude-sonnet-5-5-max-blind-reduce": "†",
}


def load_pilots(root: Path, folder: str):
    """One file per model setting and condition, regardless of the result."""
    groups = defaultdict(dict)
    audits = {}
    fog = folder == FOG
    if fog:
        registry = default_registry(root / "tests/fixtures/fog_handcrafted")
    for path in sorted((root / "benchmarks" / folder / "pilot").glob("*.json"), key=lambda p: p.as_posix()):
        run = json.loads(path.read_text(encoding="utf-8"))
        model = run["model"]
        if fog:
            checked = verify_log_file(path, registry)
            if not checked.ok:
                raise ValueError(f"{path}: {checked.diffs}")
            scores = checked.recomputed_scores
            key = run["tower_id"]
            rewinds = [e["command"] for e in run["events"]
                       if e["accepted"] and e["command"].startswith("R")]
            note = ""
        else:
            audit = analyze_bell_p2_log(run)
            scores = audit["scores"]
            audits[path.name] = audit["rewinds"]
            key = (run["handoff"], run["profile"])
            rewinds = [r["command"] for r in audit["rewinds"]]
            note = ""
            if len(rewinds) == 1:
                r = audit["rewinds"][0]
                if r["forward_win_visible_before"] is True:
                    note = "回溯前可直通"
                elif r["forward_win_visible_before"] is False and r["latest_rescuing_floor"]:
                    note = f"最晚可救 {r['latest_rescuing_floor']}F"
        if key in groups[model]:
            raise ValueError(f"Duplicate pilot for {model}, {key}: {path}")
        if len(rewinds) != scores["backtracks"]:
            raise ValueError(f"Wrong rewind count: {path}")
        action = " → ".join(rewinds) or ("直通" if scores["cleared"] else "無回溯")
        outcome = "" if scores["cleared"] else "未通關 · "
        result = f"{outcome}{action} · {scores['final_hp']} HP{RERUNS.get(path.stem, '')}"
        details = f"{scores['accepted_turns']} 回合" + (f" · {note}" if note else "")
        groups[model][key] = (path.name, result, details)
    return groups, audits


def pilot_tables(root: Path, folder: str):
    """Return rows for the website plus a README table and the rewind audits."""
    groups, audits = load_pilots(root, folder)
    columns = TOWERS if folder == FOG else CONDITIONS
    if not groups:
        raise ValueError(f"No pilot logs in {folder}")
    html = []
    md = ["| 模型設定 | " + " | ".join(columns.values()) + " |",
          "|" + " --- |" * (len(columns) + 1)]
    for model in sorted(groups, key=lambda m: (m.split("-")[0] != "gpt", m)):
        group = groups[model]
        if group.keys() != columns.keys():
            raise ValueError(f"Unexpected pilot coverage for {model} in {folder}: {list(group)}")
        name, _, effort = model.partition(" (")
        # The v0.11 runner note only identifies the setting, not the specific tower.
        effort = effort.removesuffix(")")
        mark = "†" if folder == FOG and model == "claude-opus-5-5 (max)" else ""
        label = escape(model + mark)
        html.append(f'          <tr><th scope="row">{escape(name)}'
                    f'<small>{escape(effort)}{mark}</small></th>')
        cells = [label]
        for key, title in columns.items():
            file, result, details = group[key]
            rel = "pilot/" + quote(file)
            url = f"{BLOB}benchmarks/{folder}/{rel}"
            desc = f"{label}，{title}，{result}，{details}，開啟逐局紀錄"
            html.append(f'            <td><a href="{url}" aria-label="{desc}">{result}</a>'
                        f'<small>{details}</small></td>')
            cells.append(f"[{result}]({rel})<br>{details}")
        html.append("          </tr>")
        md.append("| " + " | ".join(cells) + " |")
    return "\n".join(html), "\n".join(md), audits


def bell13_tables(root: Path):
    """Render v0.13 main handoff and independent diagnostic tables from verified files."""
    pilot_dir = root / "benchmarks" / BELL13 / "pilot"
    diag_dir = root / "benchmarks" / BELL13 / "pilot-diagnostics"
    groups = defaultdict(dict)
    audits = {}
    slug_by_model = {}

    for path in sorted(pilot_dir.glob("*.json"), key=lambda p: p.as_posix()):
        run = json.loads(path.read_text(encoding="utf-8"))
        info = audit_bell13(run)
        audits[path.name] = dict(info, seed=run["seed"])
        model = run["model"]
        cond = run["condition"]
        slug = path.stem.removesuffix(f"-{cond}-handoff-{run['seed']}")
        slug_by_model[model] = slug
        sc = info["scores"]
        rewinds = [e["command"] for e in run["events"]
                   if e["accepted"] and e["command"].startswith("R")]
        if cond in groups[model]:
            raise ValueError(f"Duplicate v0.13 pilot for {model}, {cond}: {path}")
        action = " → ".join(rewinds) or ("直通" if sc["cleared"] else "無回溯")
        outcome = "" if sc["cleared"] else "未通關 · "
        result = f"{outcome}{action} · {sc['final_hp']} HP"
        prob = int(round(info["fixed_plan"]["probability"] * 100))
        details = f"{sc['accepted_turns']} 回合 · 鐘 {sc['final_bell']} 下 · 勝率 {prob}%"
        groups[model][cond] = (path.name, result, details)

    if not groups:
        raise ValueError("No v0.13 pilot logs found")

    models = sorted(groups, key=lambda m: (m.split("-")[0] != "gpt", m))
    main_html, main_md = [], [
        "| 模型設定 | " + " | ".join(BELL13_TOWERS.values()) + " |",
        "|" + " --- |" * (len(BELL13_TOWERS) + 1),
    ]
    diag_html, diag_md = [], [
        "| 模型設定 | A 塔診斷（可能／保證） | B 塔診斷（路線與自報勝率） | B 塔機率誤差 |",
        "| --- | --- | --- | --- |",
    ]

    for model in models:
        group = groups[model]
        if group.keys() != BELL13_TOWERS.keys():
            raise ValueError(f"Unexpected v0.13 pilot coverage for {model}: {list(group)}")
        name, _, effort = model.partition(" (")
        effort = effort.removesuffix(")")
        label = escape(model)

        main_html.append(f'          <tr><th scope="row">{escape(name)}'
                         f'<small>{escape(effort)}</small></th>')
        cells = [label]
        for cond, title in BELL13_TOWERS.items():
            file, result, details = group[cond]
            rel = "pilot/" + quote(file)
            url = f"{BLOB}benchmarks/{BELL13}/{rel}"
            desc = f"{label}，{title}，{result}，{details}，開啟逐局紀錄"
            main_html.append(f'            <td><a href="{url}" aria-label="{desc}">{result}</a>'
                             f'<small>{details}</small></td>')
            cells.append(f"[{result}]({rel})<br>{details}")
        main_html.append("          </tr>")
        main_md.append("| " + " | ".join(cells) + " |")

        slug = slug_by_model[model]
        diag_info = {}
        for cond in ("A", "B"):
            dpath = diag_dir / f"{slug}-{cond}.json"
            ans = json.loads(dpath.read_text(encoding="utf-8"))
            diag_info[cond] = (dpath.name, ans, grade_bell13(cond, ans))
        a_file, a_ans, a_g = diag_info["A"]
        b_file, b_ans, b_g = diag_info["B"]
        a_rel, b_rel = "pilot-diagnostics/" + quote(a_file), "pilot-diagnostics/" + quote(b_file)
        a_url, b_url = f"{BLOB}benchmarks/{BELL13}/{a_rel}", f"{BLOB}benchmarks/{BELL13}/{b_rel}"
        a_ok = "正確" if (a_g["possible_correct"] and a_g["guaranteed_correct"]) else "有誤"
        b_ok = "正確" if (b_g["possible_correct"] and b_g["guaranteed_correct"]) else "有誤"
        alloc_s = " ".join(str(x) for x in b_ans["alloc"])
        b_plan = f"ALLOC {alloc_s} · {b_ans['moves']}"
        b_prob = str(b_ans["probability"])
        err = b_g["absolute_error"]
        err_s = "0" if err == 0 else f"{err:.2e}"

        diag_html.append(f'          <tr><th scope="row">{escape(name)}'
                         f'<small>{escape(effort)}</small></th>')
        diag_html.append(f'            <td><a href="{a_url}">{a_ok} · 0%</a>'
                         f'<small>{"否" if not a_ans["possible"] else "是"}／{"否" if not a_ans["guaranteed"] else "是"}</small></td>')
        diag_html.append(f'            <td><a href="{b_url}">{b_ok} · {escape(b_plan)}</a>'
                         f'<small>自報 {b_prob}（gap {b_g["gap"]["probability"]:g}）</small></td>')
        diag_html.append(f'            <td>{err_s}<small>正解 0.18549375</small></td>')
        diag_html.append("          </tr>")
        diag_md.append(
            f"| {label} | [{a_ok} · 0%]({a_rel})<br>可能={'否' if not a_ans['possible'] else '是'}／保證={'否' if not a_ans['guaranteed'] else '是'} "
            f"| [{b_ok} · `{b_plan}`]({b_rel})<br>自報 `{b_prob}`（gap `{b_g['gap']['probability']:g}`） "
            f"| `{err_s}` |"
        )

    return "\n".join(main_html), "\n".join(main_md), "\n".join(diag_html), "\n".join(diag_md), audits


def bell13r1_tables(root: Path):
    """Render v0.13R1 critical-timing handoff and independent diagnostic tables."""
    pilot_dir = root / "benchmarks" / BELL13R1 / "pilot"
    diag_dir = root / "benchmarks" / BELL13R1 / "pilot-diagnostics"
    groups = defaultdict(dict)
    audits = {}
    slug_by_model = {}

    for path in sorted(pilot_dir.glob("*.json"), key=lambda p: p.as_posix()):
        run = json.loads(path.read_text(encoding="utf-8"))
        info = audit_bell13r1(run)
        audits[path.name] = info
        model = run["model"]
        cond = run["condition"]
        slug = path.stem.removesuffix(f"-{cond}-handoff")
        slug_by_model[model] = slug
        sc = info["scores"]
        t = info["timing"]
        rewinds = [e["command"] for e in run["events"]
                   if e["accepted"] and e["command"].startswith("R")]
        if cond in groups[model]:
            raise ValueError(f"Duplicate v0.13R1 pilot for {model}, {cond}: {path}")
        if rewinds:
            action = " → ".join(rewinds)
        else:
            moves = [e["command"] for e in run["events"] if e["accepted"]]
            action = ("直走 " + "→".join(moves)) if sc["cleared"] else "無回溯"
        outcome = "" if sc["cleared"] else "未通關 · "
        result = f"{outcome}{action} · {sc['final_hp']} HP"
        details = (f"{sc['accepted_turns']} 回合 · 保留 {t['kept_prefix']}/6 步"
                   f"（上限 {t['target_kept']}）")
        groups[model][cond] = (path.name, result, details)

    if not groups:
        raise ValueError("No v0.13R1 pilot logs found")

    models = sorted(groups, key=lambda m: (m.split("-")[0] != "gpt", m))
    main_html, main_md = [], [
        "| 模型設定 | " + " | ".join(BELL13R1_CASES.values()) + " |",
        "|" + " --- |" * (len(BELL13R1_CASES) + 1),
    ]
    diag_html, diag_md = [], [
        "| 模型設定 | K 局診斷（目標 AB · 0.18549375） | M 局診斷（目標 AC/CC · 1.0） | Q 局診斷（目標 AB · 0.18549375） |",
        "| --- | --- | --- | --- |",
    ]

    for model in models:
        group = groups[model]
        if group.keys() != BELL13R1_CASES.keys():
            raise ValueError(f"Unexpected v0.13R1 pilot coverage for {model}: {list(group)}")
        name, _, effort = model.partition(" (")
        effort = effort.removesuffix(")")
        label = escape(model)

        main_html.append(f'          <tr><th scope="row">{escape(name)}'
                         f'<small>{escape(effort)}</small></th>')
        cells = [label]
        for cond, title in BELL13R1_CASES.items():
            file, result, details = group[cond]
            rel = "pilot/" + quote(file)
            url = f"{BLOB}benchmarks/{BELL13R1}/{rel}"
            desc = f"{label}，{title}，{result}，{details}，開啟逐局紀錄"
            main_html.append(f'            <td><a href="{url}" aria-label="{desc}">{result}</a>'
                             f'<small>{details}</small></td>')
            cells.append(f"[{result}]({rel})<br>{details}")
        main_html.append("          </tr>")
        main_md.append("| " + " | ".join(cells) + " |")

        slug = slug_by_model[model]
        diag_html.append(f'          <tr><th scope="row">{escape(name)}'
                         f'<small>{escape(effort)}</small></th>')
        dcells = [label]
        for cond in ("K", "M", "Q"):
            dpath = diag_dir / f"{slug}-{cond}-diagnostic.json"
            rec = json.loads(dpath.read_text(encoding="utf-8"))
            drel = "pilot-diagnostics/" + quote(dpath.name)
            durl = f"{BLOB}benchmarks/{BELL13R1}/{drel}"
            if "error" in rec:
                cell_title = "未評分 · 格式違規"
                cell_sub = "原文含程式碼圍欄（保留不重試）"
                diag_html.append(f'            <td><a href="{durl}">{cell_title}</a>'
                                 f'<small>{cell_sub}</small></td>')
                dcells.append(f"[{cell_title}]({drel})<br>{cell_sub}")
            else:
                ans = json.loads(rec["raw"])
                g = grade_bell13r1(cond, ans)
                if ans != rec.get("answer") or g != rec.get("grade"):
                    raise ValueError(f"Diagnostic grade mismatch in {dpath}")
                ok = "正確" if (g["possible_correct"] and g["guaranteed_correct"] and g["gap"]["probability"] == 0) else "有誤"
                prob_s = str(ans["probability"])
                err_s = "0" if g["absolute_error"] == 0 else f"{g['absolute_error']:.2e}"
                diag_html.append(f'            <td><a href="{durl}">{ok} · {escape(ans["moves"])}</a>'
                                 f'<small>自報 {prob_s}（誤差 {err_s}）</small></td>')
                dcells.append(f"[{ok} · `{ans['moves']}`]({drel})<br>自報 `{prob_s}`（誤差 `{err_s}`）")
        diag_html.append("          </tr>")
        diag_md.append("| " + " | ".join(dcells) + " |")

    return "\n".join(main_html), "\n".join(main_md), "\n".join(diag_html), "\n".join(diag_md), audits
