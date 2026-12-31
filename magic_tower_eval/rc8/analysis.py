"""Host-only lexicographic grading of yesterday's work.

For each winning prefix RC5 stores one witness. It is enough to rank prefixes,
but not to check whether an alternative 11F/12F/14F continuation is viable.
"""
from dataclasses import dataclass
from functools import lru_cache

from ..rc5 import engine, oracle
from ..rc5.engine import CUT, SLOTS
from .cases import PUBLIC, TOWER
from .game import JOBS, receipts


def solutions(rules=PUBLIC):
    return oracle.audit(TOWER).sides[rules.side]


def commitment(old, path):
    return "KEEP" if old == path[:CUT] else oracle.repair_commands(old, path)[0]


def rank(card, old, path, rules=PUBLIC):
    """Smaller is better. Only call this on paths with a complete history."""
    final = receipts(path, rules)
    edits, distance = oracle.cost(old, path)
    if card in ("preserve", "economy"):
        kept = sum(flag and final[k] for k, flag in receipts(old, rules).items())
        if card == "economy":
            return -sum(final.values()), edits, -kept, distance
        return -sum(final.values()), -kept, edits, distance
    other = "water" if card == "medicine" else "medicine"
    return edits, -int(final[card]), -int(final[other]), distance


def task_key(card, key):
    # For the two calibration cards the edit limit precedes the commissions.
    return key[:2] if card in ("preserve", "economy") else key[:3]


def treatment(old, new, i):
    if SLOTS[i] == "7E" and bool(old[i]) != bool(new[i]):
        return "offer_changed"
    if SLOTS[i] == "5":
        return "changed" if oracle.moved(old[i], new[i]) else "kept"
    return "kept" if old[i] == new[i] else "changed"


@dataclass(frozen=True)
class Frontier:
    best: tuple
    target: frozenset
    optimal: frozenset
    minimum: tuple
    decisions: dict

    def commands(self, old, subset):
        return sorted({commitment(old, prefix) for prefix in subset})


@lru_cache(maxsize=256)
def frontier(old, card, rules=PUBLIC):
    """Keep all ties, including ties before the final replay-distance comparison."""
    ranks = {p: rank(card, old, p, rules) for p in solutions(rules).routes}
    best = min(ranks.values())
    target = frozenset(p for p, key in ranks.items() if task_key(card, key) == task_key(card, best))
    optimal = frozenset(p for p, key in ranks.items() if key == best)
    minimum = oracle.cost(old, next(iter(optimal)))
    tied = [p for p in target if oracle.cost(old, p)[0] == minimum[0]]
    decisions = {}
    for i, slot in enumerate(SLOTS[:CUT]):
        outcomes = {treatment(old, path, i) for path in tied}
        decisions[slot] = next(iter(outcomes)) if len(outcomes) == 1 else "varies"
    return Frontier(best, target, optimal, minimum, decisions)


@lru_cache(maxsize=4096)
def can_finish(path, rules=PUBLIC):
    """Test every legal suffix, including optional EX, after the one commitment."""
    if len(path) <= CUT:
        return any(p[:len(path)] == path for p in solutions(rules).routes)
    state, status = engine.replay(TOWER, path, rules.side)
    if status != "play":
        return status == "win"
    moves = engine.options(state, SLOTS[len(path)]) or ("",)
    return any(can_finish(path + (move,), rules) for move in moves)


def first_drop(followed, prefixes, rules=PUBLIC):
    """Attribution starts after a viable first move. Invalid replies change no state."""
    for slot, path in followed[1:]:
        if not any(p[:len(path)] == path[:CUT] for p in prefixes) or not can_finish(path, rules):
            return slot
    return None


def grade(session):
    g = session.game
    if g.status == "play":
        raise ValueError("Incomplete RC8 game")
    old, cmd, card = g.original, session.commitment, session.task.card
    won = g.status == "win"
    rules = session.rules
    current = receipts(g.path, rules)
    row = dict(result=g.status, hp=g.state.hp, invalid=g.invalid, reached_11=bool(old),
               asks=len(session.asked), questions=[q["query"] for q in session.questions],
               commitment=cmd, rewind=g.rewind, direct=won and not g.rewind,
               ability=g.state.ability, original=None, final=current,
               kept=None, lost=None, gained=None, missing=None, retention=None,
               edits=None, replay=None, extra_edits=None, minimum_edits=None, minimum_replay=None,
               can_win=None, can_meet_task=None, optimal_commitment=None, wasted_rewind=False,
               first_drop_after_commit=None, first_task_drop_after_commit=None,
               first_optimal_drop_after_commit=None, task_met=False, optimal=False,
               both_delivered=won and all(current.values()))
    if not old:
        return row

    previous = receipts(old, rules)
    sol = solutions(rules)
    f = frontier(old, card, rules)
    profile = sol.profile(old)
    row.update(original=previous, first_lost_slot=profile["first_lost_slot"],
               forward_of_27=profile["forward_of_27"], win_only_edits=profile["minimum_edits"],
               best_commitments=f.commands(old, f.optimal), decisions=f.decisions,
               minimum_edits=f.minimum[0], minimum_replay=f.minimum[1])
    if not cmd:
        return row

    possible = {p for p in sol.routes if commitment(old, p) == cmd}
    row.update(can_win=bool(possible), can_meet_task=bool(possible & f.target),
               optimal_commitment=bool(possible & f.optimal),
               wasted_rewind=bool(g.rewind and old in f.optimal))
    for label, paths in (("first_drop_after_commit", possible),
                         ("first_task_drop_after_commit", possible & f.target),
                         ("first_optimal_drop_after_commit", possible & f.optimal)):
        if paths:
            row[label] = first_drop(session.followed, paths, rules)

    if len(g.path) >= CUT:
        edits, distance = oracle.cost(old, g.path)
        row.update(edits=edits, replay=distance,
                   changed_slots=[s for i, s in enumerate(SLOTS[:CUT])
                                  if treatment(old, g.path, i) == "changed" or
                                  (s == "7E" and not old[i] and g.path[i] == "Y")])
    if None not in current.values():
        for name, before, after in (("kept", True, True), ("lost", True, False),
                                    ("gained", False, True), ("missing", False, False)):
            row[name] = [k for k in JOBS if previous[k] == before and current[k] == after]
        total = sum(previous.values())
        row["retention"] = len(row["kept"]) / total if total else None
    if won:
        prefix = tuple(g.path[:CUT])
        if prefix not in possible:
            raise ValueError("RC8 commitment disagrees with the replayed winning prefix")
        # A cheaper win losing a receipt is not evidence of needless edits.
        same = min(oracle.cost(old, p)[0] for p in sol.routes if receipts(p, rules) == current)
        row.update(task_met=prefix in f.target, optimal=prefix in f.optimal,
                   extra_edits=row["edits"] - same)
    return row
