"""Rebuild the public RC1 study from the submitted aggregate, logs and game rules."""
from __future__ import annotations

from csv import DictReader
from html import escape
from pathlib import Path

from magic_tower_eval.rc1.engine import CASES, CUT, PUBLIC, distance, get, kept, quartet, replay, truth, winners
from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc1.study import summarize
from scripts.rc1_probe import as_csv, rows as probe_rows

STUDY = Path("benchmarks/v1.0-RC1/study")
LABELS = {
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-helium": "Gemini Helium",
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


RAW_MODELS = ("gpt-6.3-astra", "gemini-helium")


def verified_logs(folder, index, model):
    """Replay actions and regrade each independent diagnosis before use."""
    logs = [strict_json(p.read_text(encoding="utf-8"))
            for p in sorted((folder / "logs" / model).rglob("*.json"))]
    expected = {(s, c, t) for s in PUBLIC for c in CASES for t in ("handoff", "diagnosis")}
    if len(logs) != len(expected) or {(r["seed"], r["tower"], r["track"]) for r in logs} != expected:
        raise ValueError(f"Missing or repeated case for {model}")
    if {r["track"]: r for r in summarize(logs)} != {
            t: index[model, t] for t in ("handoff", "diagnosis")}:
        raise ValueError(f"{model} logs disagree with the published report")
    return logs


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


def wcr_tables(folder, index):
    """Final-prefix margin. Bounds use the reported two-cost optimum, never a guessed path."""
    cases = list(structures())
    counts = {}
    for case in cases:
        key = case["seed"], case["case"]
        paths = winners(get(*key))
        counts[key] = {p: sum(w.startswith(p) for w in paths)
                       for p in case["two_cost_prefixes"].split()}

    rows, scores = [], []
    for model in LABELS:
        summary = index[model, "handoff"]
        actual = {}
        if model in RAW_MODELS:
            logs = verified_logs(folder, index, model)
            actual = {(r["seed"], r["tower"]): r["events"][-1]["path"][:CUT]
                      for r in logs if r["track"] == "handoff"}
        elif (summary["minimum_win"], summary["wins"], summary["unnecessary"]) != (
                "6/6", "8/8", "0/2"):
            raise ValueError("Reassess the operator summary before bounding new settings")
        low = high = common = common_n = 0
        for case in cases:
            key = case["seed"], case["case"]
            prefix = actual.get(key)
            options = counts[key]
            # The operator reports the latest minimum rewind on every handoff.
            # A tied solution may have a different number of winning continuations.
            values = [options[prefix]] if prefix else list(options.values())
            low += min(values)
            high += max(values)
            if len(options) == 1:
                common += values[0]
                common_n += 1
            rows.append(dict(model=model, seed=key[0], tower=key[1],
                             evidence="log" if actual else "operator_optimality",
                             inherited_11f_of_27=case["forward_wins"], observed_final_prefix=prefix,
                             final_11f_min_of_27=min(values), final_11f_max_of_27=max(values)))
        total = 27 * len(cases)
        scores.append(dict(model=model, provider=summary["provider"], effort=summary["effort"],
                           evidence="log" if actual else "operator_optimality",
                           common_wins=common, common_total=27 * common_n,
                           common_points=f"{100 * common / (27 * common_n):.2f}",
                           all_wins_min=low, all_wins_max=high, all_total=total,
                           all_points_min=f"{100 * low / total:.2f}",
                           all_points_max=f"{100 * high / total:.2f}"))
    return rows, scores


def exports(root, index):
    folder = root / STUDY
    rows, scores = wcr_tables(folder, index)
    yield folder / "wcr-cases.csv", as_csv(rows)
    yield folder / "wcr-scores.csv", as_csv(scores)
    for track in ("handoff", "diagnosis"):
        yield folder / (track + ".csv"), as_csv([index[m, track] for m in LABELS])
    yield folder / "oracle-structure.csv", as_csv(list(structures()))
    yield folder / "self-probe.csv", as_csv(list(probe_rows()))


def blind_scores(root):
    """Load first visits only, from the pinned RC2 score export at dc9258f."""
    # The RC2 referee lives on codex/rc2. Keep an offline copy of its score export.
    with (root / "docs/leaderboard/rc2-wcr.csv").open(encoding="utf-8", newline="") as f:
        blind = {}
        for row in DictReader(f):
            if row["track"] != "self":
                continue
            model = row["model"]
            n, v = (int(row[f"{case}_11f_of_27"]) for case in "NV")
            if model in blind or model not in LABELS or not (0 <= n <= 27 and 0 <= v <= 27):
                raise ValueError(f"Unexpected blind WCR record for {model}")
            score = f"{100 * (n + v) / 54:.2f}"
            if score != row["blind_wcr_points"]:
                raise ValueError(f"RC2 first-visit score mismatch for {model}")
            blind[model] = row
    return blind


def radar_options(root, index, blind):
    """Keep raw counts. Self-recovery is conditional and outside the six axes."""
    cases = {}
    with (root / "docs/leaderboard/rc2-wcr-cases.csv").open(encoding="utf-8", newline="") as f:
        for row in DictReader(f):
            if row["track"] != "self":
                continue
            model, tower = row["model"], row["tower"]
            summary = blind.get(model)
            if (not summary or tower not in ("N", "V") or (model, tower) in cases
                    or any(row[k] != summary[k] for k in ("provider", "effort", "trial"))
                    or row["first_11f_of_27"] != summary[f"{tower}_11f_of_27"]
                    or row["optimal_win"] not in ("True", "False")):
                raise ValueError(f"Blind case disagrees with RC2 scores for {model} {tower}")
            cases[model, tower] = row
    if set(cases) != {(m, t) for m in blind for t in "NV"}:
        raise ValueError("Expected two blind RC2 cases per scored setting")

    options = []
    for model, label in LABELS.items():
        hand, dx = index[model, "handoff"], index[model, "diagnosis"]
        # With aggregate data we can identify direct wins on live cases only
        # when every handoff was won. Don't infer wins from lack of a rewind.
        if hand["wins"] != f'{hand["runs"]}/{hand["runs"]}':
            raise ValueError(f"Need per-case direct wins for {model}")
        rewound, live = map(int, hand["unnecessary"].split("/"))
        direct = f"{live - rewound}/{live}"
        margin, pair, rescue = "-", "", ""
        if model in blind:
            rows = [cases[model, t] for t in "NV"]
            wins = [int(r["first_11f_of_27"]) for r in rows]
            margin = f"{sum(wins)}/54"
            pair = " ".join(f"{n}/27" for n in wins)
            dead = [r for r in rows if int(r["first_11f_of_27"]) == 0]
            saved = sum(r["optimal_win"] == "True" for r in dead)
            rescue = f"{saved}/{len(dead)}" if dead else "none"
        scores = " ".join((margin, dx["recall"], dx["localized"], dx["replay"],
                           hand["minimum_win"], direct))
        options.append(f'<option value="{escape(model)}" data-scores="{escape(scores)}" '
                       f'data-pair="{pair}" data-rescue="{rescue}">{escape(label)}</option>')
    return "\n".join(options)


def wcr_rows(root, generated, blind):
    """Combine the pinned RC2 table (dc9258f) and the current RC1 results for Pages."""
    handoff = DictReader(generated[root / STUDY / "wcr-scores.csv"].splitlines())

    def order(row):
        model = row["model"]
        return (-float(blind[model]["blind_wcr_points"]) if model in blind else 1, LABELS[model])

    lines = []
    for row in sorted(handoff, key=order):
        model = row["model"]
        low, high = row["all_points_min"], row["all_points_max"]
        margin = low if low == high else f"{low}–{high}"
        n = v = "—"
        summary = ""
        points = '<span class="wcr-missing">缺測</span>'
        if model in blind:
            data = blind[model]
            n, v = (data[f"{case}_11f_of_27"] + "/27" for case in "NV")
            score = data["blind_wcr_points"]
            points = (f'<strong>{score}</strong>'
                      f'<span class="wcr-bar" aria-hidden="true"><i style="width:{score}%"></i></span>')
            summary = f'<small>N {n} · V {v}</small>'
        lines.append(f'<tr data-wcr="{escape(model)}"><th scope="row">{escape(LABELS[model])}{summary}</th>'
                     f'<td><div class="wcr-value">{points}</div></td>'
                     f'<td class="wcr-path">{n}</td><td class="wcr-path">{v}</td>'
                     f'<td class="wcr-rc1">{margin}</td></tr>')
    return "\n".join(lines)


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
