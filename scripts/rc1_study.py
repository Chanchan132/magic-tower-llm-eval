"""Rebuild the public RC1 study from the submitted aggregate, logs and game rules."""
from __future__ import annotations

from html import escape
from pathlib import Path

from magic_tower_eval.rc1.engine import CASES, CUT, PUBLIC, distance, kept, quartet, replay, truth, winners
from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc1.study import summarize
from scripts.rc1_probe import as_csv, rows as probe_rows

STUDY = Path("benchmarks/v1.0-RC1/study")
LABELS = {
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-4-neon": "Gemini 4 Neon",
    "gpt-6.2-sol": "GPT-6.2 Sol",
    "gpt-6.3-astra": "GPT-6.3 Astra",
}


def load_report(folder):
    rows = strict_json((folder / "rc1-report.json").read_text(encoding="utf-8"))
    index = {(r["model"], r["track"]): r for r in rows}
    expected = {(m, t) for m in LABELS for t in ("handoff", "diagnosis")}
    if len(rows) != len(index) or set(index) != expected:
        raise ValueError("Expected one report per model and track")
    for model in LABELS:
        play, dx = index[model, "handoff"], index[model, "diagnosis"]
        if (play["provider"], play["effort"]) != (dx["provider"], dx["effort"]):
            raise ValueError(f"Different settings across tracks for {model}")
        if any((r["runs"], r["dead"], r["live"]) != (8, 6, 2) for r in (play, dx)):
            raise ValueError("Unexpected sample composition")
    return index


def verify_astra(folder, index):
    """The other five settings have aggregate evidence only."""
    model = "gpt-6.3-astra"
    logs = [strict_json(p.read_text(encoding="utf-8"))
            for p in sorted((folder / "logs" / model).rglob("*.json"))]
    expected = {(s, c, t) for s in PUBLIC for c in CASES for t in ("handoff", "diagnosis")}
    if len(logs) != len(expected) or {(r["seed"], r["tower"], r["track"]) for r in logs} != expected:
        raise ValueError("Missing or repeated Astra case")
    # summarize replays actions and regrades raw predictions before aggregating.
    if {r["track"]: r for r in summarize(logs)} != {
            t: index[model, t] for t in ("handoff", "diagnosis")}:
        raise ValueError("Astra logs disagree with the published report")


def structures():
    for seed in PUBLIC:
        old, towers = quartet(seed)
        for case, tower in zip(CASES, towers):
            q = truth(tower, old)
            minimum = [p for p in winners(tower) if distance(old, p) == q.minimum_changes]
            latest = max(kept(old, p) for p in minimum)
            best = [p for p in minimum if kept(old, p) == latest]
            prefixes = sorted({p[:CUT] for p in best})
            hp = sorted({replay(tower, p)[0][0] for p in best})
            yield dict(seed=seed, case=case, old=old, forward_wins=q.forward_routes,
                       first_lost_floor=q.first_lost_floor, minimum_edits=q.minimum_changes,
                       edits_only_prefix_count=q.minimum_plans, latest_minimum_rewind=q.latest_minimum_floor,
                       two_cost_prefix_count=len(prefixes), two_cost_prefixes=" ".join(prefixes),
                       two_cost_full_routes=len(best), hp_range=" ".join(map(str, hp)))


def exports(root, index):
    folder = root / STUDY
    for track in ("handoff", "diagnosis"):
        yield folder / (track + ".csv"), as_csv([index[m, track] for m in LABELS])
    yield folder / "oracle-structure.csv", as_csv(list(structures()))
    yield folder / "self-probe.csv", as_csv(list(probe_rows()))


def model_rows(index):
    # Alphabetical by family. The grouped column headings live in the page.
    labels = dict(wins="通關局數", minimum_win="最少改動通關", unnecessary="多餘回溯",
                  localized="失路定位", valid="有效 JSON", joint="全項正確")
    lines = []
    for key, label in LABELS.items():
        hand, dx = index[key, "handoff"], index[key, "diagnosis"]
        header = (f'<th scope="row">{label}<small>{escape(hand["provider"])} · '
                  f'{escape(hand["effort"])}</small></th>')
        cells = []
        for row, names in ((hand, ("wins", "minimum_win", "unnecessary")),
                           (dx, ("localized", "valid", "joint"))):
            for name in names:
                value = escape(row[name])
                cells.append(f'<td class="{name}"><span aria-hidden="true">{labels[name]}</span>{value}</td>')
        lines.append(f'<tr data-model="{key}">{header}{"".join(cells)}</tr>')
    return "\n".join(lines)


def case_rows():
    def floor(n):
        return f"{n}F" if n else "—"

    out = []
    for row in structures():
        label = f'{row["seed"]} {row["case"]}'
        target = f'../playground/?seed={row["seed"]}&amp;case={row["case"]}'
        cells = (floor(row["first_lost_floor"]), floor(row["latest_minimum_rewind"]),
                 row["minimum_edits"], row["two_cost_prefix_count"], row["two_cost_full_routes"])
        out.append(f'<tr><th scope="row"><a href="{target}">{label}</a></th>'
                   + "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
    return "\n".join(out)
