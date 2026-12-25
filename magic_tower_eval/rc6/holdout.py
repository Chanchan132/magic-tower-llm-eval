"""Out-of-sample test of one fixed rule. Keep all outcomes outside the development matrix."""

import argparse
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from io import StringIO
from pathlib import Path
from collections import Counter, defaultdict

from .analysis import write_table
from .cohort import admitted
from .experiment import prepare, play, score
from .game import Session
from .bots import settings
from ..rc5.study import grade

ARMS = ("quiet", "adaptive", "alternative")
INDICES = range(336, 400)


def test_seed(entry):
    sol, t, ck, profile = prepare(entry)
    output = []
    for side in "AB":
        for i in INDICES:
            opening = None
            for arm in ARMS:
                session, commands = play(t, side, i, arm, ck[side])
                row = score(session, side, i, arm, commands, profile, sol)
                replay = Session(t, side, *settings(arm))
                for cmd in commands:
                    if not replay.submit(cmd):
                        raise ValueError("Invalid command")
                g = replay.game
                if arm == "quiet":
                    opening = g.original
                if opening != g.original or g.path != session.game.path:
                    raise ValueError("Opening or replay mismatch")
                actual = grade(g, side)
                if (actual["result"], actual["hp"], actual["optimal"]) != (
                    row["result"],
                    row["hp"],
                    bool(row["optimal"]),
                ):
                    raise ValueError("Incorrect score")
                output.append(row)
    return output


def run(root, out, jobs):
    seeds = admitted(root / "screen.jsonl")
    if len(seeds) != 32 or seeds[0]["seed"] < 7766:
        raise ValueError("Expected 32 new seeds after 7765")
    out.mkdir(exist_ok=True, parents=True)
    totals = defaultdict(Counter)
    data = StringIO()
    writer = None
    per_seed = []
    with ProcessPoolExecutor(jobs) as pool:
        for entry, rows in zip(seeds, pool.map(test_seed, seeds), strict=True):
            if writer is None:
                writer = csv.DictWriter(data, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
            writer.writerows(rows)
            ref = {(r["case"], r["opening"]): r for r in rows if r["arm"] == "adaptive"}
            change = Counter()
            for r in rows:
                base = ref[r["case"], r["opening"]]
                for side in ("AB", r["case"]):
                    c = totals[side, r["arm"]]
                    c["n"] += 1
                    c["win"] += r["result"] == "win"
                    c["optimal"] += r["optimal"]
                    c["pre11_loss"] += r["live"] == ""
                    c["asks"] += r["asks"]
                    c["actions"] += r["actions"]
                    for k in ("win", "optimal"):
                        a, b = (
                            (base["result"] == "win", r["result"] == "win")
                            if k == "win"
                            else (base[k], r[k])
                        )
                        c[k + "_gain"] += b > a
                        c[k + "_loss"] += a > b
                        if side == "AB" and r["arm"] == "alternative":
                            change[k + "_delta"] += int(b) - int(a)
            per_seed.append(dict(seed=entry["seed"], **change))
            print(entry["seed"], dict(change), flush=True)
    with (
        (out / "games.csv.gz").open("xb") as f,
        gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=6) as gz,
    ):
        gz.write(data.getvalue().encode())
    write_table(out / "rates.csv", [dict(side=s, arm=a, **c) for (s, a), c in totals.items()])
    write_table(out / "vs-adaptive.csv", per_seed)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    run(args.root, args.out, args.jobs)
