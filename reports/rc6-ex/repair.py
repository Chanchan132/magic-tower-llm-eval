"""Use the same original 11F histories as RC6, checking exact minimum repair costs."""

from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import argparse, csv
import numpy as np
from audit import (
    BASE,
    NAMES,
    PICKS,
    BELLS,
    ATK,
    DEF,
    generate,
    keys,
    deck,
    candidates,
    offers,
    write,
)
import gzip
from magic_tower_eval.rc6.bots import OPENINGS
from magic_tower_eval.rc6.planner import BUILDS

INDEX = {}
BMAP = {}
for idx in range(6075):
    row = PICKS[:, idx * 27]
    INDEX[tuple(int(i) for i in row[:6])] = idx
for i, (b, a, d) in enumerate(BUILDS):
    BMAP[(b, a)] = i


def map_opening(o):
    p, inv, _ = OPENINGS[o]
    bell = int(p["4"].split()[1])
    a = int(p["5"].split()[1])
    coords = tuple(
        ["ABC".index(p[i]) for i in ("1", "2")]
        + [BMAP[bell, a]]
        + ["ABC".index(p[i]) for i in ("7", "8", "10")]
    )
    return INDEX[coords]


ORD = np.array([map_opening(i) for i in range(400)])
ANS = np.array([1 + (o[1] == "Y") for o in OPENINGS])


def encode(idxs, ex):
    c = idxs * 27
    p = PICKS[:, c]
    return [p[0], p[1], BELLS[c], ATK[c], DEF[c], ex, p[3], p[4], p[5]]


def solve(old, new):
    if not len(new[0]):
        return np.full(len(old[0]), 999, dtype=np.int16)
    # Rows are archived histories. Columns are successful, event-specific prefixes.
    diffs = [x[:, None] - y[None, :] for x, y in zip(old, new)]
    e = [k != 0 for k in diffs]
    first = e[:3] + [e[3] | e[4]] + e[5:]
    # Voluntary stat transfers cost one edit. New declines and vanished offers cost zero.
    change = (
        e[:3]
        + [diffs[3] * diffs[4] < 0]
        + [e[5] & (new[5][None, :] != 0) & ((old[5][:, None] != 0) | (new[5][None, :] != 1))]
        + e[6:]
    )
    m = sum(x.astype(np.int16) for x in change)
    steps = np.maximum.reduce(
        [a.astype(np.int16) * r for a, r in zip(first, (7, 6, 5, 4, 3, 3, 2, 1))]
    )
    # A rewind covers at most seven ordinary decisions.
    return np.min(m * 8 + steps, axis=1)


def assess(args):
    group, seed, side, logs = args
    t = generate(seed)
    off = np.zeros(225, dtype=np.int16)
    off[offers(t)[1]] = 1
    off = np.repeat(off, 27)
    which = np.array([int(r["opening"]) for r in logs])
    ref = ORD[which]
    orig = encode(ref, off[ref] * ANS[which])
    by = []
    for i, event in enumerate(keys(t)):
        ids, h = candidates(deck(t, side), event)
        idxs = np.unique(ids // 27)
        offer = off[idxs] * (2 if i == 1 else 1)
        by.append(solve(orig, encode(idxs, offer)))
    z = np.stack(by)
    best = z.min(axis=0)
    assert np.all(
        best == np.array([int(r["min_edits"]) * 8 + int(r["min_replay"]) for r in logs])
    ), (seed, side)
    win = z == best
    out = dict(
        group=group,
        seed=seed,
        side=side,
        histories=len(logs),
        direct_possible=int((best == 0).sum()),
    )
    for k, name in enumerate(NAMES):
        out[name + "_possible"] = int(win[k].sum())
        out[name + "_required"] = int((win[k] & (win.sum(axis=0) == 1)).sum())
    out["ties"] = int((win.sum(axis=0) > 1).sum())
    out["requires_some_ex"] = int((~win[0]).sum())
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    aa = p.parse_args()
    inp = {}
    for g in ["evidence", "holdout"]:
        with gzip.open(BASE / g / "games.csv.gz", "rt") as f:
            for r in csv.DictReader(f):
                if r["case"] in ["A", "B"] and r["arm"] == "quiet" and r["live"] != "":
                    inp.setdefault((g, int(r["seed"]), r["case"]), []).append(r)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(assess, ([*k, v] for k, v in inp.items())))
    assert len(rows) == 320 and sum(r["histories"] for r in rows) == 106408
    write(aa.out / "optimal.csv", rows)
    print(
        "Matched the archived optimum on",
        sum(r["histories"] for r in rows),
        "original histories",
    )
