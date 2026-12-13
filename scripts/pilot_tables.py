"""Render identical pilot comparisons for GitHub and Pages from individual logs."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from urllib.parse import quote

from magic_tower_eval.bell_p2 import analyze_bell_p2_log
from magic_tower_eval.registry import default_registry
from magic_tower_eval.report import verify_log_file

FOG = "v0.11-fog-preview"
BELL = "bell-tower-p2"
TOWERS = {"fog-type3-a": "鐵脊塔", "fog-type3-b": "鎖匣塔", "fog-type2": "雙鑰塔"}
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
