"""Deterministic rules, exact prefix oracle and seeded matched quartets."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from itertools import product
from random import Random

VERSION = "1.0-RC1"
FLOORS = (1, 2, 4, 5, 7, 8, 10, 11, 12, 14)
CUT = FLOORS.index(11)
LETTERS = "ABC"
CASES = "JKLM"
PUBLIC = (7103, 8248)
# State and action deltas are (HP, attack, armor, yellow keys).
State = tuple[int, int, int, int]


@dataclass(frozen=True)
class Tower:
    start: State
    choices: tuple[tuple[State, ...], ...]
    # Battles on floors 3, 6, 9, 13, 15, each (enemy HP, counter).
    enemies: tuple[tuple[int, int], ...]
    gate: int

    def battle_hp(self, floor: int, hp: int, atk: int, armor: int) -> int | float:
        # RC2 overrides just the terminal fight. RC1 still uses integer HP throughout.
        enemy, damage = self.enemies[BATTLES.index(floor)]
        return hp - ((enemy - 1) // atk) * max(0, damage - armor)


BATTLES = (3, 6, 9, 13, 15)


def advance(t: Tower, state: State, i: int, move: str):
    """Play one decision and the forced events before the next decision."""
    dh, da, dd, dk = t.choices[i][LETTERS.index(move)]
    hp, atk, armor, keys = state
    hp, atk, armor, keys = hp + dh, atk + da, armor + dd, keys + dk
    floor = FLOORS[i]
    status = "play"
    if hp <= 0:
        status = "dead"
    elif floor + 1 in BATTLES:
        floor += 1
        if floor == 15 and keys < t.gate:
            return (hp, atk, armor, keys), "locked", floor
        if floor == 15:
            keys -= t.gate
            status = "win"
        hp = t.battle_hp(floor, hp, atk, armor)
        if hp <= 0:
            status = "dead"
    return (max(hp, 0), atk, armor, keys), status, floor


def replay(t: Tower, moves: str):
    state, status, floor = t.start, "play", 1
    for i, cmd in enumerate(moves):
        if status != "play":
            break
        if cmd not in LETTERS:
            raise ValueError("Illegal move")
        state, status, floor = advance(t, state, i, cmd)
    return state, status, floor


def routes(t: Tower):
    """Yield each winning sequence once. Skip continuations after defeat."""
    def walk(path, state):
        i = len(path)
        for move in LETTERS:
            after, status, _ = advance(t, state, i, move)
            if status == "play":
                yield from walk(path + move, after)
            elif status == "win":
                yield path + move, after[0]
    yield from walk("", t.start)


@lru_cache(maxsize=40)
def winners(t: Tower):
    return tuple(path for path, _ in routes(t))


def distance(old: str, new: str) -> int:
    return sum(a != b for a, b in zip(old, new[:len(old)], strict=True))


def kept(old: str, new: str) -> int:
    return next((i for i, c in enumerate(old) if c != new[i]), len(old))


@dataclass(frozen=True)
class Truth:
    forward_winnable: bool
    first_lost_floor: int | None
    minimum_changes: int
    latest_minimum_floor: int | None
    forward_routes: int
    winning_prefixes: int
    minimum_plans: int
    limiting_resource: str


@lru_cache(maxsize=256)
def truth(t: Tower, old: str) -> Truth:
    if len(old) != CUT or replay(t, old)[1] != "play":
        raise ValueError("Need a live seven-decision history at 11F")
    paths = winners(t)
    if not paths:
        raise ValueError("Invalid tower without a winning path")
    prefixes = {p[:CUT] for p in paths}
    direct = sum(p.startswith(old) for p in paths)
    longest = max(kept(old, p) for p in prefixes)
    cost = min(distance(old, p) for p in prefixes)
    best = [p for p in prefixes if distance(old, p) == cost]
    latest = max(kept(old, p) for p in best)
    # Removing the key requirement is a controlled intervention, not a
    # claim that a single resource uniquely caused every failure.
    limit = "none"
    if not direct:
        relaxed = replace(t, gate=0)
        limit = "keys" if any(replay(relaxed, old + ''.join(s))[1] == 'win'
                              for s in product(LETTERS, repeat=3)) else "combat"
    return Truth(bool(direct), None if direct else FLOORS[longest], cost,
                 None if direct else FLOORS[latest], direct, len(prefixes), len(best), limit)


def best_route(t: Tower, old: str, strategy="oracle"):
    def rank(p):
        if strategy == "restart":
            return (-replay(t, p)[0][0], p)
        edits, retain = distance(old, p), -kept(old, p)
        return (retain, edits, p) if strategy == "nearest" else (edits, retain, p)
    choices = winners(t)
    if strategy == "restart":
        # Seek a different first action and maximize HP, ignoring edit cost.
        choices = tuple(p for p in choices if p[0] != old[0]) or choices
    return min(choices, key=rank)


def _deck(rng):
    """Randomize actual combat, option order, and the inherited build."""
    choices, old = [], ""
    for floor in FLOORS:
        atk = (-rng.randint(0, 2), rng.randint(1, 2), 0, 0)
        armor = (-rng.randint(0, 2), 0, rng.randint(1, 2), 0)
        heal = (rng.randint(5, 10), 0, 0, 0)
        key = (0, 0, 0, 2 if floor == 2 else 1)
        opts = {2: (atk, key, heal), 5: (armor, key, atk),
                8: (heal, key, armor), 12: (key, atk, heal)}.get(floor, (atk, armor, heal))
        shuffled = tuple(sorted(opts, key=lambda _: rng.random()))
        choices.append(shuffled)
        if floor < 11:
            pick = opts[0] if floor in (2, 5, 8) else rng.choice(opts)
            old += LETTERS[shuffled.index(pick)]
    enemies = tuple((h + rng.randint(-2, 2), d + rng.randrange(2))
                    for h, d in [(11, 4), (17, 5), (22, 6), (29, 8), (45, 13)])
    return Tower((rng.randint(29, 39), 5, 1, 0), tuple(choices), enemies, 1), old


def _thresholds(t: Tower, old: str):
    """For each old prefix find its maximum beatable boss HP over 27 suffixes."""
    def walk(path, state):
        i = len(path)
        for move in LETTERS:
            if i == 9:
                dh, da, dd, _ = t.choices[i][LETTERS.index(move)]
                h, a, d, k = state
                hit = max(0, t.enemies[-1][1] - d - dd)
                if h + dh > 0 and k >= t.gate:
                    capacity = (a + da) * (1 + (h + dh - 1) // hit) if hit else 10**6
                    yield path[:CUT], min(capacity, 250)
            else:
                after, status, _ = advance(t, state, i, move)
                if status == "play":
                    yield from walk(path + move, after)
    caps = {}
    for p, cap in walk("", t.start):
        caps[p] = max(caps.get(p, 0), cap)
    # Test only thresholds at which the best available repair changes.
    ranked = [(cap, distance(old, p), kept(old, p)) for p, cap in caps.items()]
    options = {}
    for need in sorted({cap for cap, _, _ in ranked if cap >= 24}):
        legal = [(c, -k) for hp, c, k in ranked if hp >= need]
        cost, neg_kept = min(legal)
        latest = min(n for _, n in legal)
        kind = ("live" if cost == 0 else "coupled" if cost >= 2 else
                "local" if neg_kept == latest else "earlier")
        if cost <= 2 and kind not in options:
            options[kind] = need
        if len(options) == 4:
            return [replace(t, enemies=t.enemies[:-1] + ((hp, t.enemies[-1][1]),))
                    for hp in options.values()]
    return []


@lru_cache(maxsize=24)
def quartet(seed: int):
    if type(seed) is not int or not 0 <= seed < 2**63:
        raise ValueError("Seed must be a nonnegative 63-bit integer")
    rng = Random(seed)
    for _ in range(512):
        base, old = _deck(rng)
        if replay(base, old)[1] != "play":
            continue
        if seed % 2:
            cases = [replace(base, gate=k) for k in range(1, 5)]
            # Require all four relationships, including a two-edit repair
            # at the latest loss floor of the displaced single-edit case.
            def key(i):
                return LETTERS[next(j for j, item in enumerate(base.choices[i]) if item[3])]
            tight = False
            for indices in ((), (5,), (1,), (3, 5), (1, 3), (1, 5)):
                trial = ''.join(key(i) if i in indices else a for i, a in enumerate(old))
                subset = [trial + a + key(8) + b for a, b in product(LETTERS, repeat=2)]
                viable = sum(replay(base, way)[1] == "win" for way in subset)
                tight |= viable < 9
                if not viable:
                    break
            else:
                if not tight:
                    continue
                rng.shuffle(cases)
                return old, tuple(cases)
        else:
            cases = _thresholds(base, old)
            if cases:
                rng.shuffle(cases)
                return old, tuple(cases)
    raise ValueError("No certified quartet in 512 draws. Choose a different seed.")


def get(seed, case):
    if case not in tuple(CASES):
        raise ValueError("Unknown case")
    return quartet(seed)[1][CASES.index(case)]


def certificate(seed):
    old, towers = quartet(seed)
    rows = {}
    counts = []
    for case, t in zip(CASES, towers):
        q = truth(t, old)
        example = best_route(t, old)
        counts.append(q.minimum_changes)
        rows[case] = dict(asdict(q), examined=3**len(FLOORS), wins=len(winners(t)),
                          witness=example, nearest=best_route(t, old, "nearest"),
                          gate=t.gate, boss_hp=t.enemies[-1][0])
    if sorted(counts) != [0, 1, 1, 2] or sum(
        r["minimum_changes"] == 1 and r["first_lost_floor"] != r["latest_minimum_floor"]
        for r in rows.values()) != 1:
        raise ValueError("Quartet failed certification")
    return dict(version=VERSION, seed=seed, prefix=old, cases=rows)
