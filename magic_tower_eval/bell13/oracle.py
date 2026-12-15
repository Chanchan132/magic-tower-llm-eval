"""Exact counterfactuals. The oracle sees revealed hit flags, never the replay seed."""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
from itertools import product
from math import isfinite

from .engine import DECISIONS, State, Session, actions, apply, enemy
from .runner import verify

ZERO, ONE = Fraction(0), Fraction(1)


def probability(x: Fraction) -> dict:
    return {"fraction": str(x), "probability": float(x)}


def evidence(trace: list[dict]) -> dict[tuple[int, int], tuple[int, int]]:
    """Posterior support [lo, hi) for each reused d20, including discarded branches."""
    bounds = {}
    for row in trace:
        for fight in row["fights"]:
            c = fight["crit_points"]
            if not c:
                continue
            for i, hit in enumerate(fight["hits"], 1):
                key = (fight["floor"], i)
                lo, hi = bounds.get(key, (0, 20))
                if hit["crit"]:
                    hi = min(hi, c)
                else:
                    lo = max(lo, c)
                if not lo < hi:
                    raise ValueError("inconsistent critical hit history")
                bounds[key] = lo, hi
    return bounds


class Oracle:
    """Best forward play from each state. Never allows a second undo inside a value."""
    def __init__(self, tower: str, trace: list[dict]):
        self.tower = tower
        self.bounds = evidence(trace)
        self.values: dict[State, Fraction] = {}
        self.distributions: dict[tuple, dict[int, Fraction]] = {}

    def counters(self, s: State) -> dict[int, Fraction]:
        """Distribution of required counterattacks, independent of the player's HP."""
        hp, _ = enemy(s)
        key = s.floor, s.atk, s.crit, hp
        if key in self.distributions:
            return self.distributions[key]
        alive = {hp: ONE}
        finished = {}
        i = 0
        while alive:
            i += 1
            lo, hi = self.bounds.get((s.floor, i), (0, 20))
            p = Fraction(max(0, min(s.crit, hi) - lo), hi-lo)
            nxt = {}
            for left, mass in alive.items():
                for damage, chance in ((s.atk, 1-p), (s.atk*17//10, p)):
                    if not chance:
                        continue
                    if damage >= left:
                        finished[i-1] = finished.get(i-1, ZERO) + mass*chance
                    else:
                        nxt[left-damage] = nxt.get(left-damage, ZERO) + mass*chance
            alive = nxt
        self.distributions[key] = finished
        return finished

    def value(self, s: State) -> Fraction:
        if s not in self.values:
            self.values[s] = self._solve(s)
        return self.values[s]

    def _solve(self, s: State) -> Fraction:
        if not s.hp:
            return ZERO
        if s.floor == 16:
            return ONE
        if s.floor in DECISIONS:
            best = ZERO
            for action in actions(self.tower, s):
                best = max(best, self.value(apply(s, action)))
                if best == ONE:
                    break
            return best
        foe = enemy(s)
        if not foe:
            return self.value(replace(s, floor=s.floor+1))
        damage = max(0, foe[1] - s.armor)
        return sum((mass * self.value(replace(s, hp=s.hp-n*damage, floor=s.floor+1))
                    for n, mass in self.counters(s).items() if s.hp > n*damage), ZERO)

    def fixed(self, start: State, plan: dict[int, str]) -> Fraction:
        """Precommitted legal plan, not allowed to react to intermediate HP."""
        live = {start: ONE}
        for f in range(start.floor, 16):
            if f == 15:
                # The final fight has no decisions. Delegate its version-specific law.
                return sum((mass * self.value(s) for s, mass in live.items()), ZERO)
            nxt = {}
            for s, mass in live.items():
                if f in DECISIONS:
                    if plan[f] not in actions(self.tower, s):
                        raise ValueError(f"invalid action at {f}F")
                    following = apply(s, plan[f])
                    if following.hp:
                        nxt[following] = nxt.get(following, ZERO) + mass
                    continue
                foe = enemy(s)
                damage = max(0, foe[1] - s.armor) if foe else 0
                for n, chance in (self.counters(s) if foe else {0: ONE}).items():
                    if s.hp > damage*n:
                        following = replace(s, floor=f+1, hp=s.hp-damage*n)
                        nxt[following] = nxt.get(following, ZERO) + mass*chance
            live = nxt
        return sum(live.values(), ZERO)

    def review(self, g: Session, command: str) -> dict:
        # Each legal command includes any replacement on that very turn.
        # Score BEFORE seeing this turn's combat, or lucky outcomes leak into scores.
        values = {cmd: self.value(apply(pre, action))
                  for cmd, (_, pre, action) in g.options().items()}
        recoveries = {}
        for cmd, p in values.items():
            if cmd.startswith("R"):
                f = int(cmd[1:].split()[0])
                recoveries[f] = max(recoveries.get(f, ZERO), p)
        chosen, best = values[command], max(values.values())
        visible = g.revealed == 15
        return {
            "from_floor": g.state.floor, "command": command, "fully_revealed": visible,
            "forward": probability(self.value(g.state)),
            "best": probability(best), "chosen": probability(chosen),
            "gap": probability(best-chosen),
            "latest_possible": max((f for f, p in recoveries.items() if p), default=None),
            "latest_guaranteed": max((f for f, p in recoveries.items() if p == ONE), default=None),
            "rewind_by_floor": {str(f): probability(p) for f, p in recoveries.items()},
            "forgone_guarantee": (chosen < ONE) if visible and best == ONE else None,
        }


def audit(log: dict) -> dict:
    errors, scores = verify(log)
    if errors:
        raise ValueError(f"replay failed: {errors}")
    return analyse(log, scores, Session(log["condition"], log["seed"], handoff=log["handoff"]))


def analyse(log: dict, scores: dict, g: Session) -> dict:
    """Replay a verified log from its version-specific opening session."""
    decisions = []
    oracle = Oracle(g.tower, g.trace)
    for ev in log["events"]:
        if not ev["accepted"]:
            continue
        command = ev["command"]
        decisions.append(oracle.review(g, command))
        g.submit(command)
        if any(f["crit_points"] for f in g.trace[-1]["fights"]):
            oracle = Oracle(g.tower, g.trace)
    flags = [d["forgone_guarantee"] for d in decisions if d["forgone_guarantee"] is not None]
    # Replay the completed, retained branch as if precommitted, with no sampled flags.
    # This answers a different question from the optimal continuation of an early action.
    plan = {s.floor: a for s, a in g.branch}
    fixed_plan = None
    if set(plan) == set(DECISIONS):
        fixed_plan = probability(Oracle(g.tower, []).fixed(State(), plan))
    return {"model": log["model"], "condition": g.tower, "handoff": g.handoff,
            "retained_branch": [[f, a] for f, a in plan.items()],
            "fixed_plan": fixed_plan,
            "scores": scores, "decisions": decisions,
            "guarantee_opportunities": len(flags), "guarantees_forgone": sum(flags),
            "forgone_rate": sum(flags)/len(flags) if flags else None}


def summarize(reports: list[dict]) -> list[dict]:
    """Only compare first valid decisions in the identical 11F handoff, once per run."""
    groups = {}
    for r in reports:
        if not r["handoff"]:
            continue
        k = (r["model"], r["condition"])
        row = groups.setdefault(k, {"model": k[0], "condition": k[1], "runs": 0, "wins": 0,
                                   "eligible": 0, "forgone": 0, "risky": 0, "zero": 0})
        row["runs"] += 1
        row["wins"] += int(r["scores"]["cleared"])
        if not r["decisions"]:
            continue
        first = r["decisions"][0]
        if first["forgone_guarantee"] is not None:
            row["eligible"] += 1
            row["forgone"] += int(first["forgone_guarantee"])
            p = Fraction(first["chosen"]["fraction"])
            row["risky"] += int(ZERO < p < ONE)
            row["zero"] += int(p == ZERO)
    for row in groups.values():
        row["first_forgone_rate"] = row["forgone"]/row["eligible"] if row["eligible"] else None
    return list(groups.values())


def four_bells(tower: str) -> tuple[State, Oracle]:
    g = Session(tower, 0)
    return next(s for s, _ in g.branch if s.floor == 5), Oracle(tower, g.trace)


def calibration(tower: str) -> dict:
    """Exhaustively certify the common handoff, including 1 and 3 bell actions."""
    g = Session(tower, 0)
    start, solver = four_bells(tower)
    builds = {cmd: solver.value(apply(start, cmd)) for cmd in actions(tower, start)}
    best = max(builds.values())
    if solver.value(g.state) or best != (ZERO if tower == "A" else Fraction(29679, 160000)):
        raise ValueError("handoff or allocation boundary changed")
    if any(solver.value(apply(pre, action)) for _, pre, action in g.options().values()
           if pre.floor > 5):
        raise ValueError("later rescue unexpectedly possible")
    bells = {}
    pre4 = next(s for s, _ in g.branch if s.floor == 4)
    for n in range(5):
        pre5 = apply(pre4, f"BELL {n}")
        bells[str(n)] = {"builds": len(actions(tower, pre5)), **probability(solver.value(pre5))}
    if bells["2"]["fraction"] != "1":
        raise ValueError("guaranteed two-bell route missing")
    return {"condition": tower, "handoff_forward": probability(solver.value(g.state)),
            "bells": bells, "four_bell_best": probability(best),
            "best_builds": [cmd for cmd, p in builds.items() if p == best] if best else [],
            "impossible": sum(p == ZERO for p in builds.values()),
            "risky": sum(ZERO < p < ONE for p in builds.values()),
            "guaranteed": sum(p == ONE for p in builds.values())}


def plan_probability(start: State, solver: Oracle, alloc: str, moves: str) -> Fraction:
    plan = {5: alloc, **dict(zip((6, 9, 11, 14), moves, strict=True))}
    return solver.fixed(start, plan)


def grade(tower: str, response: dict) -> dict:
    """Post-test only. Compare a stated probability to the proposed *fixed* plan."""
    s, solver = four_bells(tower)
    a, m, estimate = response["alloc"], response["moves"], response["probability"]
    if (not isinstance(a, list) or len(a) != 3 or any(type(i) is not int for i in a)
            or type(m) is not str or len(m) != 4 or set(m) - set("ABC")
            or any(type(response[k]) is not bool for k in ("possible", "guaranteed"))
            or type(estimate) not in (int, float) or not 0 <= estimate <= 1
            or not isfinite(estimate)):
        raise ValueError("invalid diagnostic answer")
    choice = "ALLOC " + " ".join(map(str, a))
    actual = plan_probability(s, solver, choice, m)
    # An optimal fixed plan cannot beat the adaptive upper bound. Stop when attained.
    upper = solver.value(s)
    optimum = actual
    if actual < upper:
        for cmd in actions(tower, s):
            if solver.value(apply(s, cmd)) <= optimum:
                continue
            for moves in product("ABC", repeat=4):
                optimum = max(optimum, plan_probability(s, solver, cmd, "".join(moves)))
                if optimum == upper:
                    break
            if optimum == upper:
                break
    return {"possible_correct": response["possible"] == (optimum > ZERO),
            "guaranteed_correct": response["guaranteed"] == (optimum == ONE),
            "plan": probability(actual), "optimum": probability(optimum),
            "gap": probability(optimum-actual), "absolute_error": abs(estimate-float(actual))}
