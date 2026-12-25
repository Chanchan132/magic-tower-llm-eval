"""Rebuild the published RC4 subset from replayed T1 records. No model calls."""
import csv
from html import escape
from io import StringIO
import json
from pathlib import Path

from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc4 import cli, engine, study

STUDY = Path("benchmarks/v1.0-RC4/study")
PRIMARY = (4203, 4259)
PRIMARY_LABEL = "+".join(map(str, PRIMARY))
SETTINGS = {
    "gemini-4-hydrogen": ("Gemini 4 Hydrogen", "agy_cli", "xhigh"),
    "gemini-helium": ("Gemini Helium", "agy_cli", "xhigh"),
    "gpt-6.1-terra": ("GPT-6.1 Terra", "codex_cli", "max"),
    "gpt-6.2-sol": ("GPT-6.2 Sol", "codex_cli", "max"),
    "gpt-6.3-astra": ("GPT-6.3 Astra", "codex_cli", "max"),
}
# Only complete blocks are accepted. The supplement cannot affect the five-way comparison.
COVERAGE = {
    **{seed: tuple(SETTINGS) for seed in PRIMARY},
    5303: ("gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra"),
}
FIELDS = ("optimal", "direct", "rescued", "both_objectives", "diagnosis", "simulation")
HEADERS = ("操作最優", "盲玩直通", "盲玩最優自救", "雙目標皆最優", "獨立診斷", "指定重播")


def csv_text(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def load(folder):
    expected = {f"{seed}/{model}/{case}-{track}-{goal}.json"
                for seed, models in COVERAGE.items() for model in models for case, track, goal in cli.tasks("all")}
    files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*.json")}
    if set(files) != expected:
        raise ValueError(f"RC4 coverage mismatch: {sorted(set(files) ^ expected)}")
    logs = []
    for name, fn in sorted(files.items()):
        r = strict_json(fn.read_text(encoding="utf-8"))
        ident = "{seed}/{model}/{tower}-{track}-{objective}.json".format(**r)
        if (ident != name or (r["provider"], r["effort"]) != SETTINGS[r["model"]][1:]
                or (r["layout"], r["trial"]) != (0, 1) or r["tool_counts"] is None):
            raise ValueError(f"Unexpected RC4 setting or case in {name}")
        logs.append(r)
    return logs


def ratio(values):
    vals = list(values)
    return f"{sum(vals)}/{len(vals)}" if vals else "—"


def summary(logs, report):
    rows = []
    for seed in (PRIMARY_LABEL, *COVERAGE):
        seeds = PRIMARY if seed == PRIMARY_LABEL else (seed,)
        for model in COVERAGE[seeds[0]]:
            _, provider, effort = SETTINGS[model]
            def matches(r):
                return r["model"] == model and r["seed"] in seeds
            records = list(filter(matches, logs))
            games = [r["scores"] for r in records if "events" in r]
            blinds = [r["scores"] for r in records if r["track"] == "self"]
            dead = [s for s in blinds if s["reached_11"] and not s["profile"]["forward"]]
            groups = list(filter(matches, report))
            rows.append(dict(
                seed=seed, model=model, provider=provider, effort=effort,
                optimal=ratio(s["optimal_win"] for s in games),
                direct=ratio(s["direct_win"] for s in blinds),
                rescued=ratio(s["optimal_win"] for s in dead),
                both_objectives=ratio(v for g in groups for v in g["objective_pairs"].values()),
                diagnosis=ratio(r["scores"]["joint"] for r in records if r["track"] == "diagnosis"),
                simulation=ratio(r["scores"]["exact"] for r in records if r["track"] == "simulation"),
                matched_towers=ratio(v for g in groups for v in g["cross_pairs"].values()),
                mirrors=ratio(v for g in groups for v in g["mirror_pairs"].values()),
                blind_edits=sum(s["changes"] for s in blinds),
                blind_replayed=sum(s["replayed_slots"] for s in blinds),
                invalid_commands=sum(s["invalid_inputs"] for s in games)))
    return rows


def cases(logs):
    for r in logs:
        s = r["scores"]
        other = s.get("other_tower_same_prefix", {})
        yield dict(seed=r["seed"], model=r["model"], effort=r["effort"], trial=r["trial"],
                   case=r["tower"], track=r["track"], objective=r["objective"],
                   passed=s.get("optimal_win", s.get("joint", s.get("exact"))),
                   valid_json=s.get("valid"), invalid_inputs=s.get("invalid_inputs"),
                   original=s.get("original_prefix"), forward_of_27=s.get("profile", {}).get("forward"),
                   lost_floor=s.get("truth", {}).get("first_lost_floor"),
                   first_command=s.get("first_valid_11"), changes=s.get("changes"),
                   replayed=s.get("replayed_slots"), final_path=s.get("final_path"),
                   final_hp=s.get("final_hp"), other_tower_forward_of_27=other.get("forward"),
                   other_tower_min_changes=other.get("edits", [None])[0],
                   log="logs/{seed}/{model}/{tower}-{track}-{objective}.json".format(**r),
                   checksum=r["checksum"])


def replay_b2(logs):
    """Hold all decisions except floors 8 and 10 fixed in the observed Switch comparison."""
    group = [r for r in logs if (r["seed"], r["tower"], r["track"], r["objective"])
             == (4203, "B2", "handoff", "replay")]
    tower = engine.get(4203, "B")
    paths = [r["scores"]["final_path"] for r in group]
    if len(group) != 5 or set(paths) != {"CBBBAAACBB", "CBBBABBCBB"}:
        raise ValueError("Recheck the B2 comparison against the new records")
    for pair in ("AA", "AB", "BA", "BB"):
        path = "CBBBA" + pair + "CBB"
        before, _, _ = engine.rc1.replay(tower, path[:-1])
        delta = tower.choices[-1]["ABC".index(path[-1])]
        hp, atk, armor, keys = (a+b for a, b in zip(before, delta))
        final, outcome, _ = engine.rc1.replay(tower, path)
        yield dict(f8=pair[0], f10=pair[1], path=path, observed=paths.count(path),
                   hp=hp, damage=hp-tower.battle_hp(15, hp, atk, armor), armor=armor,
                   final_hp=final[0], outcome=outcome,
                   wins_after_8f=sum(p.startswith(path[:6]) for p in engine.rc1.winners(tower)))


def outputs(root):
    logs = load(root / STUDY / "logs")
    report = study.summarize(logs)  # verifies scores, task identity, tool use and checksums
    rows = summary(logs, report)
    b2 = list(replay_b2(logs))
    data = {"rc4-report.json": json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            "rc4-scores.csv": csv_text(rows), "rc4-cases.csv": csv_text(list(cases(logs))),
            "rc4-b2.csv": csv_text(b2)}
    outputs = {root / STUDY / name: text for name, text in data.items()}
    for name in ("rc4-scores.csv", "rc4-cases.csv"):
        outputs[root / "docs/leaderboard" / name] = data[name]
    return outputs, rows, b2


def score_tables(rows):
    for seed in ("all", *COVERAGE):
        hidden = "" if seed == "all" else " hidden"
        yield f'<table data-scope="{seed}" class="six-table"{hidden} aria-labelledby="rc4-title">'
        headings = "".join(f'<th scope="col">{label}</th>' for label in HEADERS)
        yield f'<thead><tr><th scope="col">模型與設定</th>{headings}</tr></thead><tbody>'
        for r in rows:
            if r["seed"] != (PRIMARY_LABEL if seed == "all" else seed):
                continue
            name, _, effort = SETTINGS[r["model"]]
            yield f'<tr><th scope="row">{escape(name)}<small>{effort}</small></th>'
            for key, label in zip(FIELDS, HEADERS):
                val = r[key]
                css = ' class="exception"' if key != "direct" and len(set(val.split("/"))) > 1 else ""
                yield f'<td{css}><span>{label}</span>{val}</td>'
            yield "</tr>"
        yield "</tbody></table>"


def replay_buttons(rows):
    for r in rows:
        code = r["f8"] + r["f10"]
        state = "true" if code == "AA" else "false"
        yield (f'<button type="button" aria-pressed="{state}" data-hp="{r["hp"]}" '
               f'data-damage="{r["damage"]}" data-final="{r["final_hp"]}" '
               f'data-observed="{r["observed"]}">{code}</button>')
