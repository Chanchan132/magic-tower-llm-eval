"""Replay the public RC3 table with the original standalone referee."""
import csv
from pathlib import Path
import sys

if len(sys.argv) != 2 or not (Path(sys.argv[1]) / "magic_tower_eval/rc3/study.py").is_file():
    raise SystemExit("Usage: python reports/rc3-261208/verify.py PATH_TO_RC3_CHECKOUT")
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from magic_tower_eval.rc3.study import run, verify

with Path(__file__).with_name("cases.csv").open(encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
seen = set()
for row in rows:
    key = (row["model"], row["trial"], row["tower"], row["track"])
    actions = row["commands"].split(" / ")
    commands = iter(actions)
    log = run(row["tower"], row["track"], row["model"], lambda _: next(commands),
              provider=row["provider"], effort=row["effort"], trial=int(row["trial"]))
    errors, s = verify(log)
    actual = dict(seed=log["seed"], prefix=s["original_prefix"], final_path=s["final_path"],
                  rewind=s["rewind_floor"] or "", changes=s["changes"],
                  minimum=s["truth"]["minimum_changes"], replayed=s["replayed_slots"],
                  rounds=s["boss_rounds"], hp=s["final_hp"], optimal=s["optimal_win"],
                  invalid=s["invalid_inputs"])
    if errors or key in seen or len(actions) != len(log["events"]) or any(
            str(value) != row[k] for k, value in actual.items()):
        raise ValueError(f"RC3 mismatch: {key}")
    seen.add(key)
expected = {(model, trial, case, track)
            for model in ("gpt-6.3-astra", "gpt-6.2-sol", "gemini-4-hydrogen", "gemini-helium")
            for trial in (("1", "2") if model.startswith("gpt-") else ("1",))
            for case in ("P", "T") for track in ("self", "handoff")}
if seen != expected:
    raise ValueError("Unexpected RC3 coverage")
print("RC3 verified 16 first trials and 8 repeats")
