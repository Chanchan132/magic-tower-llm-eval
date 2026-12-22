"""Paired descriptive statistics. A bootstrap unit is a complete twin seed."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .bots import MAIN, BUDGET
from .cohort import admitted, screen, certificates
from .experiment import tasks, batch, EXTRA_COUNT


def game_moves(r):
    return tuple(c for c in r["commands"].split("|") if not c.startswith("ASK "))


def data_by_seed(root):
    with gzip.open(root / "games.csv.gz", "rt", encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        groups = groupby(reader, key=lambda r: int(r["seed"]))
        expected = list(tasks())
        for row in admitted(root / "screen.jsonl"):
            seed, group = next(groups, (None, ()))
            if seed != row["seed"]:
                raise ValueError("Missing or reordered seed")
            records = list(group)
            keys = [(r["case"], int(r["opening"]), r["arm"]) for r in records]
            if keys != expected:
                raise ValueError("Unexpected or duplicate task")
            yield seed, dict(zip(keys, records))
        if next(groups, None):
            raise ValueError("Unexpected seed")


def tally(c, r):
    c["n"] += 1
    c[r["result"]] += 1
    c["live"] += r["live"] == "1"
    c["dead_end"] += r["live"] == "0"
    c["pre11_loss"] += not r["live"]
    c["live_rewind"] += r["live"] == "1" and bool(r["rewind"])
    c["rescued"] += r["live"] == "0" and r["result"] == "win"
    c["direct"] += not r["rewind"] and r["result"] == "win"
    c["rewinds"] += bool(r["rewind"])
    c["asked"] += int(r["asks"]) > 0
    for k in ("optimal", "actions", "asks", "ERn", "ERd", "DRn", "DRd", "SRn"):
        c[k] += int(r[k])


def contrast(c, base, other):
    c["n"] += 1
    a, b = game_moves(base), game_moves(other)
    c["action_changed"] += a != b
    for name, goal in [
        ("win", lambda r: r["result"] == "win"),
        ("optimal", lambda r: r["optimal"] == "1"),
    ]:
        left, right = goal(base), goal(other)
        c[name + "_gain"] += right and not left
        c[name + "_loss"] += left and not right
        c[name + "_both"] += left and right
        c[name + "_neither"] += not left and not right


def write_table(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def summarize(root, output=None):
    root = Path(root)
    dest = Path(output or root)
    totals = defaultdict(Counter)
    comparisons = defaultdict(list)
    per_seed = []
    all_runs = Counter()
    qcounts = Counter()
    seeds = []
    for seed, group in data_by_seed(root):
        seeds.append(seed)
        diffs = defaultdict(Counter)
        unique = set()
        for (case, index, arm), r in group.items():
            track = "self" if len(case) == 1 else "handoff"
            all_runs[track] += 1
            all_runs["commands"] += int(r["actions"]) + int(r["asks"])
            queries = [c for c in r["commands"].split("|") if c.startswith("ASK ")]
            if (
                len(queries) != int(r["asks"])
                or len(queries) > BUDGET[arm]
                or len(set(queries)) != len(queries)
            ):
                raise ValueError("Invalid query trace")
            if r["result"] not in ("win", "dead", "locked"):
                raise ValueError("Nonterminal or invalid trial")
            unique.add((case, game_moves(r)))
            if track == "self" and arm in MAIN:
                all_runs["primary"] += 1
            if arm == "ignored":
                if game_moves(r) != game_moves(group[case, index, "quiet"]):
                    raise ValueError("Placebo changed actions")
                active = group[case, index, "adaptive"]
                if queries != [c for c in active["commands"].split("|") if c.startswith("ASK ")]:
                    raise ValueError("Placebo got different questions")
                all_runs["placebo_checks"] += 1
            if track == "handoff" and (r["live"] == "1") != (case in ("A1", "B2")):
                raise ValueError("Handoff class mismatch")
            tracks = (
                ["handoff"]
                if track == "handoff"
                else (
                    (["primary"] if arm in MAIN else [])
                    + (["panel"] if index < EXTRA_COUNT else [])
                )
            )
            for name in tracks:
                for q in queries:
                    qcounts[name, arm, q] += 1
                for side in ("AB", case[0]):
                    tally(totals[name, arm, side], r)
                    if arm != "quiet":
                        contrast(diffs[name, arm, side], group[case, index, "quiet"], r)
        all_runs["unique_game_traces"] += len(unique)
        for k, c in diffs.items():
            comparisons[k].append(c)
            if k[0] == "primary":
                per_seed.append(dict(seed=seed, side=k[2], **c))
    if not seeds:
        raise ValueError("Empty evidence")
    measures = "n win optimal dead locked live dead_end pre11_loss rewinds live_rewind direct rescued asked asks actions ERn ERd DRn DRd SRn".split()
    stats = [
        dict(track=k[0], arm=k[1], side=k[2], **{m: c[m] for m in measures})
        for k, c in totals.items()
    ]
    write_table(dest / "rates.csv", stats)
    write_table(dest / "by-seed.csv", per_seed)
    write_table(
        dest / "questions.csv",
        [dict(track=k[0], arm=k[1], query=k[2], n=v) for k, v in sorted(qcounts.items())],
    )
    # The two towers, all openings and both strategies remain in the same cluster.
    draws = np.random.default_rng(61222).integers(len(seeds), size=(10000, len(seeds)))
    contrasts = []
    for (track, arm, side), counts in comparisons.items():
        if len(counts) != len(seeds):
            raise ValueError("Incomplete paired data")
        values = Counter()
        for c in counts:
            values.update(c)
        item = dict(track=track, arm=arm, side=side, **values)
        for metric in ("win", "optimal"):
            pct = np.array(
                [100 * (c[metric + "_gain"] - c[metric + "_loss"]) / c["n"] for c in counts]
            )
            ci = np.quantile(pct[draws].mean(axis=1), [0.025, 0.975])
            item.update(
                {
                    metric + "_pp": round(float(pct.mean()), 4),
                    metric + "_lo": round(float(ci[0]), 4),
                    metric + "_hi": round(float(ci[1]), 4),
                    metric + "_seeds_up": int(sum(pct > 0)),
                    metric + "_seeds_down": int(sum(pct < 0)),
                }
            )
        contrasts.append(item)
    write_table(dest / "paired.csv", contrasts)
    meta = dict(
        seed_count=len(seeds),
        first_seed=seeds[0],
        last_seed=seeds[-1],
        runs=all_runs["self"] + all_runs["handoff"],
        **dict(all_runs),
        bootstrap_unit="seed",
        bootstrap_samples=10000,
        bootstrap_seed=61222,
        panel_is_subset=True,
    )
    (dest / "summary.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(meta)
    return meta


def verify_batch(root, jobs):
    """Re-run policies and referee from scratch and compare uncompressed logs."""
    root = Path(root)
    rows = [json.loads(s) for s in (root / "screen.jsonl").read_text(encoding="utf8").splitlines()]
    with ProcessPoolExecutor(jobs) as pool:
        expected = pool.map(screen, [r["seed"] for r in rows])
        if list(expected) != rows:
            raise ValueError("Screen changed")
    pairs = [json.loads(s) for s in (root / "pairs.jsonl").read_text(encoding="utf8").splitlines()]
    if pairs != certificates(root / "screen.jsonl", jobs):
        raise ValueError("Pair certificate mismatch")
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        batch(root / "screen.jsonl", tmp / "games.csv.gz", jobs)
        with gzip.open(root / "games.csv.gz") as left, gzip.open(tmp / "games.csv.gz") as right:
            while True:
                data = left.read(1024 * 1024)
                if data != right.read(1024 * 1024):
                    raise ValueError("Replay mismatch")
                if not data:
                    break
        summarize(root, tmp)
        for f in tmp.glob("*"):
            if f.suffix in (".csv", ".json") and f.read_bytes() != (root / f.name).read_bytes():
                raise ValueError(f"Incorrect report {f.name}")
    print("OK — regenerated the screen, certificates, Bot trials and tables.")
