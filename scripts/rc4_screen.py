"""Offline candidate search. No model output or bot result enters fixture selection."""
from collections import Counter, defaultdict
from dataclasses import replace
from itertools import combinations, product
import argparse

from magic_tower_eval.rc1 import engine as base
from magic_tower_eval.rc4 import engine as rc


def candidates(t):
    """Group final builds by the largest boss HP they can beat for each hit."""
    states = []
    for path in map("".join, product("ABC", repeat=9)):
        (hp, atk, armor, keys), status, _ = base.replay(t, path)
        if status == "play":
            for dh, da, dd, dk in t.choices[-1]:
                if hp+dh > 0 and keys+dk:
                    states.append((path[:7], hp+dh, atk+da, armor+dd, keys+dk))
    options = {}
    for hit in (*range(11, 21), 22, 24, 26, 30):
        caps = defaultdict(list)
        for h, life, atk, armor, keys in states:
            # Strictly positive HP after every counter. Infinite capacity exceeds the scan.
            capacity = atk * (1 + (life-1)//(hit-armor)) if hit > armor else float("inf")
            caps[capacity].append((h, keys))
        counts = [Counter() for _ in range(5)]
        for cap in sorted(caps, reverse=True):
            for h, keys in caps[cap]:
                for gate in range(1, min(keys, 4)+1):
                    counts[gate][h] += 1
            if cap <= 160:
                for gate in range(1, 5):
                    n = counts[gate]
                    if 4 <= len(n) <= 100 and 3 <= max(n.values()) <= 22 and len(set(n.values())) >= 2:
                        options.setdefault((gate, hit, len(n)), (cap, frozenset(n)))
            if len(counts[4]) > 100:
                break
    seen = set()
    for (g, d, n), (c, p) in options.items():
        for (u, hit, m), (b, q) in options.items():
            if d < hit and g == u and p.isdisjoint(q) and (p, q) not in seen:
                seen.add((p, q))
                yield (n*m, g, c, d, b, hit), p, q


def crossover(live, other):
    choices = []
    for h in live:
        costs = [rc.cost(h, w) for w in other]
        m, r = min(costs)
        steps, edits = min((b, a) for a, b in costs)
        if steps < r:
            choices.append((r-steps, m, r, edits, steps, h))
    return max(choices)[-1] if choices else None


def mirrors(t):
    groups = defaultdict(list)
    wins = rc.counts(t)
    for h in map("".join, product("ABC", repeat=7)):
        state, status, _ = base.replay(t, h)
        if status == "play" and h not in wins:
            groups[state].append(h)
    pairs = []
    for histories in groups.values():
        if len(histories) < 2:
            continue
        eligible = []
        for h in histories:
            costs = [(rc.cost(h, w), w) for w in wins]
            m, r = min(costs)[0]
            first = 7-r
            cmds = {w[first] for c, w in costs if c == (m, r)}
            if m <= 3 and len(cmds) == 1:
                eligible.append((h, m, first, cmds.pop(), any(c[1] < r for c, _ in costs)))
        for (h, m, i, a, x), (k, n, j, b, y) in combinations(eligible, 2):
            if i != j and k[i] != a and h[j] != b:
                pairs.append((x != y, m == n, -base.distance(h, k), -m-n, abs(i-j), h, k))
    return max(pairs)[-2:] if pairs else None


def select(seed, reverse=False):
    t = base.get(seed, "J")
    for (_, g, c, d, b, hit), p, q in sorted(candidates(t), reverse=True)[:300]:
        x = crossover(p, q)
        y = crossover(q, p) if x else None
        if not y:
            continue
        bosses = ((g, c, d), (g, b, hit))
        left, right = [replace(t, gate=gate, enemies=t.enemies[:-1]+((hp, power),))
                       for gate, hp, power in bosses]
        if rc.counts(left).keys() != p or rc.counts(right).keys() != q:
            raise ValueError("Capacity scan disagrees with the judge")
        ma, mb = mirrors(left), mirrors(right)
        if ma and mb:
            shared = (y, x) if reverse else (x, y)
            probes = tuple(rc.optimum(right if h in p else left, h, "edits") for h in shared)
            return rc.Pair(bosses, shared, ma, mb), probes
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seeds", type=int, nargs="+")
    parser.add_argument("--reverse", action="store_true", help="Swap checkpoint order")
    args = parser.parse_args()
    for seed in args.seeds:
        print(seed, select(seed, args.reverse), flush=True)
