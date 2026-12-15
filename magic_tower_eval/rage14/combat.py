"""One last fight. No lookahead at the hidden dice in the probability calculation."""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256

from ..bell13.engine import State, ticket


@dataclass(frozen=True)
class Boss:
    hp: int
    power: int
    rage: bool = True
    crit: bool = True


def boss_ticket(seed: int, hit: int) -> int:
    """Separate from the hero's d20, keyed by counter opportunity, not rolls consumed."""
    nonce = 0
    while True:
        data = sha256(f"rage14:v1:{seed}:15:{hit}:{nonce}".encode("ascii")).digest()
        for x in data:
            if x < 200:
                return x % 100
        nonce += 1


def phase(boss: Boss, left: int) -> tuple[bool, bool]:
    """Return (enraged, may_crit) only after a nonlethal player hit."""
    return (boss.rage and 0 < left * 100 <= 15 * boss.hp,
            boss.crit and 0 < left * 2 < boss.hp)


def counter(base: int, rage: bool, critical: bool) -> int:
    # Base is net of armor. Floor once, including when both multipliers fire.
    return base * (13 if rage else 10) * (15 if critical else 10) // 100


def fight(s: State, boss: Boss, seed: int, *,
          force: tuple[int, bool] | None = None) -> tuple[State, dict]:
    """The optional single-hit intervention is for host counterfactuals only."""
    left = boss.hp
    before = s.hp
    base = max(0, boss.power - s.armor)
    hits = []
    while left and s.hp:
        i = len(hits) + 1
        crit = ticket(seed, 15, i) < s.crit
        if force is not None and i == force[0]:
            crit = force[1]
        amount = s.atk * 17 // 10 if crit else s.atk
        left = max(0, left - amount)
        rage, eligible = phase(boss, left)
        rolled = eligible and boss_ticket(seed, i) < 3
        lost = counter(base, rage, rolled) if left else 0
        s = replace(s, hp=max(0, s.hp - lost))
        hits.append({"crit": crit, "damage": amount, "enemy_hp": left,
                     "countered": bool(left), "rage": rage, "eligible": eligible,
                     "boss_crit": rolled, "counter_damage": lost, "hp": s.hp})
    return replace(s, floor=16 if s.hp else 15), {
        "floor": 15, "hp_before": before, "crit_points": s.crit, "hits": hits}


@lru_cache(maxsize=65536)
def damage_law(boss: Boss, base: int, atk: int, crit: int) -> tuple[tuple[int, Fraction], ...]:
    """Distribution of damage required to win, assuming the hero can absorb it.

    Each step uses a denominator of 20*100, including inactive dice. Merge only
    states with identical boss HP and total damage. No dominance by attack.
    """
    live = {(boss.hp, 0): 1}
    won = {}
    denom = 1
    while live:
        denom *= 2000
        nxt = {}
        for (hp, taken), mass in live.items():
            for dmg, w in ((atk, 20 - crit), (atk * 17 // 10, crit)):
                if not w:
                    continue
                left = hp - dmg
                if left <= 0:
                    won[taken] = won.get(taken, 0) + Fraction(mass * w * 100, denom)
                    continue
                rage, eligible = phase(boss, left)
                rolls = ((False, 97), (True, 3)) if eligible else ((False, 100),)
                for critical, weight in rolls:
                    key = left, taken + counter(base, rage, critical)
                    nxt[key] = nxt.get(key, 0) + mass * w * weight
        live = nxt
    return tuple(sorted(won.items()))


def chance(s: State, boss: Boss) -> Fraction:
    """Exact conditional win probability at 15F before the first swing."""
    law = damage_law(boss, max(0, boss.power - s.armor), s.atk, s.crit)
    return sum((mass for dmg, mass in law if dmg < s.hp), Fraction())
