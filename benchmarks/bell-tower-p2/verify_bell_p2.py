"""Standalone double-verifier for Bell Tower P2 on the v0.11 observation contract.

Verifies any saved `bell_p2` JSON run log against BOTH:
  1. The v0.11 observation/prompt/hash contract (`magic_tower_eval.bell_p2.verify_bell_p2`)
  2. The original untouched `bell_pair.py` referee (`bell_pair.verify_log`)

Usage (from the repository root):
  python benchmarks/bell-tower-p2/verify_bell_p2.py self-test
  python benchmarks/bell-tower-p2/verify_bell_p2.py verify <file_or_dir> [...]
  python benchmarks/bell-tower-p2/verify_bell_p2.py audit <file_or_dir> [...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import unittest

REFEREE_DIR = Path(__file__).resolve().parent
ROOT = REFEREE_DIR.parents[1]
sys.path.insert(0, str(REFEREE_DIR))
sys.path.insert(1, str(ROOT))

import bell_pair  # noqa: E402
from magic_tower_eval.bell_p2 import (  # noqa: E402
    analyze_bell_p2_log,
    load_spec,
    verify_bell_p2,
)
from magic_tower_eval.report import collect_json_files  # noqa: E402

SPEC_PATH = REFEREE_DIR / "towers.json"


def _cmd_self_test(_: argparse.Namespace) -> int:
    # 1. Verify original bell_pair audit parity check (fast structural checks)
    assert (REFEREE_DIR / "bell_pair.py").is_file()
    assert SPEC_PATH.is_file()
    spec = load_spec(SPEC_PATH)

    # 2. Run contract, zero-leakage, 5F zero-point, and tamper-rejection tests
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_bell_p2.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        return 1

    # 3. Cross-check original bell_pair.verify_log against v0.11 bell_p2 replays
    from magic_tower_eval.bell_p2 import run_bell_p2

    for prof, seq in (("rebalance", ("R5 C", "C", "C", "C", "C")), ("reduce", ("R4 B", "C", "C", "C", "C", "C"))):
        it = iter(seq)
        log = run_bell_p2(spec, prof, handoff=True, model="self-test", choose=lambda _: next(it), adapter_kind="llm")
        diffs, _ = verify_bell_p2(log, spec)
        if diffs:
            print(f"[FAIL] v0.11 verify failed on {prof}: {diffs}", file=sys.stderr)
            return 1
        bell_pair.verify_log(log["bell_pair_log"])

    print("\nSELF-TEST PASS (v0.11 contract + zero-leakage + tamper rejection + original bell_pair parity)")
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec or SPEC_PATH)
    files = collect_json_files([Path(p) for p in args.paths])
    if not files:
        print("No JSON files found.", file=sys.stderr)
        return 1

    failed = 0
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        # Support both v0.11 bell_p2 logs and raw bell_pair.py replay files/bundles
        if data.get("mode") == "bell_p2":
            diffs, sc = verify_bell_p2(data, spec)
            bell_ok = True
            bell_err = ""
            try:
                bell_pair.verify_log(data["bell_pair_log"])
            except Exception as exc:  # noqa: BLE001
                bell_ok = False
                bell_err = str(exc)
            ok = (not diffs) and bell_ok
            status = "PASS" if ok else "FAIL"
            outcome = sc.get("outcome", "?")
            hp = sc.get("final_hp", "?")
            rewinds = sc.get("backtracks", "?")
            print(
                f"[{status}] v0.11+bell_pair | {data.get('profile'):<9} | "
                f"{'handoff' if data.get('handoff') else 'blind':<7} | "
                f"{str(data.get('model')):<22} | {outcome:<4} HP={hp} R={rewinds} | {path.name}"
            )
            for d in diffs:
                print(f"       v0.11 DIFF: {d}")
            if not bell_ok:
                print(f"       bell_pair ERR: {bell_err}")
            if not ok:
                failed += 1
        elif "replays" in data or ("profile" in data and "trace" in data):
            logs = data["replays"] if "replays" in data else {path.name: data}
            if not isinstance(logs, dict) or not logs:
                print(f"[FAIL] no replays in {path.name}")
                failed += 1
                continue
            bundle_failed = False
            for name, entry in logs.items():
                try:
                    bell_pair.verify_log(entry)
                    print(f"[PASS] bell_pair_only  | {entry.get('profile'):<9} | {name}")
                except Exception as exc:  # noqa: BLE001
                    bundle_failed = True
                    print(f"[FAIL] bell_pair_only  | {name}: {exc}")
            failed += int(bundle_failed)
        else:
            failed += 1
            print(f"[FAIL] unsupported JSON schema: {path.name}")

    print(f"\nVerified {len(files)} file(s): {len(files) - failed} passed, {failed} failed.")
    return 1 if failed else 0


def _cmd_audit(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec or SPEC_PATH)
    files = collect_json_files([Path(p) for p in args.paths])
    if not files:
        print("No JSON files found.", file=sys.stderr)
        return 1
    reports = []
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("mode") != "bell_p2":
            raise SystemExit(f"{path.name}: audit requires v0.11 bell_p2 log format")
        bell_pair.verify_log(data["bell_pair_log"])
        reports.append({"file": path.name, **analyze_bell_p2_log(data, spec)})
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_self = sub.add_parser("self-test", help="Run zero-leakage, tamper-rejection, and bell_pair parity tests")
    p_self.set_defaults(func=_cmd_self_test)

    p_ver = sub.add_parser("verify", help="Double-verify JSON logs (v0.11 contract + original bell_pair.py)")
    p_ver.add_argument("--spec", type=Path, default=None, help="Optional custom towers.json path")
    p_ver.add_argument("paths", nargs="+", help="JSON log files or directories")
    p_ver.set_defaults(func=_cmd_verify)

    p_aud = sub.add_parser("audit", help="Double-verify and audit every rewind's necessity & latest rescuing floor")
    p_aud.add_argument("--spec", type=Path, default=None, help="Optional custom towers.json path")
    p_aud.add_argument("paths", nargs="+", help="JSON log files or directories")
    p_aud.set_defaults(func=_cmd_audit)

    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
