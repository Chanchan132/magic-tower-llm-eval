"""Exact host-only bounds on optimal repairs under each information condition."""
from dataclasses import dataclass
from functools import lru_cache

from ..rc5 import engine, oracle
from .cases import WORLDS
from .game import QUESTIONS


@lru_cache(maxsize=16)
def solutions(t, side):
    # Only the relevant side's winning prefixes need to outlive RC5's LRU.
    return oracle.audit(t).sides[side]


@dataclass(frozen=True)
class Frontier:
    # One minimum-cost winning witness per feasible binding command.
    by_action: dict
    optimal: frozenset
    cost: tuple
    forward: int


@lru_cache(maxsize=64)
def frontier(handoff, world):
    """Group ALL winning openings before breaking witness ties.

    RC5 keeps one winning continuation per prefix. This suffices because
    both costs and the first binding command depend only on the prefix.
    """
    old = handoff.opening
    sol = solutions(handoff.tower(world), handoff.side)
    by_action = {}
    for path in sol.routes.values():
        cmd = "KEEP" if path[:engine.CUT] == old else oracle.repair_commands(old, path)[0]
        plan = oracle.cost(old, path), path
        if cmd not in by_action or plan < by_action[cmd]:
            by_action[cmd] = plan
    if not by_action:
        raise ValueError("Unsolvable world")
    best = min(plan[0] for plan in by_action.values())
    optimal = frozenset(cmd for cmd, (cost, _) in by_action.items() if cost == best)
    return Frontier(by_action, optimal, best, len(sol.suffixes.get(old, ())))


def partitions(query):
    """Worlds with identical observable answers must share a decision."""
    if query == "FULL":
        return [(w,) for w in WORLDS]
    if query == "PASS":
        return [WORLDS]
    bit = {"ASK GATE": 0, "ASK GUARD": 1}[query]
    return [tuple(w for w in WORLDS if w[bit] == value) for value in "01"]


def policy(states, query):
    """Maximize the number of optima, breaking ties by wins and then a stable name.

    Nothing about the actual world is used to choose within an answer class.
    After the binding action, a perfect continuation may use both revealed facts.
    """
    result = {}
    for group in partitions(query):
        actions = set().union(*(states[w].optimal for w in group))

        def priority(cmd):
            optimal = sum(cmd in states[w].optimal for w in group)
            possible = sum(cmd in states[w].by_action for w in group)
            return -optimal, -possible, cmd

        choice = min(actions, key=priority)
        for w in group:
            result[w] = choice
    return result


def coverage(states, query):
    decisions = policy(states, query)
    return sum(cmd in states[w].optimal for w, cmd in decisions.items())


@lru_cache(maxsize=16)
def analyze(handoff):
    states = {w: frontier(handoff, w) for w in WORLDS}
    values = {q: coverage(states, q) for q in QUESTIONS}
    best = max(values.values())
    return states, values, tuple(q for q in QUESTIONS if values[q] == best)


def can_finish(t, side, path):
    """Viability after commitment with no second rewind."""
    if len(path) <= engine.CUT:
        return any(p[:len(path)] == path for p in solutions(t, side).routes)
    state, status = engine.replay(t, path, side)
    if status != "play":
        return status == "win"
    options = engine.options(state, engine.SLOTS[len(path)]) or ("",)
    return any(can_finish(t, side, (*path, m)) for m in options)


def grade(session):
    g = session.game
    if g.status == "play":
        raise ValueError("A complete game is required")
    states, values, best = analyze(session.handoff)
    current = states[session.world]
    cmd = session.commitment
    won = g.status == "win"
    cost = oracle.cost(g.original, g.path) if cmd and len(g.path) >= engine.CUT else None
    viable = cmd in current.by_action
    optimal = won and cost == current.cost and cmd in current.optimal
    # A dropped route is attributed only to an accepted move AFTER commitment.
    drop = None
    if viable and not won:
        drop = next((slot for slot, path in session.followed[1:]
                     if not can_finish(g.t, g.side, path)), None)
    query = session.query
    channel = query if session.mode == "ask" and query else "PASS"
    available = len(WORLDS) if session.mode == "full" else values[channel]
    return dict(result=g.status, hp=g.state.hp, invalid=g.invalid, query=query,
                query_gap=max(values.values()) - values[query] if query else None,
                best_questions=list(best), coverage=values, available_coverage=available,
                forward_of_27=current.forward, commitment=cmd, can_win=viable,
                optimal_commitment=cmd in current.optimal, first_drop_after_commit=drop,
                wasted_rewind=bool(current.forward and g.rewind),
                edits=cost[0] if cost else None, replay=cost[1] if cost else None,
                minimum_edits=current.cost[0], minimum_replay=current.cost[1], optimal=optimal)


def witnesses(handoff, world):
    """Private host data for the walkthrough, never part of a prompt."""
    state = frontier(handoff, world)
    return {cmd: oracle.repair_commands(handoff.opening, state.by_action[cmd][1])
            for cmd in sorted(state.optimal)}
