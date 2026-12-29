"""Public RC7 Pages data. Keep the development trials out of the six-study archive."""
import csv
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
