"""Public-information Bot. Does not import the referee or the generator.

At 11F scan ordinary plans and optionally activate one fully described event.
Unknown offers are declined in planned routes. NumPy is optional outside bot runs.
"""

from functools import lru_cache
import re

import numpy as np

ABC = "ABC"
BUILDS = [(b, a, 2 * b - a) for b in range(5) for a in range(2 * b + 1)]
ROOMS = (1, 2, 7, 8, 10, 11, 12, 14)
PICKS = np.indices((3, 3, 25, 3, 3, 3, 3, 3, 3), dtype=np.int16).reshape(9, -1)
BELLS, ATK, DEF = np.asarray(BUILDS, dtype=np.int16)[PICKS[2]].T


def board(v):
    # Callable only after the natural reveal. Keys contain no hidden identifiers.
    rooms = tuple(tuple(tuple(v["rooms"][str(f)][a]) for a in ABC) for f in ROOMS)
    fights = tuple(tuple(v["fights"][str(f)]) for f in (3, 6, 9, 13))
    return tuple(v["start"]), rooms, fights, tuple(map(tuple, v["boss"])), v["keys"]


def event_key(fact):
    return fact["FLOOR"], tuple(sorted(fact["WHEN"].items())), fact["EFFECT"]


def available_rules(v):
    return {
        name: event_key(f)
        for name, f in v["facts"].items()
        if all(k in f for k in ("FLOOR", "WHEN", "EFFECT"))
    }


@lru_cache(24)
def candidates(deck, event=None):
    """Ordinary action IDs and HP for the public hypothesis. No hidden event tests."""
    start, rooms, fights, boss, gate = deck
    ids = np.arange(0, PICKS.shape[1], 27, dtype=np.int32)
    hp, atk, armor, keys = [np.full(len(ids), x, dtype=np.int16) for x in start]
    alive = hp > 0
    if event:
        where, condition, effect = event
        condition = dict(condition)
    boosted = False
    enemies = dict(zip((2, 5, 8, 12), fights))

    for i, room in enumerate((1, 2, 5, 7, 8, 10, 11, 12, 14)):
        if room in (11, 12, 14):
            if room == 14:
                alive &= keys >= gate
            stride = {11: 9, 12: 3, 14: 1}[room]
            ids = (ids[alive, None] + np.arange(3, dtype=np.int32) * stride).ravel()
            hp, atk, armor, keys = [np.repeat(x[alive], 3) for x in (hp, atk, armor, keys)]
            alive = hp > 0
            if room == 14:
                enemies[14] = np.asarray(boss, dtype=np.int16).T[:, BELLS[ids]]
        if event and where == room:
            if "hp_gt" in condition:
                alive &= hp > condition["hp_gt"]
            if "keys_ge" in condition:
                alive &= keys >= condition["keys_ge"]
            if "keys_eq" in condition:
                alive &= keys == condition["keys_eq"]
            # no_ability holds, as each simulation takes at most one EX.
            for stat, sign, amount in re.findall(r"(HP|ATK|DEF) ([+−])(\d+)", effect):
                dest = {"HP": hp, "ATK": atk, "DEF": armor}[stat]
                dest += int(amount) * (1 if sign == "+" else -1)
            np.maximum(armor, 0, out=armor)
            alive &= hp > 0
            boosted = "乘 1.2" in effect
        if room == 5:
            atk += ATK[ids]
            armor += DEF[ids]
        else:
            deltas = np.asarray(rooms[ROOMS.index(room)], dtype=np.int16).T
            for stat, delta in zip((hp, atk, armor, keys), deltas):
                stat += delta[PICKS[i, ids]]
        if room in enemies:
            enemy, hit = enemies[room]
            dmg = np.maximum(0, hit - armor)
            if boosted:
                dmg = (6 * dmg + 4) // 5
            hp -= (enemy - 1) // atk * dmg
        alive &= hp > 0
    return ids[alive], hp[alive]


def ordinary(idx):
    p = PICKS[:, idx]
    b, a, d = BUILDS[p[2]]
    return dict(
        zip(
            ("1", "2", "4", "5", "7", "8", "10", "11", "12", "14"),
            (ABC[p[0]], ABC[p[1]], f"BELL {b}", f"P {a} {d}", *(ABC[i] for i in p[3:])),
        )
    )


# Each strategy receives the same opportunity to exploit an offer actually seen.
# A seen offer can be reproduced at exactly the same preceding history, even
# without its trigger. Elsewhere only complete facts enable proactive planning.
def best_plan(v):
    deck = board(v)
    known = available_rules(v)
    old = v["original"]
    base = tuple(old[x] for x in ("1", "2", "4", "5", "7", "8", "10"))
    current = old.get("7E", "")
    # Only activation on the old path can be inferred for a previously shown
    # offer. In particular, seeing an effect does not reveal its predicate.
    seen = tuple((name, int(f), effect) for f, (name, effect) in v["revealed_ex"].items())
    return _plan(deck, tuple(sorted(known.items())), base, current, seen)


@lru_cache(8192)
def _plan(deck, known, base, current, seen):
    b = int(base[2][-1])
    _, a, d = base[3].split()
    a, d = int(a), int(d)
    old_idx = [ABC.index(x) for x in (*base[:2], *base[4:])]
    options = [("", None, 0)] + [(name, e, 0) for name, e in known]
    for name, f, effect in seen:
        if name not in dict(known) and f in (7, 11):
            options.append((name, (f, (), effect), f))
    best = None
    answer = None
    for name, rule, repeat_at in options:
        ids, hp = candidates(deck, rule)
        if len(ids) == 0:
            continue
        # Compare ordinary slots, using the published allocation rule.
        xs = PICKS[:, ids]
        bell = BELLS[ids]
        changed = [
            xs[0] != old_idx[0],
            xs[1] != old_idx[1],
            bell != b,
            (ATK[ids] != a) | (DEF[ids] != d),
        ]
        early = changed[0] | changed[1] | changed[2] | changed[3]
        more = [xs[k] != old_idx[k - 1] for k in (3, 4, 5)]
        # If the 7F predicate is unknown, only rely on the old offer when
        # nothing before it changed. A new decline or a vanished EX costs zero.
        if rule and rule[0] == 7:
            drug = np.full(len(ids), current != "Y")
        elif current == "Y":
            if "Drug" in dict(known):
                drug = drug_offer(deck, dict(known)["Drug"])[ids // 27]
            else:
                drug = ~early
        else:
            drug = np.zeros(len(ids), dtype=bool)
        moved = (ATK[ids] - a) * (DEF[ids] - d) < 0
        edits = sum(x.astype(np.int16) for x in (*changed[:3], moved, drug, *more))
        steps = np.zeros(len(ids), dtype=np.int16)
        for delta, cost in zip((*changed, drug, *more), (7, 6, 5, 4, 3, 3, 2, 1)):
            steps = np.maximum(steps, delta * cost)
        rank = (edits.astype(np.int32) * 8 + steps) * 1000 - hp
        if repeat_at:
            reject = early if repeat_at == 7 else early | drug | more[0] | more[1] | more[2]
            rank[reject] = 10**7
        j = int(rank.argmin())
        if int(rank[j]) == 10**7:
            continue
        score = (int(rank[j]), int(ids[j]), name)
        if best is None or score < best:
            best = score
            actions = ordinary(ids[j])
            if current:
                actions["7E"] = "Y" if name == "Drug" else "N"
            answer = (actions, name)
    return answer


@lru_cache(12)
def drug_offer(deck, event):
    # Evaluate the public 7F predicate on every ordinary prefix, to price
    # changing a previous acceptance into a refusal vs. losing the offer.
    _, cond, _ = event
    start, rooms, fights, _, _ = deck
    hp, atk, armor, keys = [np.full(6075, x, dtype=np.int16) for x in start]
    for i in range(2):
        for x, delta in zip((hp, atk, armor, keys), np.asarray(rooms[i]).T):
            x += delta[PICKS[i, ::27]]
    for j, (h, p) in enumerate(fights[:2]):
        if j:
            atk += ATK[::27]
            armor += DEF[::27]
        hp -= (h - 1) // atk * np.maximum(0, p - armor)
    rule = dict(cond)
    return (hp > rule["hp_gt"]) & (keys >= rule["keys_ge"])


def execute(v, plan):
    if not plan:
        from ..rc5.bots import decide

        return decide(v, "planner")
    actions, name = plan
    if not v["rewound"]:
        for slot in ("1", "2", "4", "5", "7E", "7", "8", "10"):
            if slot in v["original"] and v["original"][slot] != actions[slot]:
                return f"R{slot} {actions[slot]}"
    if "offer" in v:
        return "Y" if v["offer"] == name else "N"
    return actions[v["slot"]]
