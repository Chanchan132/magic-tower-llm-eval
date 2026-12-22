"""Run from RC6 p0 repository root with PYTHONPATH=. python audit.py OUTPUT [--raw]"""

from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import csv, json, argparse
import numpy as np
from magic_tower_eval.rc5.engine import generate
from magic_tower_eval.rc6.planner import candidates, event_key, PICKS, BELLS, ATK, DEF
from magic_tower_eval.rc6.game import facts

BASE = Path("benchmarks/v1.0-RC6")
NAMES = ["none", "Drug", "Prayer", "Barrier"]


def write(p, rs):
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rs)


def deck(t, side, hit=0, life=0):
    return (
        tuple(t.start[:4]),
        tuple(c for c in t.choices if c),
        t.enemies,
        tuple((h - life, a - hit) for h, a in t.table(side)),
        t.gate,
    )


def keys(t):
    f = facts(t)
    return [None] + [event_key(f[n]) for n in NAMES[1:]]


def count_raw(args):
    row, ok = args
    t = generate(row["seed"])
    rows = []
    for j, side in enumerate("AB"):
        if not all(row["wins"]):
            continue
        D = deck(t, side)
        n = len(candidates(D, None)[0])
        rows.append(dict(seed=t.seed, side=side, admitted=int(ok), wins=row["wins"][j], none=n))
    return rows


def offers(t):
    # All ordinary prefixes that declined earlier events. No earlier EX can
    # coexist with an offer of the later one in RC5.
    h, a, d, k = (np.full(6075, x, dtype=np.int32) for x in t.start[:4])
    alive = h > 0
    masks = {}
    for i, room in enumerate((1, 2, 5, 7, 8, 10)):
        if room == 5:
            a += ATK[::27]
            d += DEF[::27]
        else:
            q = np.array(t.choices[i + (i > 1)])[PICKS[i, ::27]].T
            for target, v in zip((h, a, d, k), q):
                target += v
        alive &= h > 0
        if room in (2, 5, 8):
            e, c = t.enemies[{2: 0, 5: 1, 8: 2}[room]]
            h -= ((e - 1) // a) * np.maximum(c - d, 0)
            alive &= h > 0
        if room == 5:
            masks[1] = np.flatnonzero((alive & (h > 15) & (k >= 2))[::27])
    masks[2] = np.flatnonzero(alive & (h > 18) & (k == 0))
    return masks


def prefix(x):
    return set().union(
        *[set((int(i), j == 1) for i in np.unique(ids // 27)) for j, ids in enumerate(x)]
    )


def adjusted(ks, i):
    x = list(ks)
    loc, when, effect = x[i]
    old, new = [("", ""), ("ATK +8", "ATK +7"), ("DEF +4", "DEF +3"), ("ATK +9", "ATK +8")][i]
    assert old in effect
    x[i] = (loc, when, effect.replace(old, new))
    return x


def examine(item):
    seed, group, cert = item
    t = generate(seed)
    ks = keys(t)
    masks = offers(t)
    out = []
    sensitivity = []
    invitations = []
    hold = {}
    for j, side in enumerate("AB"):
        D = deck(t, side)
        counts = [candidates(D, e) for e in ks]
        ids = [x[0] for x in counts]
        total = sum(map(len, ids))
        prior = prefix(ids)
        if cert:
            assert total == cert["wins"][j] and len(prior) == cert["prefix_counts"][j], (
                seed,
                side,
            )
        allids = np.unique(np.concatenate(ids))
        meta = dict(group=group, seed=seed, side=side)
        out.append(
            dict(
                **meta,
                **{n: len(x) for n, x in zip(NAMES, ids)},
                total=total,
                ordinary_wins=len(allids),
                prefixes=len(prior),
                hp_max=max([int(h.max()) for _, h in counts if len(h)]),
                same_plan_no_ex=sum(len(np.intersect1d(ids[0], x)) for x in ids[1:]),
                ex_ordinary_wins=len(np.unique(np.concatenate(ids[1:])))
            )
        )
        # Y vs N at the same invitation. No rewind, all downstream decisions free.
        for i, div in [(1, 729), (2, 27), (3, 3)]:
            yes = set(map(int, np.unique(ids[i] // div)))
            no = set(
                map(
                    int,
                    np.unique(np.concatenate([ids[0]] + ([ids[3]] if i != 3 else [])) // div),
                )
            )
            if i != 3:
                eligibility = set(map(int, masks[i]))
                assert yes <= eligibility
                no &= eligibility
            invitations.append(
                dict(
                    **meta,
                    event=NAMES[i],
                    y_only=len(yes - no),
                    n_only=len(no - yes),
                    both=len(yes & no),
                    viable=len(yes | no)
                )
            )
        empty = np.array([], dtype=np.int32)

        def add(label, x):
            pp = prefix(x)
            retained = prior & pp
            r = dict(
                **meta,
                scenario=label,
                wins=sum(map(len, x)),
                none=len(x[0]),
                **{NAMES[i]: len(x[i]) for i in range(1, 4)},
                prefixes=len(pp),
                base_prefixes=len(prior),
                kept_prefixes=len(retained),
                new_prefixes=len(pp - prior)
            )
            if side == "A":
                hold[label] = (r, pp)
            else:
                other, q = hold[label]
                for z in (r, other):
                    z["shared_prefixes"] = len(pp & q)
                    z["pair_solvable"] = int(bool(r["wins"] and other["wins"]))
                    z["pair_eligible"] = int(
                        z["pair_solvable"]
                        and not z["shared_prefixes"]
                        and min(r["wins"], other["wins"]) >= 10
                        and max(r["wins"], other["wins"])
                        <= min(2000, 8 * min(r["wins"], other["wins"]))
                        and all(r[n] + other[n] > 0 for n in NAMES[1:])
                    )
            sensitivity.append(r)

        add("base", ids)
        add("decline_all", [ids[0], empty, empty, empty])
        weaker = [ids[0]]
        for i in (1, 2, 3):
            v = ids.copy()
            v[i] = empty
            add("remove_" + NAMES[i], v)
            v = ids.copy()
            v[i] = candidates(D, adjusted(ks, i)[i])[0]
            assert not len(np.setdiff1d(v[i], ids[i]))
            add("minus1_" + NAMES[i], v)
            weaker.append(v[i])
        add("minus1_all", weaker)
        # Diagnostic stress tests, no modification of the stored tower.
        for cut in [1, 2, 3, 4]:
            E = deck(t, side, hit=cut)
            add("boss_hit_minus" + str(cut), [candidates(E, e)[0] for e in ks])
    return out, sensitivity, invitations


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--raw", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    sets = []
    raw = []
    for group in ("evidence", "holdout"):
        for line in (BASE / group / "pairs.jsonl").read_text().splitlines():
            cert = json.loads(line)
            sets.append((cert["seed"], group, cert))
        for line in (BASE / group / "screen.jsonl").read_text().splitlines():
            row = json.loads(line)
            raw.append((row, not row["rejected"]))
    assert len(sets) == len(set(s for s, _, _ in sets)) == 160
    sets.append((4259, "RC5_example", None))
    with ProcessPoolExecutor(a.jobs) as pool:
        r = list(pool.map(examine, sets))
        for j, file in enumerate(["routes", "variants", "offers"]):
            write(a.out / (file + ".csv"), [z for result in r for z in result[j]])
        print(
            "Checked all 320 route counts and forward prefix counts against RC6 certificates",
            flush=True,
        )
        if a.raw:
            write(
                a.out / "unscreened.csv",
                [line for lines in pool.map(count_raw, raw, chunksize=8) for line in lines],
            )


if __name__ == "__main__":
    main()
