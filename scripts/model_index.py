"""Publish just the fields needed by the local comparison UI, never full prompts."""
import json
from pathlib import Path
import re
from urllib.parse import quote

from scripts.pilot_tables import BELL, BELL13, BELL13R1, FOG, RERUNS

# Human-entered labels in the first set of HTML referee logs.
ALIASES = {
    "GPT6.2sol-xhigh": "gpt-6.2-sol (xhigh)",
    "GPT6.2sol xhigh": "gpt-6.2-sol (xhigh)",
    "GPT6.2 sol xhigh": "gpt-6.2-sol (xhigh)",
    "Gemini 4 Neon xhigh": "gemini-4-neon (xhigh)",
}
MODES = {
    "v0.3": "逐層盲玩", "v0.4": "全圖盲玩", "v0.4-r1": "固定敗局",
    "v0.5": "中途接盤", "v0.5b": "接盤與回報", "v0.6": "固定敗局",
    "v0.8r1": "8F 接盤", "v0.9": "全圖盲玩", "v0.10": "全圖盲玩", "v0.11": "分區盲玩",
}


def condition(v, r):
    tower = r["tower"]
    if v == "v0.13r1":
        return "11F 接盤", f"局 {r['condition']}"
    if v == "v0.13":
        return ("11F 接盤" if r["handoff"] else "1F 盲玩"), f"塔 {r['condition']}"
    if v == "v0.12":
        return ("11F 接盤" if r["handoff"] else "1F 盲玩"), r["profile"]
    if v in ("v0.7", "v0.7r1"):
        return {"status": "回報狀態", "free": "自由作答"}[r["scores"]["prompt_condition"]], tower
    if v == "v0.8":
        return (("1F 盲玩", tower) if r["mode"] == "blind"
                else ("8F 接盤", tower + " " + r["tower_id"].split("_")[-1]))
    if v == "v0.9":
        tower += " · " + r["tower_id"].split("_")[1]
    return MODES[v], tower


def command(event):
    if "command" in event:
        return event["command"]
    # Early accepted submissions permitted explanations on the first line.
    match = re.match(r"(R\d+ [ABC]|[ABC]|END)(?:\s|$)", event["raw"].strip())
    if not match:
        raise ValueError("Unrecognized accepted command in archive")
    return match[1]


def model_index(root: Path, bell_audits, bell13_audits=None, bell13r1_audits=None):
    folders = [("v0.13r1", root / "benchmarks" / BELL13R1 / "pilot"),
               ("v0.13", root / "benchmarks" / BELL13 / "pilot"),
               ("v0.12", root / "benchmarks" / BELL / "pilot"),
               ("v0.11", root / "benchmarks" / FOG / "pilot")]
    folders.extend((p.name, p) for p in sorted((root / "results").iterdir(), key=lambda p: p.as_posix()) if p.is_dir())
    rows = []
    for version, directory in folders:
        for path in sorted(directory.rglob("*.json"), key=lambda p: p.as_posix()):
            r = json.loads(path.read_text(encoding="utf-8"))
            s = r["scores"]
            model = ALIASES.get(r["model"], r["model"])
            name, effort = model.removesuffix(")").split(" (")
            vendor = {"gpt": "OpenAI", "claude": "Anthropic", "gemini": "Google"}[name.split("-")[0]]
            mode, tower = condition(version, r)
            if version == "v0.7":
                repeat = re.search(r"_r(\d+)$", path.stem)
                if repeat:
                    tower += f" · 第 {repeat[1]} 輪"
            commands = [command(e) for e in r["events"] if e["accepted"]]
            if "cleared" in s:
                outcome = "通關" if s["cleared"] else s["outcome"]
                hp = s["final_hp"]
            else:
                outcome, hp = s["final"], s["hp"]
            row = dict(v=version, mode=mode, model=name, effort=effort, vendor=vendor,
                       tower=tower, outcome=outcome, hp=hp, first=r["events"][0]["accepted"],
                       moves=commands, path=quote(path.relative_to(root).as_posix()))
            if version == "v0.13r1" and bell13r1_audits:
                info = bell13r1_audits[path.name]
                t = info["timing"]
                row["fixedProb"] = t["handoff_fixed_plan"]["probability"]
                row["safePreserved"] = t["safe_and_preserved"]
                row["firstOnTarget"] = t["first_on_target"]
                row["kept"] = t["kept_prefix"]
                row["targetKept"] = t["target_kept"]
            if version == "v0.13" and bell13_audits:
                info = bell13_audits[path.name]
                row["fixedProb"] = info["fixed_plan"]["probability"]
                first_dec = info["decisions"][0] if info["decisions"] else None
                if first_dec:
                    row["forgone"] = first_dec["best"]["probability"] == 1.0 and first_dec["chosen"]["probability"] < 1.0
            if version == "v0.12":
                rewinds = bell_audits[path.name]
                if rewinds:
                    first = rewinds[0]
                    row["latest"] = first["latest_rescuing_floor"]
                    row["hit"] = first["hit_latest_rescuing_floor"] and first["restored_win_after"]
                    row["directBefore"] = first["forward_win_visible_before"]
                if path.stem in RERUNS:
                    row["note"] = RERUNS[path.stem]
            if version == "v0.11" and model == "claude-opus-5-5 (max)":
                row["settingNote"] = "†"
            rows.append(row)
    return rows


def spotlight(rows):
    """Compare a specified subset of the same handoff, selected independently of score."""
    selection = [
        ("Astra · max", "gpt-6.2-astra", "max"),
        ("Sonnet · xhigh", "claude-sonnet-5-5", "xhigh"),
        ("Sol · max", "gpt-6.2-sol", "max"),
        ("Opus · xhigh", "claude-opus-5-5", "xhigh"),
    ]
    items = ['<figure class="chart-mini">',
             '  <figcaption>固定接盤 · rebalance<span>有效回合 ／ 終局餘血</span></figcaption>']
    for label, model, effort in selection:
        run, = (r for r in rows if r["v"] == "v0.12" and r["mode"] == "11F 接盤"
                and r["tower"] == "rebalance" and r["model"] == model and r["effort"] == effort)
        items.append(f'  <div class="barline"><span>{label}</span>'
                     f'<i style="--bar:{len(run["moves"])*10}%" aria-hidden="true"></i>'
                     f'<strong>{len(run["moves"])} 回合 ／ {run["hp"]} HP</strong></div>')
    return "\n".join(items + ["</figure>"])
