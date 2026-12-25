"""Pure RC5 transitions. EX is resolved on entry, before the normal choice."""
from dataclasses import dataclass
from functools import lru_cache
from random import Random
from typing import NamedTuple

from ..rc1 import engine as base

VERSION = "1.0-RC5-p0"
FLOORS = base.FLOORS
EVENTS = {7: "Drug", 11: "Prayer", 14: "Barrier"}
SLOTS = ("1", "2", "4", "5", "7E", "7", "8", "10", "11E", "11", "12", "14E", "14")
CUT = SLOTS.index("11E")
ABC = tuple("ABC")
BELLS = tuple(f"BELL {n}" for n in range(5))
POINTS = tuple(tuple(f"P {a} {2*b-a}" for a in range(2*b+1)) for b in range(5))
FIGHTS = {3: 0, 6: 1, 9: 2, 13: 3}
REGULAR = {str(f): i for i, f in enumerate(FLOORS)}


class State(NamedTuple):
    hp: int
    atk: int
    defense: int
    keys: int
    bell: int = 0
    ability: str = ""


@dataclass(frozen=True)
class Pair:
    seed: int
    start: State
    choices: tuple
    enemies: tuple
    bosses: tuple
    barrier: int
    gate: int = 1

    def table(self, side):
        return self.bosses[("A", "B").index(side)]


@lru_cache(maxsize=32)
def generate(seed=4203, barrier=10):
    if type(seed) is not int or not 0 <= seed < 2**63 or type(barrier) is not int or barrier not in (8, 10):
        raise ValueError("Use a nonnegative 63-bit seed and Barrier cost 8 or 10")
    rng = Random(seed)
    if seed == 4203:
        t = base.get(seed, "J")
        stats = ((147, 12), (32, 30))
    else:
        t, _ = base._deck(rng)
        stats = ((rng.randint(114, 155), rng.randint(11, 14)),
                 (rng.randint(27, 39), rng.randint(26, 35)))
    tables = []
    for hp, counter in stats:
        table = [(hp, counter)]
        for b in range(1, 5):
            hp_gain = (1 if not tables else 4) if seed == 4203 else rng.choice((1, 2, 3))
            hp += hp_gain
            counter += 4 - hp_gain
            table.append((hp, counter))
        tables.append(tuple(table))
    choices = tuple(() if f in (4, 5) else c for f, c in zip(FLOORS, t.choices))
    return Pair(seed, State(*t.start), choices, t.enemies[:4], tuple(tables), barrier)


def trigger(s, floor):
    if floor == 7:
        return s.hp > 15 and s.keys >= 2
    if floor == 11:
        return s.hp > 18 and s.keys == 0
    if floor == 14:
        return not s.ability
    raise ValueError("Unknown event")


def options(s, slot):
    if slot.endswith("E"):
        return ("N", "Y") if trigger(s, int(slot[:-1])) else ()
    if slot == "4":
        return BELLS
    if slot == "5":
        return POINTS[s.bell]
    return ABC


def battle(s, enemy):
    hp, power = enemy
    damage = max(0, power - s.defense)
    if s.ability == "Drug":
        damage = (6 * damage + 4) // 5
    return s._replace(hp=max(0, s.hp - (hp - 1) // s.atk * damage))


def apply(t, s, slot, move):
    """Apply an already validated choice including the next automatic mid-fight."""
    h, a, d, k, b, ex = s
    if slot.endswith("E"):
        if move == "N":
            return s
        ex = EVENTS[int(slot[:-1])]
        if ex == "Drug":
            a += 8
        elif ex == "Prayer":
            h, a, d = h - 15, a - 4, d + 4
        else:
            h, a, d = h - t.barrier, a + 9, max(0, d - 4)
        return State(max(0, h), a, d, k, b, ex)
    if slot == "4":
        return s._replace(bell=int(move[-1]))
    if slot == "5":
        _, x, y = move.split()
        nxt = State(h, a + int(x), d + int(y), k, b, ex)
    else:
        dh, da, dd, dk = t.choices[REGULAR[slot]][ABC.index(move)]
        nxt = State(max(0, h + dh), a + da, d + dd, k + dk, b, ex)
    fight = FIGHTS.get(int(slot) + 1)
    return battle(nxt, t.enemies[fight]) if nxt.hp and fight is not None else nxt


def finish(t, s, side):
    if s.keys < t.gate:
        return s, "locked"
    nxt = battle(s._replace(keys=s.keys - t.gate), t.table(side)[s.bell])
    return nxt, "win" if nxt.hp else "dead"


def replay(t, path, side):
    """A path has one slot per possible decision. Empty strings mark absent EX."""
    s = t.start
    if len(path) > len(SLOTS):
        raise ValueError("Too many moves")
    for slot, move in zip(SLOTS, path):
        if not s.hp or move not in (options(s, slot) or ("",)):
            raise ValueError(f"Illegal action at {slot}")
        s = apply(t, s, slot, move) if move else s
    if not s.hp:
        return s, "dead"
    return finish(t, s, side) if len(path) == len(SLOTS) else (s, "play")
