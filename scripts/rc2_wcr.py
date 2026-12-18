"""Reproduce the published RC2 WCR tables, keeping blind and handed-off histories separate."""
import argparse
import csv
from pathlib import Path

from magic_tower_eval.rc1.engine import CUT, FLOORS, winners
from magic_tower_eval.rc1.protocol import strict_json
from magic_tower_eval.rc2.engine import CASES, TASKS, TRACKS, Game, get
from magic_tower_eval.rc2.study import summarize
from scripts.rc1_probe import as_csv

STUDY = Path("benchmarks/v1.0-RC2/study")
META = ("model", "provider", "effort", "trial")
SIX = FLOORS.index(7)  # after the automatic 6F battle


def read_games():
    logs = [strict_json(f.read_text(encoding="utf-8-sig"))
            for f in sorted((STUDY / "logs/gemini-helium").glob("*.json"))]
    reports = summarize(logs)  # verify every original event, score and checksum
    if len(reports) != 1 or reports[0]["model"] != "gemini-helium" or reports[0]["missing"]:
        raise ValueError("Expected four Helium logs")
    report = reports[0]
    for case, track in TASKS:
        yield {k: str(report[k]) for k in META}, "log", track, case, report[track]["cases"][case]

    # Only routes survived in the other operators' report. Replay legal decisions,
    # without constructing a fake provider log or claiming to verify invalid inputs.
    with (STUDY / "reported-routes.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            track, case = row["track"], row["tower"]
            game = Game(case, track)
            old, final = row["original_prefix"], row["final_path"]
            if track == "self":
                for action in old:
                    game.submit(action)
            if game.old != old or len(old) != CUT or len(final) != len(FLOORS):
                raise ValueError(row)
            if row["rewind_floor"]:
                floor = int(row["rewind_floor"])
                game.submit(f"R{floor} {final[FLOORS.index(floor)]}")
            for action in final[len(game.path):]:
                game.submit(action)
            scores = game.scores()
            if (scores["invalid_inputs"] or game.path != final or not scores["cleared"]
                    or scores["final_hp"] != float(row["final_hp"])):
                raise ValueError(row)
            yield {k: row[k] for k in META}, "report", track, case, scores


def tables():
    rows, groups = [], {}
    for settings, source, track, case, scores in read_games():
        key = tuple(settings.values())
        by_case = groups.setdefault(key, {})
        if (case, track) in by_case:
            raise ValueError(f"Duplicate {key} {case} {track}")
        old = scores["original_prefix"]
        final = scores["final_path"][:CUT]
        paths = winners(get(case))

        def count(prefix):
            return sum(path.startswith(prefix) for path in paths)

        if not scores["reached_11"] or count(old) != scores["truth"]["forward_routes"]:
            raise ValueError("Expected a complete first visit to 11F")
        row = dict(**settings, evidence=source, track=track, tower=case,
                   original_prefix=old, first_6f_of_729=count(old[:SIX]),
                   first_11f_of_27=count(old), final_prefix=final, final_11f_of_27=count(final),
                   rewind_floor=scores["rewind_floor"], final_hp=scores["final_hp"],
                   optimal_win=scores["optimal_win"])
        rows.append(row)
        by_case[case, track] = row

    def points(wins, denominator):
        return f"{100 * wins / (denominator * len(CASES)):.2f}"

    pairs = []
    for key, group in sorted(groups.items()):
        if set(group) != set(TASKS):
            raise ValueError(f"Incomplete pair {key}")
        for track in TRACKS:
            n, v = (group[c, track] for c in CASES)
            first = n["first_11f_of_27"] + v["first_11f_of_27"]
            final = n["final_11f_of_27"] + v["final_11f_of_27"]
            blind = track == "self"
            pairs.append(dict(**dict(zip(META, key)), track=track,
                              first_6f_pct=points(n["first_6f_of_729"] + v["first_6f_of_729"], 729),
                              N_11f_of_27=n["first_11f_of_27"], V_11f_of_27=v["first_11f_of_27"],
                              first_11f_pct=points(first, 27), final_11f_pct=points(final, 27),
                              blind_wcr_points=points(first, 27) if blind else None))
    return {"wcr-cases.csv": as_csv(rows), "wcr-scores.csv": as_csv(pairs)}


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
