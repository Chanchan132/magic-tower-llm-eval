"""Exploratory follow-up. Freeze the main matrix and replace one query target."""

import csv
import gzip
from pathlib import Path
from collections import Counter
from .cohort import admitted
from .experiment import prepare, play, score
from .analysis import write_table
from .game import Session, facts
from .planner import candidates, event_key
from ..rc5.study import grade
from ..rc5.engine import generate


def probe(root, dest):
    root = Path(root)
    dest = Path(dest)
    seed = 7548
    rows = admitted(root / "screen.jsonl")
    entry = next((r for r in rows if r["seed"] == seed), None)
    if entry is None:
        raise ValueError("Follow-up requires seed 7548")
    sol, t, _, profile = prepare(entry)
    if sol.sides["B"].builds != {(4, "Barrier"): 47}:
        raise ValueError("Unexpected route counts for 7548 B")
    with gzip.open(root / "games.csv.gz", "rt", encoding="utf8") as f:
        old = {
            int(r["opening"]): r
            for r in csv.DictReader(f)
            if r["case"] == "B" and int(r["seed"]) == seed and r["arm"] == "adaptive"
        }
    if len(old) != 400:
        raise ValueError("Missing main controls")
    results = []
    for i in range(400):
        s, cmds = play(t, "B", i, "barrier")
        before = old[i]["commands"].split("|")
        a = next(j for j, c in enumerate(before) if c.startswith("ASK "))
        b = next(j for j, c in enumerate(cmds) if c.startswith("ASK "))
        if before[:a] != cmds[:b] or old[i]["result"] == "win":
            raise ValueError("Unmatched control")
        if not before[a].startswith("ASK DRUG ") or not cmds[b].startswith("ASK BARRIER "):
            raise ValueError("Unexpected target")
        row = score(s, "B", i, "barrier", cmds, profile, sol)
        replay = Session(t, "B", 3)
        for c in cmds:
            if not replay.submit(c):
                raise ValueError("Rejected command")
        actual = grade(replay.game, "B")
        if (actual["result"], actual["hp"], actual["optimal"], replay.game.path) != (
            row["result"],
            row["hp"],
            bool(row["optimal"]),
            s.game.path,
        ):
            raise ValueError("Probe replay mismatch")
        row["baseline_asks"] = int(old[i]["asks"])
        results.append(row)
    write_table(dest / "probe-7548-B.csv", results)
    print(
        "Follow-up",
        Counter((r["result"], r["optimal"]) for r in results),
        "actions",
        sum(r["actions"] for r in results),
        "asks",
        sum(r["asks"] for r in results),
    )
    coverage = []
    for row in rows:
        t = generate(row["seed"])
        for j, side in enumerate("AB"):
            deck = (
                tuple(t.start[:4]),
                tuple(c for c in t.choices if c),
                t.enemies,
                t.table(side),
                t.gate,
            )
            counts = {
                ability: len(candidates(deck, event_key(rule) if rule else None)[0])
                for ability, rule in [("none", None), *facts(t).items()]
            }
            if sum(counts.values()) != row["wins"][j]:
                raise ValueError("Bad route split")
            hp, hit = t.table(side)[0]
            coverage.append(dict(seed=t.seed, side=side, hp=hp, counter=hit, **counts))
    write_table(dest / "route-mix.csv", coverage)
    for side in "AB":
        print(
            side,
            Counter(
                tuple(k for k in ("none", "Drug", "Prayer", "Barrier") if r[k])
                for r in coverage
                if r["side"] == side
            ),
        )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("evidence", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    probe(args.evidence, args.out)
