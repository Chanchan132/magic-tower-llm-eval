"""Reproduce the RC5 preview from redacted commands and a local p0 checkout."""
import argparse
import csv
from functools import lru_cache
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MODELS = ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gemini-helium", "gemini-4-hydrogen")
CONDITIONS = ("Hint", "Hint+")
# Replace the suffix beginning with the actual rewind. These are referee
# interventions on tower A, not further trials or model responses.
ALTERNATIVES = {
    "gpt-6.2-sol": [
        [f"R5 P {x} {8-x}", "C", "C", "A", "Y", "B", "B", "A"]
        for x in (0, 1, 2)
    ],
    "gemini-4-hydrogen": [
        ["R2 C", f"BELL {n}", f"P 0 {2*n}", "C", "C", "C", "Y", "B", "B", "A"]
        for n in (0, 3, 4)
    ],
}


def table(name, rows, write):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path = HERE / name
    if write:
        path.write_text(out.getvalue(), encoding="utf-8", newline="\n")
    elif path.read_text(encoding="utf-8") != out.getvalue():
        raise ValueError(f"Replay disagrees with {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("referee", type=Path, help="RC5 checkout at 999770a")
    parser.add_argument("--write", action="store_true", help="regenerate the two CSV files")
    args = parser.parse_args()
    if not (args.referee / "magic_tower_eval/rc5/study.py").is_file():
        parser.error("Pass a local RC5 checkout. See README.md.")
    sys.path.insert(0, str(args.referee.resolve()))
    from magic_tower_eval.rc5.engine import SLOTS, apply, finish, generate, options
    from magic_tower_eval.rc5.oracle import audit
    from magic_tower_eval.rc5.study import run, setup, verify

    tower = generate(4259, 10)
    data = json.loads((HERE / "runs.json").read_text(encoding="utf-8"))
    records = {(r["condition"], r["tower"], r["model"]): r for r in data}
    expected = [(h, c, m) for h in CONDITIONS for c in "AB" for m in MODELS]
    if len(data) != 20 or set(records) != set(expected):
        raise ValueError("Expected exactly one run per model, tower and condition")

    @lru_cache(None)
    def wins(side, i, state):
        # Count complete paths including each legal EX reply separately.
        if state.hp <= 0:
            return 0
        if i == len(SLOTS):
            return int(finish(tower, state, side)[1] == "win")
        slot = SLOTS[i]
        return sum(wins(side, i+1, apply(tower, state, slot, move) if move else state)
                   for move in options(state, slot) or ("",))

    def trace(side, moves):
        game = setup(tower, side, "hint")
        counts, lost, rewind = [], "", ""
        for cmd in moves:
            slot = SLOTS[len(game.path)]
            if game.status != "play" or game.submit(cmd) != (cmd != "INVALID"):
                raise ValueError("Unexpected command or rejection")
            if cmd.startswith("R"):
                rewind = cmd
            if game.rewind and cmd != "INVALID":
                # submit already settles the boss and spends the key at the last action.
                n = (wins(side, len(game.path), game.state) if game.status == "play"
                     else int(game.status == "win"))
                if counts and counts[-1] and not n:
                    lost = f"{slot} {cmd}"
                counts.append(n)
        if game.status == "play":
            raise ValueError("Incomplete replay")
        return game, rewind, counts, lost

    results, probes = [], []
    for side in "AB":
        oracle = audit(tower).sides[side]
        total = wins(side, 0, tower.start)
        if total != oracle.wins:
            raise ValueError("Different route counts")
        print(side, total, "winning paths,", sum(n for (_, ex), n in oracle.builds.items()
                                                 if ex == "Prayer"), "with Prayer")
    for condition, side, model in expected:
        row = records[condition, side, model]
        moves = row["commands"]
        stream = iter(moves)
        log = run(tower, side, "hint", reply=lambda _: next(stream))
        score = verify(log)
        if log["checksum"] != row["public_checksum"] or len(log["records"]) != len(moves):
            raise ValueError(f"Checksum or length mismatch for {model} {side} {condition}")
        game, rw, counts, lost = trace(side, moves)
        prayer = score["events"]["Prayer"]
        results.append(dict(
            condition=condition, tower=side, model=model, effort=row["effort"],
            result=score["result"], hp=score["hp"], optimal=score["optimal"],
            forward_of_27=score["forward_of_27"], lost_at=score["first_lost_slot"],
            rewind=rw, paths_after_rewind=counts[0] if counts else None, lost_again=lost,
            first_8F=log["prefix"][6], final_8F=game.path[6] if len(game.path) > 6 else "",
            prayer_seen=prayer["discovered"], prayer_first=prayer["first"],
            ability=score["ability"], min_edits=score["minimum_edits"], edits=score.get("edits"),
            min_replay=score["minimum_replay"], replay=score.get("replay"), invalid=score["invalid"],
            **{k+"_"+part: score[k][part] for k in ("ER", "DR", "SR") for part in ("n", "d")}))
        if (condition, side) == ("Hint+", "A"):
            cut = moves.index(rw)
            for i, suffix in enumerate([moves[cut:], *ALTERNATIVES.get(model, [])]):
                g, _, ns, loss = trace(side, moves[:cut] + suffix)
                probes.append(dict(model=model, source="simulation" if i else "observed",
                                   commands_from_rewind=" / ".join(suffix),
                                   paths_after_each_command=" / ".join(map(str, ns)),
                                   lost_again=loss, result=g.status, hp=g.state.hp))
    table("cases.csv", results, args.write)
    table("replays.csv", probes, args.write)
    for condition in CONDITIONS:
        rows = [r for r in results if r["condition"] == condition]
        print(condition, sum(r["result"] == "win" for r in rows), "wins,",
              sum(r["optimal"] for r in rows), "optimal,",
              sum(r["invalid"] for r in rows), "invalid commands")
    print("OK — 20 public runs and 6 additional simulations")


if __name__ == "__main__":
    main()
