"""Check the Bot snapshots, optionally regenerating the experiments in temporary storage."""
import argparse
import csv
from gzip import open as gzip_open
from hashlib import file_digest
from importlib.util import find_spec
import json
import os
from pathlib import Path
from subprocess import PIPE, run
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
RC5 = ROOT / "benchmarks/v1.0-RC5"
RC6 = ROOT / "benchmarks/v1.0-RC6"


def verify_files(folder):
    """Check both the contents and the inventory without importing optional packages."""
    expected = {}
    for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        checksum, name = line.split("  ", 1)
        if name in expected:
            raise ValueError(f"Duplicate entry: {name}")
        expected[name] = checksum
    files = {p.relative_to(folder).as_posix(): p for d in ("evidence", "holdout")
             for p in (folder / d).rglob("*") if p.is_file() and not p.name.startswith(".")}
    if not expected or files.keys() != expected.keys():
        raise ValueError(f"Inventory mismatch in {folder}: missing {sorted(expected.keys() - files.keys())}, "
                         f"unexpected {sorted(files.keys() - expected.keys())}")
    for name, path in files.items():
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != expected[name]:
                raise ValueError(f"Checksum mismatch: {path}")
    return len(files)


def check():
    for folder in (RC5, RC6):
        print(f"{folder.name}: {verify_files(folder)} Bot evidence files verified", flush=True)


def command(*args, capture=False):
    """Run the documented offline entry points and surface child process errors."""
    result = run([sys.executable, *map(str, args)], cwd=ROOT, check=True, stdout=PIPE if capture else None,
                 encoding="utf-8", env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1"})
    return result.stdout


def compare(actual, expected):
    if expected.suffix == ".gz":
        # gzip containers can differ between platforms. Compare the actual CSV.
        with gzip_open(actual, "rb") as a, gzip_open(expected, "rb") as b:
            while True:
                block = a.read(1024 * 1024)
                equal = block == b.read(1024 * 1024)
                if not equal or not block:
                    break
    else:
        equal = actual.read_text(encoding="utf-8") == expected.read_text(encoding="utf-8")
    if not equal:
        raise ValueError(f"Reproduction mismatch: {expected}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_report(logs, report):
    """RC6.1 adds timing and provider fields. Compare every field in the frozen report."""
    expected = read(report)
    actual = json.loads(command("-m", "magic_tower_eval", "rc5", "report", logs, capture=True))
    actual["groups"] = [{k: new[k] for k in old}
                        for old, new in zip(expected["groups"], actual["groups"], strict=True)]
    if actual != expected:
        raise ValueError(f"Report mismatch: {report}")


def check_fork(logs, table):
    with table.open(encoding="utf-8", newline="") as stream:
        expected = list(csv.DictReader(stream))
    for path, row in zip(sorted(logs.glob("*.json")), expected, strict=True):
        log = read(path)
        commands = [event["raw"] for event in log["records"]]
        actual = {k: log[k] for k in ("mode", "actor", "case", "checksum")}
        actual.update(first=commands[0], commands=" / ".join(commands))
        actual.update({k: str(log["scores"][k]) for k in ("result", "hp", "optimal")})
        if actual != row:
            raise ValueError(f"Fork mismatch: {path.name}")


def rebuild_rc5(work):
    evidence = RC5 / "evidence"
    base = work / "base"
    command("-m", "scripts.rc5_prototype", "--out", base, capture=True)
    for name in ("barrier.csv", "certificates.json", "cases.csv"):
        compare(base / name, evidence / name)
    check_report(base / "logs", evidence / "report.json")
    print("RC5: verified 252 Bot games and six certificates", flush=True)

    cli = ("-m", "magic_tower_eval", "rc5")
    extra, fork = work / "extra", work / "fork"
    command(*cli, "generate", "--seed", 4290, "--limit", 26, "--active-hp", "--drug-fork",
            "--out", work / "strict-search.json")
    compare(work / "strict-search.json", evidence / "strict-search.json")
    command(*cli, "bots", "--seed", 4315, "--out", extra, capture=True)
    check_report(extra, evidence / "strict-report.json")
    for mode in ("hint", "full"):
        command(*cli, "bots", "--seed", 4260, "--suite", "fork", "--mode", mode, "--out", fork,
                capture=True)
    check_report(fork, evidence / "point-report.json")
    check_fork(fork, evidence / "fork.csv")
    print("RC5: verified 42 extra games and 72 allocation controls", flush=True)

    groups = [(4203, 4259, 4279, 4260, 4264, 4281), (4203, 4259, 4279, "--barrier", 8), (4315,)]
    lines = "".join(command("-m", "scripts.rc5_crosscheck", *args, capture=True) for args in groups)
    if lines != (evidence / "independent.txt").read_text(encoding="utf-8"):
        raise ValueError("Independent RC5 count mismatch")
    for module, name in (("rc5_sweep", "sweep.json"), ("rc5_ex", "ex.csv")):
        text = command("-m", "scripts." + module, capture=True)
        if text != (evidence / name).read_text(encoding="utf-8"):
            raise ValueError(f"Reproduction mismatch: {name}")
    print("RC5: independent counts, policy sweep and EX decisions match", flush=True)


def rebuild_rc6(work, jobs):
    evidence = RC6 / "evidence"
    cli = ("-m", "magic_tower_eval", "rc6")
    command(*cli, "verify-batch", evidence, "--jobs", jobs)
    probe, holdout = work / "probe", work / "holdout"
    command("-m", "magic_tower_eval.rc6.probe", evidence, "--out", probe)
    for name in ("probe-7548-B.csv", "route-mix.csv"):
        compare(probe / name, evidence / name)
    command(*cli, "screen", holdout, "--start", 7766, "--count", 32, "--limit", 1600,
            "--jobs", jobs)
    command("-m", "magic_tower_eval.rc6.holdout", holdout, "--out", holdout, "--jobs", jobs)
    for name in ("screen.jsonl", "pairs.jsonl", "games.csv.gz", "rates.csv", "vs-adaptive.csv"):
        compare(holdout / name, RC6 / "holdout" / name)
    print("RC6: 339,968 development, 400 follow-up and 12,288 holdout games match", flush=True)

    report = ROOT / "reports/rc6-ex"
    dest = work / "ex"
    command(report / "audit.py", dest, "--raw", "--jobs", jobs)
    for script in ("repair", "example", "metrics"):
        command(report / f"{script}.py", dest)
    for table in ("example", "routes", "variants", "offers", "unscreened", "optimal"):
        compare(dest / f"{table}.csv", report / f"{table}.csv")
    print("RC6: all six EX analysis tables match")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", choices=("rc5", "rc6", "all"),
                        help="Slow full comparison. RC6 requires the optional NumPy dependency.")
    parser.add_argument("--jobs", default=2, type=int, help="Worker processes for RC6")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.rebuild and not __debug__:
        parser.error("Run without -O. The research scripts use assertions.")
    check()
    if not args.rebuild:
        return
    if args.rebuild in ("rc6", "all") and find_spec("numpy") is None:
        parser.error('Install the optional dependencies with python -m pip install ".[rc6]"')
    with TemporaryDirectory(prefix="magic-tower-") as folder:
        if args.rebuild in ("rc5", "all"):
            rebuild_rc5(Path(folder))
        if args.rebuild in ("rc6", "all"):
            rebuild_rc6(Path(folder), args.jobs)


if __name__ == "__main__":
    main()
