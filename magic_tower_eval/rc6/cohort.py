"""Select pairs on mechanical criteria only. No policies or player scores."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..rc5.engine import generate
from ..rc5.oracle import audit


from .game import facts


# Independent vector enumeration for screening only. The host verifies every
# admitted pair with RC5 Audit before play. Before the gate keys only increase,
# so Drug and Prayer cannot coexist, and Barrier excludes both.
def screen(seed):
    from .planner import candidates, event_key
    import numpy as np

    t = generate(seed)
    wins = []
    before = []
    active = set()
    for side in "AB":
        d = tuple(t.start[:4]), tuple(c for c in t.choices if c), t.enemies, t.table(side), t.gate
        n = 0
        prior = set()
        for name, f in [("none", None), *facts(t).items()]:
            ids, hp = candidates(d, event_key(f) if f else None)
            if len(ids):
                active.add(name)
            n += len(ids)
            prior.update((int(i), name == "Drug") for i in np.unique(ids // 27))
        wins.append(n)
        before.append(prior)
    common = len(before[0] & before[1])
    reasons = []
    if common:
        reasons.append("shared_winning_prefix")
    if min(wins) < 10 or max(wins) > 2000 or max(wins) > min(wins) * 8:
        reasons.append("route_count")
    reasons.extend("no_win_" + n for n in ("Drug", "Prayer", "Barrier") if n not in active)
    return dict(
        seed=seed, wins=wins, prefixes=list(map(len, before)), common=common, rejected=reasons
    )


def select(path, start=6000, count=128, limit=3200, jobs=4):
    if not 1 <= count <= limit:
        raise ValueError("Expected 1 <= count <= limit")
    path = Path(path)
    accepted = 0
    with ProcessPoolExecutor(jobs) as pool, path.open("x", encoding="utf8", newline="\n") as f:
        for lo in range(start, start + limit, jobs * 2):
            for row in pool.map(screen, range(lo, min(lo + jobs * 2, start + limit))):
                if not row["rejected"]:
                    accepted += 1
                print(json.dumps(row, separators=(",", ":")), file=f, flush=True)
                if accepted == count:
                    return
    raise ValueError("Too few eligible pairs within the specified limit")


def admitted(path):
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf8").splitlines()]
    if not rows or any(r["seed"] != rows[0]["seed"] + i for i, r in enumerate(rows)):
        raise ValueError("Expected consecutive screen rows")
    return [r for r in rows if not r["rejected"]]


def check_pair(row):
    seed = row["seed"]
    t = generate(seed)
    sol = audit(t)
    if (
        sol.issues()
        or [sol.sides[s].wins for s in "AB"] != row["wins"]
        or [len(sol.sides[s].routes) for s in "AB"] != row["prefixes"]
        or sol.common != row["common"]
    ):
        raise ValueError(f"RC5 oracle disagrees with screen for seed {seed}")
    return sol


def certify(row):
    sol = check_pair(row)
    return dict(
        seed=row["seed"],
        terminals=sol.terminals,
        wins=row["wins"],
        common=sol.common,
        prefix_counts=row["prefixes"],
        digest=[sol.sides[s].digest.hexdigest() for s in "AB"],
        checkpoints={c: list(sol.checkpoint(c)) for c in ("A1", "A2", "B1", "B2")},
    )


def certificates(path, jobs=4):
    with ProcessPoolExecutor(jobs) as pool:
        return list(pool.map(certify, admitted(path)))
