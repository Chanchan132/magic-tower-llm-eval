"""Render paired, inspectable RC6 records. No browser fetch or referee dependency."""
import csv
from html import escape
import json
from pathlib import Path

from scripts.rc5_study import MODELS, replay_ids

CONDITIONS = ("Menu-3", "Effect")


def slot(value):
    return value if value.endswith("E") else value + "F"


def outcome(row):
    hp = escape(row["hp"])
    if row["result"] != "win":
        return '<span class="p-fail">' + {"dead": "戰敗", "invalid": "格式中止"}[row["result"]] + '</span>'
    how = "直通" if row["direct"] == "True" else escape(row["rewind"].split()[0])
    star = " ★" if row["optimal"] == "True" else ""
    return f'<span><b>{how}</b> <small>{hp} HP{star}</small></span>'


def panel(row, commands, replay_id):
    questions = []
    for query in row["questions"].split("|"):
        floor, text = query.split(" ", 1)
        questions.append(f'<li><b>{escape(slot(floor))}</b> <code>{escape(text)}</code></li>')
    rewind = (slot(row["rewind_from"]) + " → " + row["rewind"]) if row["rewind"] else "—"
    def pair(actual, limit):
        return row[actual] + " / " + row[limit] if row[actual] else "—"
    fields = [
        ("首次失路點", slot(row["first_lost_slot"]) if row["first_lost_slot"] else "—"),
        ("回溯時點與指令", rewind),
        ("改動／最少", pair("edits", "minimum_edits")),
        ("重走／最優修法", pair("replay", "minimum_replay")),
        ("最終能力", row["ability"] or "—"),
        ("無效指令數", row["invalid"]),
    ]
    lines = "".join(f"<div><dt>{name}</dt><dd>{escape(value)}</dd></div>" for name, value in fields)
    return (f'<article><h3>{escape(row["condition"])}</h3><ul>{"".join(questions)}</ul>'
            f'<dl>{lines}</dl><h4>依序提交的指令</h4><code>{escape(" / ".join(commands))}</code>'
            f'<a class="replay-action" data-replay href="../../replay/?left={replay_id}&amp;solo=1&amp;step=0">'
            '從開局重播</a></article>')


def pairs(root: Path):
    study = root / "reports/rc6-4259"
    runs = json.loads((study / "runs.json").read_text(encoding="utf-8"))
    with (study / "cases.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = {(m, s, c) for m in MODELS for s in "AB" for c in CONDITIONS}

    def indexed(items):
        index = {(r["model"], r["tower"], r["condition"]): r for r in items}
        if set(index) != keys or len(index) != len(items):
            raise ValueError("Expected twelve complete RC6 pairs")
        return index

    cases, logs = indexed(rows), indexed(runs)
    ids = replay_ids(root)
    groups = []
    for side in "AB":
        groups.append(f'<div class="p-group p-{side}"><div class="p-grid p-label">'
                      '<span>模型</span><span>Menu-3</span><span>Effect</span></div>')
        for model, name in MODELS.items():
            pair = [cases[model, side, condition] for condition in CONDITIONS]
            commands = [logs[model, side, condition]["commands"] for condition in CONDITIONS]
            for row, moves in zip(pair, commands):
                if [q.split(" ", 1)[1] for q in row["questions"].split("|")] != [
                    m for m in moves if m.startswith("ASK ")
                ] or moves.count("INVALID") != int(row["invalid"]):
                    raise ValueError("RC6 commands and case table disagree")
            cells = "".join(map(outcome, pair))
            pair_ids = [ids[model, side, condition] for condition in CONDITIONS]
            content = "".join(panel(r, m, i) for r, m, i in zip(pair, commands, pair_ids))
            content += (f'<a class="replay-action" data-replay href="../../replay/?left={pair_ids[0]}'
                        f'&amp;right={pair_ids[1]}&amp;step=0">並排重播 Menu-3 與 Effect</a>')
            groups.append(f'<details class="p-case"><summary class="p-grid"><span>{escape(name)}</span>'
                          f'{cells}</summary><div class="p-body">{content}</div></details>')
        groups.append("</div>")
    return "\n".join(groups)


def costs(root: Path):
    with (root / "reports/rc6-4259/cases.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["condition"] == "Effect" and r["tower"] == "A"]
    rows.sort(key=lambda r: (int(r["edits"]), int(r["replay"])))
    return "\n".join(
        f'<tr><th scope="row">{MODELS[r["model"]]}</th><td>{int(r["edits"])} / '
        f'{int(r["minimum_edits"])}</td><td>{int(r["replay"])} / {int(r["minimum_replay"])}</td></tr>'
        for r in rows
    )
