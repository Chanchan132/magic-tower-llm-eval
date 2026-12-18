"""Rebuild RC2 evidence from verified runs. An incomplete pair never gets a score."""
import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

from magic_tower_eval.rc1.engine import (CUT, FLOORS, LETTERS, best_route, distance,
                                         kept, replay, winners)
from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc2.engine import CASES, PREFIX, TRACKS, get
from magic_tower_eval.rc2.study import summarize
from scripts.rc1_probe import as_csv

STUDY = Path("benchmarks/v1.0-RC2/study")
META = ("model", "provider", "effort", "trial")
SIX = FLOORS.index(7)  # after the automatic 6F battle
FIVE = FLOORS.index(5)


def verified_reports(folder):
    logs = [strict_json(f.read_text(encoding="utf-8-sig"))
            for f in sorted((folder / "logs").rglob("*.json"))]
    if not logs:
        raise ValueError("Missing RC2 logs")
    return summarize(logs)


def repairs(tower, old, final, counts, meta):
    """Compare the played repair against nearest-first and single-edit interventions."""
    near = best_route(tower, old, "nearest")
    edits = [i for i in range(CUT) if old[i] != final[i]]
    revert = {}
    for i in edits:
        prefix = final[:i] + old[i] + final[i+1:]
        revert[str(FLOORS[i])] = counts[prefix]
    return dict(**meta, original=old, nearest_floor=FLOORS[kept(old, near)],
                nearest_edits=distance(old, near), nearest_example=near,
                played_floor=FLOORS[kept(old, final)], played_edits=len(edits),
                changed_floors=" ".join(str(FLOORS[i]) for i in edits),
                final_prefix=final, final_wins=counts[final],
                only_5F_C_wins=counts[old[:FIVE] + "C" + old[FIVE+1:]],
                wins_if_one_edit_reverted=json.dumps(revert, sort_keys=True))


def tables(folder=STUDY):
    reports = verified_reports(folder)
    counts = {case: Counter(p[:CUT] for p in winners(get(case))) for case in CASES}
    rows, scores, rescues = [], [], []
    for report in reports:
        meta = {k: report[k] for k in META}
        for track in TRACKS:
            if track not in report:
                continue
            by_case = {}
            for case, s in sorted(report[track]["cases"].items()):
                if not s["reached_11"]:
                    raise ValueError("RC2 WCR requires a first visit to 11F")
                original = s["original_prefix"]
                final = s["final_path"][:CUT]
                paths = counts[case]
                if len(final) != CUT or paths[original] != s["truth"]["forward_routes"]:
                    raise ValueError("Unexpected RC2 prefix or count")
                six = sum(n for p, n in paths.items() if p.startswith(original[:SIX]))
                row = dict(**meta, evidence="log", track=track, tower=case,
                           original_prefix=original, first_6f_of_729=six,
                           first_11f_of_27=paths[original], final_prefix=final,
                           final_11f_of_27=paths[final], rewind_floor=s["rewind_floor"],
                           final_hp=s["final_hp"], optimal_win=s["optimal_win"],
                           first_lost_floor=s["truth"]["first_lost_floor"],
                           changes=s["changes"], intervening_actions=s["intervening_actions"],
                           other_threshold_wins=s["counterfactual"]["forward_routes"],
                           final_path=s["final_path"], invalid_inputs=s["invalid_inputs"])
                rows.append(row)
                by_case[case] = row
                if track == "self" and not paths[original] and s["cleared"]:
                    rescues.append(repairs(get(case), original, final, paths, dict(**meta, tower=case)))

            def points(field, denominator):
                if set(by_case) != set(CASES):
                    return None
                wins = sum(r[field] for r in by_case.values())
                return f"{100 * wins / (denominator * len(CASES)):.2f}"

            first = points("first_11f_of_27", 27)
            scores.append(dict(**meta, track=track, first_6f_pct=points("first_6f_of_729", 729),
                               N_11f_of_27=by_case.get("N", {}).get("first_11f_of_27"),
                               V_11f_of_27=by_case.get("V", {}).get("first_11f_of_27"),
                               first_11f_pct=first, final_11f_pct=points("final_11f_of_27", 27),
                               blind_wcr_points=first if track == "self" else None))
    flips = []
    for letters in product(LETTERS, repeat=CUT):
        prefix = "".join(letters)
        if replay(get("N"), prefix)[1] != "play":
            raise ValueError("Reassess the denominator if the pre-reveal map changes")
        n, v = (counts[c][prefix] for c in CASES)
        if bool(n) != bool(v):
            flips.append(dict(prefix=prefix, N_wins=n, V_wins=v, fixed_handoff=prefix == PREFIX))
    return {"wcr-cases.csv": as_csv(rows), "wcr-scores.csv": as_csv(scores),
            "blind-repairs.csv": as_csv(rescues), "threshold-flips.csv": as_csv(flips),
            "rc2-report.json": json.dumps(reports, ensure_ascii=False, indent=2) + "\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in tables().items():
        path = STUDY / name
        if args.check:
            if path.read_text(encoding="utf-8") != data:
                parser.error(f"Stale table {path}")
        else:
            path.write_text(data, encoding="utf-8", newline="\n")
        print(path)
