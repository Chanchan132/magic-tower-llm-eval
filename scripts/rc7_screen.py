"""Private RC7 p1 draw. The RC6 array planner proposes routes, never scores trials."""
from collections import defaultdict
from functools import lru_cache
from itertools import product

import numpy as np

from magic_tower_eval.rc5 import engine as e, oracle
from magic_tower_eval.rc6 import game, planner
from magic_tower_eval.rc7.cases import Handoff


def winning(t, side, power):
    """Index viable openings by the lowest gate price and Drug decision."""
    fights = (*t.enemies[:-1], (t.enemies[-1][0], power))
    deck = tuple(t.start[:4]), tuple(room for room in t.choices if room), fights, t.table(side), 1
    result = {k: set() for k in range(1, 5)}
    # Keys never decrease before the boss. Drug and Prayer are mutually
    # exclusive, and Barrier requires neither, so these four policies suffice.
    for name, fact in [("none", None), *game.facts(t).items()]:
        ids, _ = planner.candidates(deck, planner.event_key(fact) if fact else None)
        if not len(ids):
            continue
        keys = np.full(len(ids), t.start.keys, dtype=np.int16)
        for i, slot in ((1, "2"), (4, "8"), (7, "12")):
            keys += np.asarray(t.choices[e.REGULAR[slot]])[planner.PICKS[i, ids], 3]
        for gate in result:
            opening_ids = np.unique(ids[keys >= gate] // 27)
            result[gate].update((int(i), name == "Drug") for i in opening_ids)
    return result


def shared_repair(old, groups):
    """All groups here require a rewind. Intersect every tied minimum."""
    shared = None
    for paths in groups:
        best = None
        commands = set()
        for path in paths:
            cost = oracle.cost(old, path)
            if best is None or cost < best:
                best = cost
                commands.clear()
            if cost == best:
                commands.add(oracle.repair_commands(old, path)[0])
        shared = commands if shared is None else shared & commands
        if not shared:
            return False
    return bool(shared)


def shortlist(seed):
    """First complete family in fixed side, guard, gate and opening order."""
    t = e.generate(seed)

    @lru_cache(None)
    def decode(key):
        index, drug = key
        moves = planner.ordinary(index * 27)
        before = tuple(moves[s] for s in e.SLOTS[:4])
        can_take = bool(e.options(e.replay(t, before, "A")[0], "7E"))
        if drug and not can_take:
            raise ValueError("Inconsistent Drug opening")
        moves["7E"] = ("Y" if drug else "N") if can_take else ""
        opening = tuple(moves[s] for s in e.SLOTS[:e.CUT])
        state, status = e.replay(t, opening, "A")
        if status != "play":
            raise ValueError("Nonviable opening")
        return opening, state

    def group(key):
        p, s = decode(key)
        return s.keys, s.bell, p[4]

    low = t.enemies[-1][1]
    for side in "AB":
        a = winning(t, side, low)
        if not 8 <= len(a[1]) <= 1600:
            continue
        for power in range(low + 2, low + 11, 2):
            b = winning(t, side, power)
            for k in (1, 2, 3):
                easy, guard, gate, hard = a[k], b[k], a[k+1], b[k+1]
                if not hard or not guard - gate or not gate - guard:
                    continue
                by_type = defaultdict(list)
                for key in sorted(easy):
                    base = group(key)
                    if base[0] == k:
                        by_type[base].append(key)
                for base in sorted(by_type):
                    keys = by_type[base]
                    g = [i for i in keys if i in guard and i not in gate]
                    h = [i for i in keys if i in gate and i not in guard]
                    certain = [i for i in keys if i in hard]
                    ambiguous = [i for i in keys if i not in guard and i not in gate]
                    if not all((g, h, certain, ambiguous)):
                        continue
                    pairs = []
                    for x, y in product(g, h):
                        px, sx = decode(x)
                        py, sy = decode(y)
                        if sx.hp == sy.hp and sx != sy:
                            pairs.append((sum(m != n for m, n in zip(px, py)), x, y))
                    if not pairs:
                        continue
                    paths = [[decode(i)[0] for i in sorted(cell)] for cell in (guard, gate, hard)]
                    for _, x, y in sorted(pairs):
                        if not shared_repair(decode(x)[0], paths[1:]):
                            continue
                        if not shared_repair(decode(y)[0], paths[::2]):
                            continue
                        z = next((i for i in ambiguous if shared_repair(decode(i)[0], paths)), None)
                        if z is not None:
                            return [Handoff(seed, side, k, power, decode(i)[0])
                                    for i in (x, y, certain[0], z)]
    return None
