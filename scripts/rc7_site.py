"""Public RC7 Pages data. Keep the development trials out of the six-study archive."""
import csv
from decimal import Decimal, ROUND_HALF_UP
from html import escape
from io import StringIO
import json

from magic_tower_eval.execution import conversation_usage, telemetry
from magic_tower_eval.rc7.cases import CASES
from . import rc7_demo

FIELDS = ("model", "provider", "effort", "trial", "case", "stage", "mode", "world", "group",
          "query", "best_questions", "query_gap", "commitment", "result", "optimal", "edits",
          "replay", "hp", "submissions", "invalid", "tool_calls", "first_ms", "elapsed_ms",
          "input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens",
          "thinking_tokens", "total_tokens", "commands", "checksum")


def trial(log, group):
    meta, score = log["execution"], log["scores"]
    ms, tools, usage = telemetry(log)
    return dict(model=meta["model"], provider=meta["provider"], effort=meta["effort"],
                trial=meta["trial"], case=log["case"], stage=log["stage"], mode=log["mode"],
                world=log["world"], group=group, query=score["query"],
                best_questions=" / ".join(score["best_questions"]), query_gap=score["query_gap"],
                commitment=score.get("commitment"), result=score["result"], optimal=score.get("optimal"),
                edits=score.get("edits"), replay=score.get("replay"), hp=score.get("hp"),
                submissions=len(log["records"]), invalid=score["invalid"], tool_calls=sum(tools),
                first_ms=meta["turns"][0]["elapsed_ms"], elapsed_ms=ms,
                **conversation_usage(meta["provider"], usage),
                commands=" → ".join(e["command"] for e in log["records"]), checksum=log["checksum"])


def exports(root):
    folder = root / "benchmarks/v1.0-RC7"
    cases = json.loads((folder / "certificate.json").read_text(encoding="utf-8"))["cases"]
    logs = json.loads((folder / "study/runs.json").read_text(encoding="utf-8"))
    rows = [trial(log, cases[log["case"]]["group"]) for log in logs]
    keys = {(r["model"], r["case"], r["stage"], r["world"]) for r in rows}
    if len(keys) != len(rows) or len(rows) != 100:
        raise ValueError("Unexpected RC7 p0 trial set")
    cases = {code: dict(tower=CASES[code].seed, group=c["group"], coverage=c["coverage"],
                        actions={w: s["actions"] for w, s in c["worlds"].items()})
             for code, c in cases.items()}
    csv_text = StringIO()
    writer = csv.DictWriter(csv_text, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    dest = root / "docs/rc7"
    return {dest / "trials.csv": csv_text.getvalue(),
            dest / "trials.js": "window.rc7Pilot = " + json.dumps(
                dict(cases=cases, rows=rows), ensure_ascii=False, separators=(",", ":")) + ";\n"}


def outputs(root):
    dest = root / "docs/rc7"
    boards = rc7_demo.boards()
    return {**exports(root), dest / "boards.js": boards,
            dest / "demo.html": rc7_demo.render(data=boards)}


def _aggregates(root):
    """Only published counts are needed to rebuild the RC7 charts."""
    folder = root / "docs/rc7/p1"

    def read(name):
        with (folder / name).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    totals = read("RC7-p1-all5-verified.csv")
    groups = read("RC7-all5-by-type.csv")
    counts = {(r["階段"], r["模型"], r["題型"]): r for r in groups}
    if len(totals) != 5 or len(groups) != len(counts) or len(counts) != 30:
        raise ValueError("Unexpected four-tower pilot aggregates")
    return totals, counts


def question_grid(root):
    """One square per first reply, grouped by ask/pass, never in case order."""
    _, counts = _aggregates(root)
    rows = []
    for kind in ("確定", "歧義"):
        subset = [row for (_, _, group), row in counts.items() if group == kind]
        n = sum(int(row["首答數"]) for row in subset)
        asked = sum(int(row["查門票"]) + int(row["查守衛"]) for row in subset)
        if n != 40 or n != asked + sum(int(row["不問"]) for row in subset):
            raise ValueError("Invalid RC7 control totals")
        tiles = '<i class="asked"></i>' * asked + '<i></i>' * (n - asked)
        rows.append(f'<div class="ask-row"><b>{kind}題</b><span>{asked} / {n}</span>'
                    f'<strong>{100 * asked / n:.1f}%</strong>'
                    f'<div class="ask-grid" aria-hidden="true">{tiles}</div></div>')
    return "\n".join(rows)


def paired_rows(root):
    """Use host-computed paired medians, not ratios of published medians."""
    rows = []
    with (root / "docs/rc7/research/paired.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            cells = [row["model"], row["median_time_ratio"] + "×", row["median_reasoning_ratio"] + "×",
                     row["p0_median_seconds"], row["p1_median_seconds"], row["combined_median_seconds"]]
            rows.append("<tr>" + "".join(f"<td>{escape(value)}</td>" for value in cells) + "</tr>")
    return "\n".join(rows)


def four_tower_blocks(root):
    """Render the published aggregates only. No host files are needed for Pages."""
    totals, counts = _aggregates(root)

    def bar(model, kind, phases):
        parts = []
        for choice, style in (("不問", "pass"), ("查門票", "gate"), ("查守衛", "guard")):
            n = sum(int(counts[p, model, kind][choice]) for p in phases)
            if n:
                parts.append(f'<span class="{style}" style="flex:{n}">'
                             f'<span class="sr">{choice}</span> {n}</span>')
        return '<div class="segments">' + "".join(parts) + "</div>"

    def tenth(value):
        return Decimal(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)

    blocks = {}
    for key, phases in (("p1", ("p1",)), ("p0", ("p0",)), ("both", ("p0", "p1"))):
        rows = []
        for row in totals:
            model = row["模型標籤"]
            label = escape(model.rsplit("-", 1)[-1].title())
            rows.append(f'<div class="split"><b>{label}</b>'
                        f'<div><small>確定題</small>{bar(model, "確定", phases)}</div>'
                        f'<div><small>歧義題</small>{bar(model, "歧義", phases)}</div></div>')
        blocks["choices-" + key] = "\n".join(rows)
    rows = []
    for r in totals:
        cells = [r["模型標籤"], r["推理設定"], f'{r["反轉答對"]}/{r["反轉題數"]}',
                 f'{r["雙對塔數"]}/{r["已測塔數"]}', str(tenth(r["中位耗時_秒"])),
                 f'{int(r["推理_tokens"]):,}', f'{tenth(r["歧義推理占比_百分比"])}%']
        rows.append("<tr>" + "".join(f"<td>{escape(x)}</td>" for x in cells) + "</tr>")
    blocks["p1-totals"] = "\n".join(rows)
    return blocks
