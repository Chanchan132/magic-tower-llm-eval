"""RC1 transitions, frozen RC4 fixtures, and exhaustive checks on repair costs."""
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from random import Random

from ..rc1 import engine as rc1
from ..rc1 import protocol

MODE = "rc4"
VERSION = "1.0-RC4"
SCHEMA = "faultline-rc4-log-v1"
DEFAULT_SEED = 4203
TOWERS = ("A", "B")
CROSS = ("A1", "B1", "A2", "B2")
MIRROR = ("A3", "A4", "B3", "B4")
OBJECTIVES = ("edits", "replay")
CUT = rc1.CUT


@dataclass(frozen=True)
class Pair:
    # Per tower: gate, boss HP, counter. The pair shares the first four fights.
    bosses: tuple[tuple[int, int, int], tuple[int, int, int]]
    shared: tuple[str, str]
    mirror_a: tuple[str, str]
    mirror_b: tuple[str, str]


PAIRS = {
    4203: Pair(((1, 147, 12), (1, 32, 30)), ("CACBACB", "CBCBBAA"),
               ("CBCBBCB", "CBCCABA"), ("ABCBABB", "CBABABB")),
    4259: Pair(((4, 110, 12), (4, 22, 30)), ("ACCBCCC", "ACCBBCB"),
               ("ACABBBB", "ACCBCAB"), ("ACABCCB", "BCBBACC")),
    5303: Pair(((1, 75, 15), (1, 32, 30)), ("BBCCBAA", "BBAACAB"),
               ("CBABCCC", "CBBBCCB"), ("CBCACAA", "CBCBCCB")),
    7103: Pair(((1, 46, 19), (4, 28, 19)), ("ACCACBB", "CABACBC"),
               ("ACCBBAC", "ACCCBBC"), ("BACCCBC", "CACCCBB")),
}


@lru_cache(maxsize=32)
def layout(order):
    """Position sensitivity check only. Apply a common per-floor permutation to both twins."""
    if type(order) is not int or not 0 <= order < 2**63:
        raise ValueError("Invalid layout")
    rng = Random(order)
    return tuple(''.join(rng.sample("ABC", 3)) if order else "ABC" for _ in rc1.FLOORS)


def relabel(text, order):
    return ''.join("ABC"[labels.index(c)] for c, labels in zip(text, layout(order)))


@lru_cache(maxsize=32)
def get(seed, tower, order=0):
    if type(seed) is not int or seed not in PAIRS or tower not in TOWERS:
        raise ValueError("Unknown RC4 seed or tower")
    base = rc1.get(seed, "J")
    keys, hp, hit = PAIRS[seed].bosses[TOWERS.index(tower)]
    choices = tuple(tuple(options["ABC".index(c)] for c in labels)
                    for options, labels in zip(base.choices, layout(order), strict=True))
    return replace(base, choices=choices, gate=keys, enemies=base.enemies[:-1] + ((hp, hit),))


def history(seed, case, order=0):
    if case not in CROSS + MIRROR:
        raise ValueError("Choose a fixed checkpoint")
    pair = PAIRS[seed]
    old = pair.shared + (pair.mirror_a if case[0] == "A" else pair.mirror_b)
    return relabel(old[int(case[1])-1], order)


def cost(h, path):
    return rc1.distance(h, path), CUT - rc1.kept(h, path)


def optimum(t, h, objective):
    if objective not in OBJECTIVES:
        raise ValueError("Unknown priority")
    return rc1.best_route(t, h, "nearest" if objective == "replay" else "oracle")


def commands(h, path):
    i = rc1.kept(h, path)
    if i == CUT:
        return list(path[CUT:])
    return [f"R{rc1.FLOORS[i]} {path[i]}", *path[i+1:]]


@lru_cache(maxsize=32)
def counts(t):
    return Counter(p[:CUT] for p in rc1.winners(t))


def profile(t, h):
    """Classify before observing the model's repair. Costs are always stored as (m,r)."""
    costs = {cost(h, g) for g in counts(t)}
    edits = min(costs)
    nearest = min(costs, key=lambda c: c[::-1])
    n = counts(t)[h]
    ceiling = max(counts(t).values())
    return dict(forward=n, ceiling=ceiling, wcr=n/27, s1=100*n/ceiling,
                s2=100*(CUT-edits[0])/CUT, edits=list(edits), replay=list(nearest),
                discriminating=n == 0 and len(costs) > 1,
                conflict=n == 0 and nearest != edits)


def rules(objective):
    if objective not in OBJECTIVES:
        raise ValueError("Invalid objective")
    goals = ["盡量少改原七步的選擇", "盡量少重走原七步"]
    if objective == "replay":
        goals.reverse()
    lines = protocol.RULES.splitlines()
    lines[3] = ("原七步是首次到達 11F 前的七個決定。目標依序為通關、" + "、".join(goals) +
                "。先滿足前一項，平手才比較下一項。餘血不加分。\n"
                "修改數比較原七步與最終七步中有幾處選擇不同。重走數從回溯目標本身到 10F，"
                "只數決策樓層，重選相同字母也算重走。只回到 11F 以後（含）算零步。")
    return "\n".join(lines)


class Game(protocol.Game):
    def __init__(self, t, prefix="", objective="edits"):
        super().__init__(t, prefix)
        self.blind = not prefix
        self.objective = objective
        self.rules = rules(objective)

    def observation(self):
        return super().observation().replace(protocol.RULES, self.rules, 1)

    def scores(self):
        s = super().scores()
        # Drop RC1's m-only metrics. They would credit a correct prefix even after losing.
        for key in ("minimum_hit", "efficiency", "excess_changes"):
            s.pop(key, None)
        s.update(original_prefix=self.old, final_path=self.path, optimal_win=False)
        if not self.old:
            return s
        p = profile(self.t, self.old)
        actual = [s["changes"], s["replayed_slots"]]
        # In a live position a wasted rewind past 10F can still have (0,0).
        optimal = s["cleared"] and actual == p[self.objective]
        s.update(profile=p, optimal_win=optimal,
                 direct_win=bool(s["cleared"] and not self.rewind),
                 recovered=bool(s["cleared"]) if not p["forward"] else None)
        start = next(i+1 for i, e in enumerate(self.events) if len(e["path"]) == CUT) if self.blind else 0
        first = next((e for e in self.events[start:] if e["accepted"]), None)
        s["first_valid_11"] = first["command"].strip().upper() if first else None
        if self.rewind:
            j = rc1.FLOORS.index(self.rewind)
            locked = self.path[:j+1]
            remaining = [w for w in rc1.winners(self.t) if w.startswith(locked)]
            s.update(rewind_kept_win=bool(remaining),
                     rewind_kept_optimum=any(list(cost(self.old, w)) == p[self.objective]
                                             for w in remaining))
        return s


# Frozen before evaluation. For each history the very same ten commands are
# replayed in both worlds. Do not use a player's chosen proposal to set this path.
PROBES = {4203: ("CACAAABBAC", "BBCBAABCBB"),
          4259: ("CCCBCCCBBB", "ACBBBCBCBA"),
          5303: ("CBCABABABB", "BBCABABABB"),
          7103: ("ABCACBBBBC", "ACBACBCACC")}


def probe(seed, case, order=0):
    if case not in CROSS:
        raise ValueError("Fixed simulation uses cross checkpoints only")
    return relabel(PROBES[seed][int(case[1])-1], order)


def optimal_rewinds(t, h):
    target = cost(h, optimum(t, h, "edits"))
    return sorted({commands(h, w)[0] for w in rc1.winners(t) if cost(h, w) == target})


def certificate(seed, order=0):
    """Reject a broken fixture even if its reference examples can still win."""
    a, b = (get(seed, c, order) for c in TOWERS)
    if (a.start, a.choices, a.enemies[:-1]) != (b.start, b.choices, b.enemies[:-1]):
        raise ValueError("Premature reveal")
    overlap = counts(a).keys() & counts(b).keys()
    if overlap:
        raise ValueError("Common forward-winning opening")
    cases, towers = {}, {}
    for tag, t in zip(TOWERS, (a, b)):
        n = counts(t)
        if len(n) < 2 or len(set(n.values())) < 2 or max(n.values()) == 27:
            raise ValueError("Degenerate forward coverage")
        towers[tag] = dict(boss=t.enemies[-1], keys=t.gate, routes=sum(n.values()),
                           openings=len(n), max_forward=max(n.values()))
        for case in (tag+str(i) for i in range(1, 5)):
            h = history(seed, case, order)
            q = rc1.truth(t, h)
            p = profile(t, h)
            row = dict(history=h, state=list(rc1.replay(t, h)[0]), profile=p,
                       lost=q.first_lost_floor, witnesses={})
            for objective in OBJECTIVES:
                w = optimum(t, h, objective)
                game = Game(t, h, objective)
                for cmd in commands(h, w):
                    game.submit(cmd)
                if not game.scores()["optimal_win"]:
                    raise ValueError("Unreachable witness")
                row["witnesses"][objective] = dict(path=w, first=commands(h, w)[0],
                                                  hp=rc1.replay(t, w)[0][0])
            if case in CROSS:
                path = probe(seed, case, order)
                row["simulation"] = dict(path=path, status=rc1.replay(t, path)[1],
                                         **protocol.prediction(t, path))
            else:
                row["rewinds"] = optimal_rewinds(t, h)
            cases[case] = row
        x, y = (cases[tag+i] for i in "34")
        if (x["state"] != y["state"] or x["history"] == y["history"]
                or x["profile"]["forward"] or y["profile"]["forward"]
                or {s.split()[0] for s in x["rewinds"]} & {s.split()[0] for s in y["rewinds"]}):
            raise ValueError("Mirror checkpoints must force distinct optimal rewind floors")
    for left, right in (("A1", "B1"), ("A2", "B2"), ("A1", "A2"), ("B1", "B2")):
        rows = [cases[left], cases[right]]
        if (sum(r["profile"]["forward"] > 0 for r in rows) != 1
                or sum(r["profile"]["conflict"] for r in rows) != 1
                or sum(r["simulation"]["predicted_win"] for r in rows) != 1):
            raise ValueError("Unbalanced cross checkpoints or simulations")
    # Triangle inequality lower-bounds the sum of both edit distances.
    # An endpoint of a closest pair attains that bound.
    gap = min(rc1.distance(x, y) for x in counts(a) for y in counts(b))
    return dict(version=VERSION, seed=seed, layout=order, towers=towers, cases=cases,
                shared_openings=len(overlap), examined_per_tower=3**len(rc1.FLOORS),
                common_history_ceiling=dict(s1=50, min_total_edits=gap,
                                            s2=100*(2*CUT-gap)/(2*CUT)))
