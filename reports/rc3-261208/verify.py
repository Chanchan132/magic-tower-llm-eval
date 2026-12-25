"""Replay the public RC3 table with the integrated referee."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from magic_tower_eval.records import rc3_rows

seen = set()
for log in rc3_rows(Path(__file__).with_name("cases.csv")):
    key = log["model"], str(log["trial"]), log["tower"], log["track"]
    if key in seen:
        raise ValueError(f"Duplicate RC3 row: {key}")
    seen.add(key)
expected = {(model, trial, case, track)
            for model in ("gpt-6.3-astra", "gpt-6.2-sol", "gemini-4-hydrogen", "gemini-helium")
            for trial in (("1", "2") if model.startswith("gpt-") else ("1",))
            for case in ("P", "T") for track in ("self", "handoff")}
if seen != expected:
    raise ValueError("Unexpected RC3 coverage")
print("RC3 verified 16 first trials and 8 repeats")
