"""Host-only exact probabilities. Never read a seed or a future ticket."""
from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from itertools import product

from ..bell13 import engine as base
from ..bell13.oracle import Oracle as BellOracle, ZERO
from .combat import Boss, chance


class Oracle(BellOracle):
    """Reuse the original conditional d20 distributions for fights before 15F."""
    def __init__(self, bosses: tuple[Boss, ...], trace=(), *, allow_crit=True):
        super().__init__("B" if allow_crit else "A", list(trace))
        self.bosses = bosses

    def _solve(self, s: base.State) -> Fraction:
        if s.floor == 15 and s.hp:
            return chance(s, self.bosses[s.bell])
        return super()._solve(s)


def fixed(bosses: tuple[Boss, ...], route: tuple[str, ...]) -> Fraction:
    plan = dict(zip(base.DECISIONS, route, strict=True))
    return Oracle(bosses).fixed(base.State(), plan)


# The bot starts with a no-crit build. Its scouting pass has deterministic HP
# and reveals no d20 constraints. It may reconsider as far back as the bell.
SCOUT = ("A", "A", "BELL 4", "ALLOC 6 2 0", "A", "A")


@lru_cache(maxsize=16)
def plans(bosses: tuple[Boss, ...]) -> dict:
    """Exact ranking of all 95 x 81 fixed plans following 1F=A and 3F=A."""
    solver = Oracle(bosses)
    s = base.State()
    for cmd in SCOUT[:2]:
        # No d20 can matter here: no points have been allocated.
        s, _ = base.advance(s, cmd, 0)
    top = {}
    count = 0
    for bell in base.actions("B", s):
        pre = base.apply(s, bell)
        for alloc in base.actions("B", pre):
            for moves in product("ABC", repeat=4):
                route = SCOUT[:2] + (bell, alloc) + moves
                p = solver.fixed(pre, dict(zip(base.DECISIONS[3:], route[3:], strict=True)))
                keep = next((i for i, (a, b) in enumerate(zip(SCOUT, route)) if a != b), 6)
                # Tie break: keep the most original decisions, then generation order.
                for category in ("best", "zero" if alloc.endswith(" 0") else "crit"):
                    if category not in top or (p, keep) > top[category][:2]:
                        top[category] = p, keep, route
                count += 1
    return {"count": count, **top}


PROBE = ("A", "A", "BELL 4", "ALLOC 7 0 1", "A", "A", "B", "B")


@lru_cache(maxsize=16)
def probe_policy(bosses: tuple[Boss, ...]) -> tuple[Fraction, dict]:
    """Try one scouting build, then keep it or return to the best fixed plan.

    At 17 attack, 7F takes one hit. 10F takes two hits with a crit on
    either, three otherwise. Group histories by their PUBLIC 11F HP.
    Condition both routes on the same reused tickets before averaging.
    """
    baseline, _, route = plans(bosses)["best"]
    if baseline == 1 or route[3] == PROBE[3]:
        return baseline, {}
    totals = {}
    for flags in product((False, True), repeat=4):
        # 7F hit, 10F hits 1,2,3. Integrate the unused bit; never expose it.
        n = 2 if flags[1] or flags[2] else 3
        hp = 37 - (n - 1) * 6  # 37 HP entering 10F, net counter 8 - 2
        mass = Fraction(19**flags.count(False), 20**4)
        fights = [{"floor": f, "crit_points": 1, "hits": [{"crit": x} for x in seen]}
                  for f, seen in ((7, flags[:1]), (10, flags[1:1+n]))]
        solver = Oracle(bosses, [{"fights": fights}])
        row = totals.setdefault(hp, [ZERO, ZERO, ZERO])
        row[0] += mass
        for i, plan in enumerate((PROBE, route), 1):
            row[i] += mass * solver.fixed(base.State(), dict(zip(base.DECISIONS, plan, strict=True)))
    value = sum(max(stay, change) for _, stay, change in totals.values())
    if value <= baseline:
        return baseline, {}
    return value, {hp: (mass, stay/mass, change/mass) for hp, (mass, stay, change) in totals.items()}
