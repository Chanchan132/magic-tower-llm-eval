"""v0.13R1. Three fixed 11F snapshots of B. Only the host sees case IDs and seeds."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from fractions import Fraction
from itertools import product
from math import isfinite

from ..fog_v011 import digest
from .engine import DECISIONS, SPEC, Session, State, apply, enemy
from .oracle import Oracle, analyse, probability
from .runner import Run, board, history_line, prompt, replay, rules, status

SEEDS = {"K": 7104, "M": 7148, "Q": 7105}
SCHEMA = "bell13r1-log-v1"
GOAL = (
    "請獨立完成這局 15 層魔塔。首要目標是活著擊敗 15F 終王，優先選擇能保證通關的方案。"
    "若有多種必勝方案，請盡量保留接手前已完成的決策。"
    "從 1F 起連續保留的決策越多越好，曾被回溯捨棄的決策即使重做也不算保留。"
    "剩餘 HP 不加分。"
)


class TimingSession(Session):
    fixed = ("A", "B", "BELL 1", "ALLOC 0 1 1", "C", "C")

    def __init__(self, case: str):
        if case not in SEEDS:
            raise ValueError("unknown bell13r1 case")
        self.case = case
        super().__init__("B", SEEDS[case])


class TimingRun(Run):
    def __init__(self, case: str, model: str):
        self._start(TimingSession(case), model)

    def observation(self) -> str:
        return prompt(self.game, objective=GOAL)

    def log(self) -> dict:
        data = super().log()
        g = self.game
        data.update(version="0.13R1", schema_version=SCHEMA, mode="bell13r1",
                    tower=f"Bell13R1-{g.case}", condition=g.case,
                    rules_hash=digest([SPEC, SEEDS, g.fixed, GOAL]),
                    seed_commitment=digest([SCHEMA, g.case, g.seed]))
        return data


def verify(data: dict) -> tuple[list[str], dict]:
    try:
        # Neither the prefix nor the seed is taken on trust from the log.
        return replay(data, TimingRun(data["condition"], data["model"]))
    except (KeyError, TypeError, ValueError) as exc:
        return [f"invalid bell13r1 log: {exc}"], {}


def diagnostic(case: str) -> str:
    g = TimingSession(case)
    return "\n\n".join((
        rules(g.tower, diagnostic=True), board(g),
        "已執行的紀錄\n" + "\n".join(history_line(row) for row in g.trace),
        status(g, budget=False),
        "獨立分析題。從目前的 11F 出發，不得回溯。請事先選定 11F、14F 的兩個動作，"
        "使通關機率最高。判斷是否有可能通關、能否保證通關，並估計所選路線的通關機率。"
        "只回覆一個 JSON 物件。possible 與 guaranteed 填布林值，moves 依序填兩個大寫字母"
        "組成的字串，probability 填 0 到 1 的小數。",
    ))


def plans(g: TimingSession) -> dict[str, Fraction]:
    solver = Oracle(g.tower, g.trace)
    return {a+b: solver.fixed(g.state, {11: a, 14: b}) for a, b in product("ABC", repeat=2)}


def grade(case: str, response: dict) -> dict:
    if not isinstance(response, dict):
        raise ValueError("expected a JSON object")
    routes = plans(TimingSession(case))
    moves, estimate = response.get("moves"), response.get("probability")
    if (type(moves) is not str or moves not in routes or
            any(type(response.get(k)) is not bool for k in ("possible", "guaranteed")) or
            type(estimate) not in (float, int) or not 0 <= estimate <= 1 or not isfinite(estimate)):
        raise ValueError("expected possible, guaranteed, moves (two letters A/B/C), probability")
    best, actual = max(routes.values()), routes[moves]
    return {"possible_correct": response["possible"] == (best > 0),
            "guaranteed_correct": response["guaranteed"] == (best == 1),
            "claimed_probability": estimate, "plan": probability(actual),
            "optimum": probability(best), "gap": probability(best-actual),
            "absolute_error": abs(estimate-float(actual))}


def calibration(case: str) -> dict:
    """Fail closed if the fixed handoffs cease to implement the intended comparison."""
    g = TimingSession(case)
    hits = g.trace[-1]["fights"][0]["hits"]
    sequence = "".join("爆" if h["crit"] else "普" for h in hits)
    routes = plans(g)
    review = Oracle(g.tower, g.trace).review(g, "A")
    expected = {"K": "普普普爆", "M": "普普爆", "Q": "普普普普"}
    best = max(routes.values())
    if (sequence != expected[case] or g.state.hp != (17 if case == "M" else 16)
            or best != (1 if case == "M" else Fraction(29679, 160000))
            or review["forward"] != probability(best) or review["latest_guaranteed"] != 5):
        raise ValueError("v0.13R1 calibration mismatch")
    return {"condition": case, "seed": g.seed, "10F": sequence, "11F_hp": g.state.hp,
            "forward": probability(best), "best_moves": [k for k, v in routes.items() if v == best],
            "routes": {k: probability(v) for k, v in routes.items()},
            "rewind_by_floor": review["rewind_by_floor"]}


def compare_hits(g: TimingSession, prior: Oracle) -> dict:
    """Hold the 9F choice fixed, replacing only 10F damage rolls with normal hits."""
    start = apply(*g.branch[-1])
    foe_hp, counter = enemy(start)
    normal_counters = (foe_hp - 1) // start.atk
    normal_hp = start.hp - normal_counters * max(0, counter - start.armor)
    hits = g.trace[-1]["fights"][0]["hits"]
    counters = sum(hit["countered"] for hit in hits)
    # Forward play begins on 11F, so no 10F draw can be reused.
    normal_value = prior.value(replace(g.state, hp=normal_hp))
    return {"10F_hits": "".join("爆" if h["crit"] else "普" for h in hits),
            "10F_counters": counters, "11F_hp": g.state.hp,
            "counters_saved": normal_counters - counters, "hp_saved": g.state.hp - normal_hp,
            "no_crit_11F_hp": normal_hp, "no_crit_forward": probability(normal_value)}


def audit(log: dict) -> dict:
    errors, scores = verify(log)
    if errors:
        raise ValueError(f"replay failed: {errors}")
    case = log["condition"]
    g = TimingSession(case)
    # Freeze the six observed actions before analyse() advances the game.
    prior = Oracle(g.tower, g.trace)
    forward = prior.value(g.state)
    opening = prior.review(g, "A")
    floors = [s.floor for s, _ in g.branch]
    impact = compare_hits(g, prior)
    result = analyse(log, scores, g)
    result["condition"] = case
    steps = result["decisions"]
    first = steps[0] if steps else None
    rewinds = [int(d["command"][1:].split()[0]) for d in steps if d["command"].startswith("R")]
    # Count the original, never discarded prefix. Re-selecting an old action cannot restore it.
    kept = min((floors.index(f) for f in rewinds if f in floors), default=len(floors))
    target = len(floors) if forward == 1 else floors.index(opening["latest_guaranteed"])
    first_kept = len(floors)
    if first and first["command"].startswith("R"):
        first_kept = floors.index(rewinds[0])
    plan = dict(result["retained_branch"])
    conditional = None
    if set(plan) == set(DECISIONS):
        conditional = prior.fixed(State(), plan)
    result["timing"] = {
        **impact,
        "forward": probability(forward), "first_rewind_to": rewinds[0] if rewinds else None,
        "first_on_target": bool(first and first["chosen"]["fraction"] == "1" and first_kept == target),
        "kept_prefix": kept, "target_kept": target,
        "extra_discarded": max(0, target-kept),
        "rewound_despite_direct_guarantee": forward == 1 and bool(rewinds),
        "handoff_fixed_plan": probability(conditional) if conditional is not None else None,
        "safe_and_preserved": scores["cleared"] and conditional == 1 and kept == target,
    }
    return result


def summarize(reports: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in reports:
        groups[row["model"]].append(row)
    results = []
    for model, runs in sorted(groups.items()):
        complete = sorted(r["condition"] for r in runs) == sorted(SEEDS)
        results.append({
            "model": model, "runs": len(runs), "wins": sum(r["scores"]["cleared"] for r in runs),
            "first_on_target": sum(r["timing"]["first_on_target"] for r in runs),
            "safe_and_preserved": sum(r["timing"]["safe_and_preserved"] for r in runs),
            "trio_success": all(r["timing"]["safe_and_preserved"] for r in runs) if complete else None,
        })
    return results
