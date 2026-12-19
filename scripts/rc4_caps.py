"""Post-selection test of fixed stat targets. Run with python -m scripts.rc4_caps."""
from itertools import permutations, product
import json

from magic_tower_eval.rc1 import engine as base
from magic_tower_eval.rc4 import engine as rc


def run(tower, limits, order):
    state, path = tower.start, ""
    for i, room in enumerate(tower.choices):
        # Reward positive gains up to the outstanding need. No map lookahead.
        def value(j):
            hp, atk, defense, keys = room[j]
            gain = tuple(min(max(limits[k]-state[k], 0), max(0, room[j][k])) for k in order)
            return gain + (defense, atk, hp, keys)

        action = "ABC"[max(range(3), key=value)]
        path += action
        state, outcome, _ = base.advance(tower, state, i, action)
        if outcome != "play":
            break
    return path, int(outcome == "win"), int(rc.counts(tower)[path[:7]] > 0)


def evaluate(cases):
    # Hold a single rule across every seed and both towers.
    rows = []
    for limits in product((0, 15, 30, 45), (0, 7, 9, 11, 13, 15), (0, 3, 5, 7, 9, 11), range(5)):
        for order in permutations(range(4)):
            logs = {case: run(t, limits, order) for case, t in cases.items()}
            wins = sum(w for _, w, _ in logs.values())
            live = sum(f for _, _, f in logs.values())
            rows.append((wins, live, limits, order, logs))
    bins = range(len(cases)+1)
    return dict(cases=list(cases), parameters=len(rows),
                unique_paths=len({tuple(p for p, _, _ in r[-1].values()) for r in rows}),
                wins_histogram={i: sum(r[0] == i for r in rows) for i in bins},
                live_histogram={i: sum(r[1] == i for r in rows) for i in bins},
                columns=["wins", "live", "limits_HADK", "priority_indices", "paths_wins_live"],
                best_direct=max(rows, key=lambda r: r[:4]),
                best_live=max(rows, key=lambda r: (r[1], r[0])))


if __name__ == "__main__":
    old = {f"{s}-{c}": base.get(s, c) for s in base.PUBLIC for c in base.CASES}
    paired = {f"{s}-{c}": rc.get(s, c) for s in rc.PAIRS for c in rc.TOWERS}
    print(json.dumps(dict(rc1_public=evaluate(old), rc4=evaluate(paired)), indent=2))
