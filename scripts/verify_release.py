"""Check all six public release candidates with local referees and no model calls."""
from collections import Counter
from pathlib import Path
from subprocess import run
import sys

from magic_tower_eval.records import load_logs, normalize_all

ROOT = Path(__file__).resolve().parents[1]
COUNTS = {1: 112, 2: 25, 3: 24, 4: 220, 5: 36, 6: 24}


def check(rc):
    if rc in (1, 2, 4):
        path = ROOT / f"benchmarks/v1.0-RC{rc}/study/logs"
    elif rc == 3:
        path = ROOT / "reports/rc3-261208/cases.csv"
    else:
        path = ROOT / f"reports/rc{rc}-4259/runs.json"
    logs = load_logs([path], rc)
    # The RC5 manual checksum is independent of model. Equal move sequences
    # by different players are expected in a deterministic environment.
    rows = list(normalize_all(logs))
    keys = [(x["model"], x["effort"], x["trial"], x["seed"], x["case"], x["track"],
             x["layout"], x["condition"], x["budget"]) for x in rows]
    if len(rows) != COUNTS[rc] or len(set(keys)) != len(rows):
        raise ValueError(f"RC{rc} archive count or duplicate mismatch")
    if rc in (5, 6):
        from magic_tower_eval.rc5.study import report as rc5_report
        from magic_tower_eval.rc6.study import report as rc6_report
        (rc5_report if rc == 5 else rc6_report)(logs)
        if sum(x["submissions"] for x in rows) != {5: 658, 6: 451}[rc]:
            raise ValueError("Submission count mismatch")
    print(f"RC{rc}: {len(logs)} verified", dict(Counter(r["outcome"] or r["track"] for r in rows)),
          flush=True)


def main():
    if not __debug__:
        raise SystemExit("Run without -O. Independent research checks use assertions.")
    for rc in COUNTS:
        check(rc)
    for script in ("reports/rc3-261208/verify.py", "reports/rc5-4259/replay.py",
                   "reports/rc5-4259/ex/analysis.py", "reports/rc6-4259/replay.py",
                   "scripts/replay_data.py"):
        run([sys.executable, script], cwd=ROOT, check=True)
    print(f"RC1–RC6: {sum(COUNTS.values())} public records verified. Replay tables and tapes match.")


if __name__ == "__main__":
    main()
