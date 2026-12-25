"""Build RC5 figures, the bilingual matrix and separate RC5/RC6 decision profiles."""

import csv
import json
from html import escape
from pathlib import Path

MODELS = {
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    "gpt-6.1-terra": "GPT-6.1 Terra",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-helium": "Gemini Helium",
    "gemini-4-neon": "Gemini 4 Neon",
}
CONDITIONS = ("Hint", "Hint+", "Full")


def replay_ids(root):
    """Join the report tables to the player by identity, never by table position."""
    ids = {}
    for version in (5, 6):
        path = root / f"reports/rc{version}-4259/runs.json"
        for run in json.loads(path.read_text(encoding="utf-8")):
            key = run["model"], run["tower"], run["condition"]
            if key in ids:
                raise ValueError(f"Ambiguous replay {key}")
            ids[key] = len(ids)
    # The first release used IDs 0–49, so merge the two append-only tables by release.
    order = sorted(ids, key=lambda k: k[0] == "gemini-4-neon")
    return {key: i for i, key in enumerate(order)}


def profile(rows):
    """Each pair is a numerator and its actual denominator, including 0/0."""
    used = [r for r in rows if r["rewind"]]
    dead = [r for r in rows if r["forward_of_27"] == "0"]
    restored = [r for r in used if (r["restored"] == "True" if "restored" in r
                                    else int(r["paths_after_rewind"]) > 0)]
    completed = [r for r in restored if r["result"] != "invalid"]
    return [
        [sum(r["delay"] == "0" for r in dead), len(dead)],
        [sum(r["rewind"].split()[0][1:] == r.get("first_lost", r.get("first_lost_slot")) for r in used), len(used)],
        [len(restored), len(used)],
        [sum(r["result"] == "win" for r in completed), len(completed)],
        [sum(r["result"] == "win" for r in rows), len(rows)],
        [sum(r["optimal"] == "True" for r in rows), len(rows)],
    ]


def outputs(root: Path):
    study = root / "reports/rc5-4259"
    with (study / "cases.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    cases = {(r["model"], r["tower"], r["condition"]): r for r in rows}
    keys = [(m, s, c) for s in "AB" for m in MODELS for c in CONDITIONS]
    # Preserve the original 30 ?run= links as well as player deep links.
    keys.sort(key=lambda k: k[0] == "gemini-4-neon")
    if len(rows) != len(keys) or set(cases) != set(keys):
        raise ValueError("Missing, duplicate or unexpected RC5 run")
    if any(r["forward_of_27"] != "0" for r in rows):
        raise ValueError("The immediate rewind axis assumes a dead end at 11F")
    profiles = {}
    for model in MODELS:
        profiles[model] = {}
        for condition in ("All", *CONDITIONS):
            group = [
                r for r in rows if r["model"] == model and condition in ("All", r["condition"])
            ]
            profiles[model][condition] = profile(group)
    fields = (
        "model tower condition hp result optimal rewind rewind_from first_lost "
        "paths_after_rewind lost_again min_edits actual_edits min_replay "
        "actual_replay prefix from_rewind paths_from_rewind ability invalid"
    ).split()
    runs = [{field: cases[k][field] for field in fields} for k in keys]
    commands = {
        (r["model"], r["tower"], r["condition"]): r["commands"]
        for r in json.loads((study / "runs.json").read_text(encoding="utf-8"))
    }
    def read_ex(name):
        with (study / "ex" / name).open(encoding="utf-8", newline="") as f:
            table = list(csv.DictReader(f))
        indexed = {(r["model"], r["tower"], r["condition"]): r for r in table}
        if len(indexed) != len(table):
            raise ValueError(f"Duplicate RC5 key in {name}")
        return indexed

    original, weakened = read_ex("cases.csv"), read_ex("weaker.csv")
    if set(original) != set(keys) or set(weakened) != {k for k in keys if cases[k]["result"] == "win"}:
        raise ValueError("Unexpected EX replay coverage")
    ids = replay_ids(root)
    for key, run in zip(keys, runs):
        run["replay_id"] = ids[key]
        if any(original[key][col] != run[col] for col in ("hp", "result", "rewind")):
            raise ValueError(f"EX replay differs from published run {key}")
        run["commands"] = commands[key]
        run["optimal_ex"] = original[key]["optimal_ex"]
        run["weak_routes"] = int(weakened[key]["weak_wins_same_rewind"]) if key in weakened else None
    with (root / "reports/rc6-4259/cases.csv").open(encoding="utf-8", newline="") as f:
        menu = list(csv.DictReader(f))
    conditions = ("Menu-3", "Effect")
    expected = {(m, t, c) for m in MODELS for t in "AB" for c in conditions}
    if len(menu) != len(expected) or {(r["model"], r["tower"], r["condition"]) for r in menu} != expected:
        raise ValueError("Unexpected RC6 coverage")
    menu_profiles = {m: {c: profile([r for r in menu if r["model"] == m and c in ("All", r["condition"])])
                         for c in ("All", *conditions)} for m in MODELS}
    data = {"models": MODELS, "conditions": CONDITIONS, "runs": runs, "profiles": profiles}
    data["rc6"] = {"conditions": conditions, "profiles": menu_profiles}
    js = (
        "// Generated by scripts.rc5_study from reports/rc5-4259 and reports/rc6-4259.\nwindow.RC5 = "
        + json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    tables = []
    for s in "AB":
        table = [
            f'<table><caption>{s} 塔</caption><thead><tr><th scope="col">模型</th>'
            + "".join(f'<th scope="col">{c}</th>' for c in CONDITIONS)
            + "</tr></thead><tbody>"
        ]
        for m, name in MODELS.items():
            cells = []
            for c in CONDITIONS:
                i = keys.index((m, s, c))
                r = runs[i]
                text = {"dead": "戰敗", "invalid": "中止", "win": r["hp"]}[r["result"]]
                if r["optimal"] == "True":
                    text += " ★"
                description = f"{name} · {s} · {c}"
                cells.append(
                    f'<td><a href="#case-detail" data-run="{i}" title="{escape(description)}">'
                    f"{text}</a></td>"
                )
            table.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}</tr>')
        table.append("</tbody></table>")
        tables.append("\n".join(table))
    return js, "\n".join(tables)
