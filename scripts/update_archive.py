"""Refresh the GitHub archive and the corresponding public report from saved runs.

Run after verifying results/. Preview logs, telemetry and browser replay data live
outside that directory and never enter these totals.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from html import escape
import json
from pathlib import Path

from magic_tower_eval import release
from scripts.pilot_tables import (
    BELL, BELL13, BELL13R1, FOG, bell13_tables, bell13r1_tables, pilot_tables,
)
from scripts.model_index import model_index
from scripts import rage_study, rc1_study, rc2_wcr, rc4_study, rc5_study, rc6_study, rc62
from scripts.study_analysis import as_csv, spotlight, transfer_table, transfers
from scripts.site_components import shell
from scripts.site_i18n import bilingual
from scripts import rc7_site, rc8_site

ROOT = Path(__file__).resolve().parents[1]
TOPICS = {
    "v0.10": "鹽望塔 · 長程規劃",
    "v0.9": "汐鏡塔 · 喝藥時機",
    "v0.8r1": "霧磴塔 · 三擇接盤",
    "v0.8": "潮燈塔 · 盲玩與接盤",
    "v0.7r1": "鹽棧與井場 · 三擇回溯",
    "v0.7": "鹽棧與井場 · 提示對照",
    "v0.6": "渡口 · 跨層修正",
    "v0.5b": "橋樓 · 生前回溯與狀態回報",
    "v0.5": "橋樓 · 死局辨識",
    "v0.4-r1": "弦月與石英 · 固定敗局",
    "v0.4": "弦月與石英 · 鑰匙分配",
    "v0.3": "潮鐘塔 · 逐步決策",
}


def load_archive():
    logs = defaultdict(list)
    for path in sorted((ROOT / "results").rglob("*.json"), key=lambda p: p.as_posix()):
        version = path.relative_to(ROOT / "results").parts[0]
        if version not in TOPICS:
            raise ValueError(f"Unindexed version or unexpected file: {path}")
        logs[version].append(json.loads(path.read_text(encoding="utf-8")))
    if missing := TOPICS.keys() - logs.keys():
        raise ValueError(f"Missing archive: {sorted(missing)}")
    return logs


def counts(runs):
    return (len(runs), sum(r["scores"]["final"] == "通關" for r in runs),
            sum(r["events"][0]["accepted"] for r in runs))


def index_table(logs):
    rows = ["| 版本與原始紀錄 | 題型 | 局數 | 最終通關 | 首答接受 |", "| --- | --- | ---: | ---: | ---: |"]
    for version, topic in TOPICS.items():
        n, wins, accepted = counts(logs[version])
        rows.append(f"| [{version}]({version}/) | {topic} | {n} | {wins} | {accepted} |")
    n, wins, accepted = counts([r for group in logs.values() for r in group])
    rows.append(f"| **合計** | | **{n}** | **{wins}** | **{accepted}** |")
    return "\n".join(rows)


def stats(logs):
    n, wins, accepted = counts([r for group in logs.values() for r in group])
    return f'''<div class="statgrid" aria-label="歷史歸檔統計">
  <div class="stat"><b>{n}</b><span>歸檔局數</span></div>
  <div class="stat"><b>{wins} / {n}</b><span>最終通關</span></div>
  <div class="stat"><b>{accepted} / {n}</b><span>首答被接受</span></div>
</div>'''


def display_points(total, n):
    score = (Decimal(total) / n).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(score).rstrip("0").rstrip(".")


def blind_rows(logs):
    """Apply the existing 15/25/25/35 rubric to the two full-map blind suites."""
    rows = []
    for version, condition in [("v0.9", "4 種子合計"), ("v0.10", "主塔單局")]:
        groups = defaultdict(list)
        for run in logs[version]:
            groups[run["model"]].append(run)
        for model, runs in sorted(groups.items()):
            n, wins, accepted = counts(runs)
            # Both start on 1F with a forward win. No rejected commands in this
            # cohort. A future rejection needs the rubric's retry review.
            if any(not e["accepted"] for r in runs for e in r["events"]):
                raise ValueError(f"Check retry semantics before scoring {version} {model}")
            direction = sum(r["scores"]["first_attempt_first_unsolvable_action_floor"] != 1
                            for r in runs)
            direct = sum(r["scores"]["first_attempt"] == "通關" for r in runs)
            points = [15 * accepted, 25 * direction, 25 * direct, 35 * wins]
            totals = [*points, sum(points[1:]), sum(points)]
            cells = ["—", version[1:], condition, escape(model), str(n), f"{wins}/{n}",
                     f"{accepted}/{n}", *(display_points(v, n) for v in totals), "—"]
            rows.append("<tr>" + "".join(f"<td>{s}</td>" for s in cells) + "</tr>")
    return "\n".join(rows)


def replace_block(text, name, content):
    start, end = (f"<!-- {name}:{tag} -->" for tag in ("start", "end"))
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        raise ValueError(f"Missing or ambiguous {name} markers")
    return text.split(start)[0] + start + "\n" + content + "\n" + end + text.split(end)[1]


def changes():
    logs = load_archive()
    fog, fog_md, _ = pilot_tables(ROOT, FOG)
    bell, bell_md, audits = pilot_tables(ROOT, BELL)
    bell13_html, bell13_md, bell13_diag_html, bell13_diag_md, bell13_audits = bell13_tables(ROOT)
    r1_html, r1_md, r1_diag_html, r1_diag_md, r1_audits = bell13r1_tables(ROOT)
    runs = model_index(ROOT, audits, bell13_audits, r1_audits)
    index = ROOT / "docs/models/runs.json"
    payload = "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":"))
                                for r in runs) + "\n]\n"
    rage = rage_study.pilot_rows(ROOT)
    inputs = list(release.verified_inputs(ROOT))
    generated = {
        index: payload,
        ROOT / "docs/records/records.csv": release.as_csv(entry for entry, _ in inputs),
        **rc62.outputs(ROOT, inputs),
        **rc7_site.outputs(ROOT),
        ROOT / "docs/models/rage.json": json.dumps(rage, ensure_ascii=False, indent=2) + "\n",
        ROOT / "docs/experiments/v0.14/transfer.csv": rage_study.transfer_csv(rage),
    }
    rc1 = rc1_study.load_report(ROOT / rc1_study.STUDY)
    rc2 = rc2_wcr.tables(ROOT / rc2_wcr.STUDY)
    generated.update({ROOT / rc2_wcr.STUDY / name: data for name, data in rc2.items()})
    generated[ROOT / "docs/leaderboard/rc2-wcr.csv"] = rc2["wcr-scores.csv"]
    generated[ROOT / "docs/leaderboard/rc2-wcr-cases.csv"] = rc2["wcr-cases.csv"]
    rc4, scores, b2 = rc4_study.outputs(ROOT)
    generated.update(rc4)
    rc5, matrix = rc5_study.outputs(ROOT)
    generated[ROOT / "docs/leaderboard/rc5/data.js"] = rc5
    blind = rc1_study.blind_scores(ROOT, generated)
    generated.update(rc1_study.exports(ROOT, rc1))
    r1_replays = transfers(r1_audits, "KMQ")
    for version, rows in (("v0.13", transfers(bell13_audits, "AB")), ("v0.13r1", r1_replays)):
        path = ROOT / "docs" / "experiments" / version / "replay.csv"
        generated[path] = as_csv(rows)
    for path, data in generated.items():
        if not path.exists() or path.read_text(encoding="utf-8") != data:
            yield path, data
    pilot = rc7_site.four_tower_blocks(ROOT)
    grid = rc7_site.question_grid(ROOT)
    targets = {
        "docs/index.html": {"rc7-grid": grid},
        "docs/leaderboard/rc8/index.html": {
            "rc8-rows": rc8_site.repair_rows(ROOT), "rc8-p1-rows": rc8_site.p1_rows(ROOT),
        },
        "docs/leaderboard/rc7/index.html": {
            "rc7-grid": grid, "paired-rows": rc7_site.paired_rows(ROOT),
            **{key: value for key, value in pilot.items() if key.startswith("choices-")},
        },
        "docs/leaderboard/rc7/p1/index.html": pilot,
        "docs/leaderboard/rc6/index.html": {"rc6-pairs": rc6_study.pairs(ROOT), "rc6-costs": rc6_study.costs(ROOT)},
        "docs/leaderboard/rc5/index.html": {"rc5-matrix": matrix},
        "docs/leaderboard/rc4/index.html": {
            "rc4-scores": "\n".join(rc4_study.score_tables(scores)),
            "rc4-replay": "\n".join(rc4_study.replay_buttons(b2)),
        },
        "docs/leaderboard/rc2/index.html": {
            "wcr-scores": rc1_study.wcr_rows(ROOT, generated, blind),
        },
        "docs/leaderboard/compare/index.html": {
            "radar-options": rc1_study.radar_options(ROOT, rc1, blind, generated),
        },
        "docs/leaderboard/rc1/index.html": {
            "faultline-models": rc1_study.model_rows(rc1),
            "faultline-cases": rc1_study.case_rows(),
        },
        "results/README.md": {"archive": index_table(logs)},
        f"benchmarks/{FOG}/README.md": {"pilots": fog_md},
        f"benchmarks/{BELL}/README.md": {"pilots": bell_md},
        f"benchmarks/{BELL13}/README.md": {"pilots": bell13_md, "diagnostics": bell13_diag_md},
        f"benchmarks/{BELL13R1}/README.md": {"pilots": r1_md, "diagnostics": r1_diag_md},
        "docs/experiments/v0.14/index.html": {
            "rage-board": rage_study.board(rage), "duel": rage_study.spotlight(rage),
        },
        "docs/models/archive/index.html": {"stats": stats(logs), "blind": blind_rows(logs)},
        "docs/experiments/v0.11/index.html": {"fog-pilots": fog},
        "docs/experiments/v0.12/index.html": {"bell-pilots": bell},
        "docs/experiments/v0.13/index.html": {
            "bell13-pilots": bell13_html,
            "bell13-diag": bell13_diag_html,
        },
        "docs/experiments/v0.13r1/index.html": {
            "bell13r1-pilots": r1_html,
            "spotlight": spotlight(r1_audits),
            "transfers": transfer_table(r1_replays),
            "bell13r1-diag": r1_diag_html,
        },
    }
    for page in sorted((ROOT / "docs").rglob("index.html")):
        if page.relative_to(ROOT / "docs").parts[0] == "en":
            continue
        if "<!-- header:start -->" in page.read_text(encoding="utf-8"):
            target = page.relative_to(ROOT).as_posix()
            targets.setdefault(target, {}).update(shell(page.relative_to(ROOT / "docs")))
    targets["docs/play/index.html"] = {}
    targets["docs/v0.10-replay/index.html"] = {}
    targets["docs/replay/index.html"] = {}
    for target, blocks in targets.items():
        path = ROOT / target
        original = text = path.read_text(encoding="utf-8")
        for name, body in blocks.items():
            text = replace_block(text, name, body)
        if path.suffix == ".html":
            for dest, output in bilingual(path, text, generated):
                if not dest.exists() or dest.read_text(encoding="utf-8") != output:
                    yield dest, output
        elif text != original:
            yield path, text


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on stale output without writing")
    args = parser.parse_args()
    for path, text in changes():
        if args.check:
            parser.error(f"{path.relative_to(ROOT)} is stale. Run python -m scripts.update_archive")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"Updated {path.relative_to(ROOT)}")
