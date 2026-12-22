"""Compute the principal figures in the note from the CSV files."""

import csv, json
from pathlib import Path
from statistics import mean
import argparse


def report(folder):
    def load(file):
        with (folder / (file + ".csv")).open(encoding="utf-8-sig") as f:
            return [r for r in csv.DictReader(f) if r["seed"] != "4259"]

    raw = load("unscreened")
    b = [r for r in raw if r["side"] == "B" and int(r["none"])]
    print(
        "Both originally solvable:",
        len(raw) // 2,
        "B solvable without EX:",
        len(b),
        "minimum winning routes:",
        min(int(r["wins"]) for r in b),
    )
    overlap = {
        row["seed"]: row["common"]
        for sub in ("evidence", "holdout")
        for row in map(
            json.loads,
            (Path("benchmarks/v1.0-RC6") / sub / "screen.jsonl").read_text().splitlines(),
        )
    }
    free = {int(r["seed"]) for r in raw if r["side"] == "A" and int(r["none"])} & {
        int(r["seed"]) for r in b
    }
    print("Both neutral", len(free), "of which disjoint", sum(not overlap[i] for i in free))
    for side in "AB":
        rows = [r for r in load("routes") if r["side"] == side]
        assert len(rows) == 160
        print(side, "towers", len(rows))
        for name in ["none", "Drug", "Prayer", "Barrier"]:
            shares = [int(r[name]) / int(r["total"]) for r in rows]
            print(
                name,
                "exists",
                sum(x > 0 for x in shares),
                "required",
                sum(x == 1 for x in shares),
                "mean share",
                round(100 * mean(shares), 2),
                "at least 90%",
                sum(x >= 0.9 for x in shares),
            )
        for name in ["Drug", "Prayer", "Barrier"]:
            offers = [r for r in load("offers") if r["side"] == side and r["event"] == name]
            print(
                name,
                "Y only/N only/both",
                [sum(int(r[k]) for r in offers) for k in ["y_only", "n_only", "both"]],
                "switching towers",
                sum(int(r["y_only"]) > 0 and int(r["n_only"]) > 0 for r in offers),
            )
        for g in ["evidence", "holdout"]:
            orig = [r for r in load("optimal") if r["side"] == side and r["group"] == g]
            print(
                g,
                {
                    k: sum(int(r[k]) for r in orig)
                    for k in [
                        "histories",
                        "requires_some_ex",
                        "Prayer_required",
                        "Drug_required",
                        "Barrier_required",
                        "ties",
                    ]
                },
            )
        variants = [r for r in load("variants") if r["side"] == side]
        for label in dict.fromkeys(r["scenario"] for r in variants):
            x = [r for r in variants if r["scenario"] == label]
            print(
                label,
                "solvable",
                sum(int(r["wins"]) > 0 for r in x),
                "total wins",
                sum(int(r["wins"]) for r in x),
                "equal-weight prefix retention %",
                round(
                    100 * mean(int(r["kept_prefixes"]) / int(r["base_prefixes"]) for r in x), 2
                ),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    report(p.parse_args().out)
