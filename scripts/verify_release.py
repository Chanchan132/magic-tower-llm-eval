"""Check all six public release candidates with local referees and no model calls."""
from pathlib import Path
from subprocess import run
import sys

from magic_tower_eval import release
from scripts import rc62, verify_prototypes

ROOT = Path(__file__).resolve().parents[1]


def main():
    if not __debug__:
        raise SystemExit("Run without -O. Independent research checks use assertions.")
    verify_prototypes.check()
    inputs = list(release.verified_inputs(ROOT, check_reports=True))
    entries = [entry for entry, _ in inputs]
    print(release.summary(entries), flush=True)
    if release.as_csv(entries) != (ROOT / "docs/records/records.csv").read_text(encoding="utf-8"):
        raise ValueError("Stale records.csv. Run python -m scripts.update_archive")
    for path, expected in rc62.outputs(ROOT, inputs).items():
        if expected != path.read_text(encoding="utf-8"):
            raise ValueError(f"Stale {path.name}. Run python -m scripts.update_archive")
    print("RC6.2 profiles, timelines and decision graphs match the judges.", flush=True)
    for script in ("reports/rc3-261208/verify.py", "reports/rc5-4259/replay.py",
                   "reports/rc5-4259/ex/analysis.py", "reports/rc6-4259/replay.py",
                   "scripts/replay_data.py"):
        run([sys.executable, script], cwd=ROOT, check=True)
    print(f"RC1–RC6: {len(entries)} public records verified. Replay tables and tapes match.")


if __name__ == "__main__":
    main()
