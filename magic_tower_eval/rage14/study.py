"""Host diagnostics. The paired sweep uses the same seeds for every policy."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from itertools import product

from ..bell13 import engine as base
from ..bell13.oracle import probability
from .bots import BOTS, ROUTES, Bot
from .combat import fight
from .engine import CASES, Session, table
from .oracle import Oracle, fixed, plans, probe_policy


def fourth_hit(case: str) -> dict:
    """Intervene on just hit four in an actual seed-0 prefix, not a synthetic hero."""
    g = Session(case, 0)
    for cmd in ROUTES["timing"][:-1]:
        if not g.submit(cmd):
            raise ValueError("invalid probe")
    s = base.apply(g.state, ROUTES["timing"][-1])
    boss = g.bosses[s.bell]
    result = {}
    for name, flag in (("normal", False), ("critical", True)):
        after, combat = fight(s, boss, g.seed, force=(4, flag))
        result[name] = {"hp": after.hp, "won": after.floor == 16, "hits": combat["hits"]}
    return {"case": case, "seed": g.seed, "boss_hp": boss.hp, "entry_hp": s.hp, **result}


def check() -> dict:
    """Full-information forward bounds. These are not available to the blind bots."""
    cases = {}
    for case in CASES:
        bosses = table(case)
        best = plans(bosses)
        p_probe, branches = probe_policy(bosses)
        cases[case] = {
            "probe": probability(p_probe),
            "probe_hp": {str(hp): {"weight": probability(w), "stay": probability(a),
                                   "change": probability(b)}
                         for hp, (w, a, b) in branches.items()},
            "full_forward": probability(Oracle(bosses).value(base.State())),
            "full_forward_no_crit": probability(Oracle(bosses, allow_crit=False).value(base.State())),
            "scout_plan_count": best["count"],
            "scout_options": {},
        }
        for key in ("best", "zero", "crit"):
            p, keep, route = best[key]
            cases[case]["scout_options"][key] = {
                "chance": probability(p), "keep": keep, "route": list(route),
            }
    # Isolate 15F combat. Earlier build and critical rolls stay as in the original.
    ablation = []
    for case, name in (("K", "mixed"), ("M", "mixed"), ("S", "timing"), ("W", "timing")):
        for rage, crit in product((False, True), repeat=2):
            bosses = tuple(replace(b, rage=rage, crit=crit) for b in table(case))
            ablation.append({"case": case, "policy": name, "rage": rage, "boss_crit": crit,
                             **probability(fixed(bosses, ROUTES[name]))})
    return {"cases": cases, "ablation": ablation,
            "forced_hit_4": [fourth_hit(c) for c in ("S", "W")]}


def trial(case: str, seed: int, name: str) -> tuple[Session, Bot]:
    g = Session(case, seed)
    bot = Bot(name)
    while not g.outcome:
        cmd = bot.act(g.state, g.visible)
        if not g.submit(cmd):
            raise ValueError(f"illegal bot action {cmd}")
    return g, bot


def sweep(start: int, count: int, *, record=None) -> dict:
    if count < 1 or start < 0 or start + count > 2**63:
        raise ValueError("use a positive count and seeds in [0, 2^63)")
    rows, outcomes = [], {}
    for case in CASES:
        for name in BOTS:
            wins = undos = rage = boss_crit = 0
            results = outcomes[case, name] = []
            examples = {}
            routes = {}
            for seed in range(start, start + count):
                g, bot = trial(case, seed, name)
                routes[bot.route] = routes.get(bot.route, 0) + 1
                hits = [hit for e in g.trace for f in e["fights"] if f["floor"] == 15
                        for hit in f["hits"]]
                won = g.outcome == "win"
                results.append(g.outcome)
                wins += won
                undos += g.rewinds
                rage += any(h["rage"] for h in hits)
                boss_crit += any(h["boss_crit"] for h in hits)
                examples.setdefault(g.outcome, seed)
                if record:
                    record((case, name, seed, g.outcome, g.state.hp, g.rewinds,
                            " ".join("!" if h["crit"] else "." for h in hits),
                            sum(h["rage"] for h in hits), sum(h["boss_crit"] for h in hits)))
            if name == "probe":
                p, _ = probe_policy(table(case))
            else:
                if len(routes) != 1:
                    raise ValueError("fixed-plan estimator cannot score adaptive policies")
                p = fixed(table(case), next(iter(routes)))
            if (p == 1 and wins != count) or (p == 0 and wins):
                raise ValueError("simulation contradicts an exact probability boundary")
            rows.append({
                "case": case, "bot": name,
                "routes": [{"actions": list(route), "runs": n} for route, n in routes.items()],
                "exact": probability(p), "wins": wins, "observed": wins/count,
                "rewinds": undos, "rage_runs": rage, "boss_crit_runs": boss_crit,
                "first_seeds": examples,
            })
    paired = {}
    for left, right in ((("M", "adapt"), ("M", "probe")), (("S", "timing"), ("W", "timing"))):
        label = "/".join(left) + " vs " + "/".join(right)
        counts = Counter(f"{a}-{b}" for a, b in zip(outcomes[left], outcomes[right], strict=True))
        paired[label] = dict(sorted(counts.items()))
    return {"schema": "rage14-sweep-v1", "seed_start": start, "seeds_per_cell": count,
            "runs": count * len(rows), "paired": paired, "rows": rows}
