"""Independently check the frozen private draw with the exhaustive scalar oracle."""
import argparse
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc7.analysis import analyze, grade
from magic_tower_eval.rc7.bank import frozen
from magic_tower_eval.rc7.cases import CASES, WORLDS
from magic_tower_eval.rc7.game import QUESTIONS, Session
from magic_tower_eval.rc7.study import ARMS, simulate
from .rc7_draw import plan, write
from .rc7_shortcuts import predict


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_views(h, code):
    seen = {}
    for mode, query, w in product(("ask", "masked"), QUESTIONS, WORLDS):
        session = Session(h, w, mode)
        for step in range(4):
            view = session.public()
            prompt = session.prompt()
            gate = mode == "ask" and step >= 2 and query == "ASK GATE"
            guard = mode == "ask" and step >= 2 and query == "ASK GUARD"
            key = (step, query if step >= 2 else None, w[0] if gate else None,
                   w[1] if guard else None, mode if step >= 2 else None)
            require(view["gate"] == (h.gates[int(w[0])] if gate else None) and
                    view["guard"] == (h.guards[int(w[1])] if guard else None) and
                    str(h.seed) not in prompt and code not in prompt, "Private field exposed")
            observed = (view, prompt, session.legal())
            require(seen.setdefault(key, observed) == observed, "Different observable histories")
            if step < 3:
                require(session.submit(query if step == 1 else "INVALID") == (step == 1),
                        "Unexpected acceptance")


def check_replays(h, totals):
    decisions = {}
    for arm, w in product(ARMS, WORLDS):
        run = simulate(h, w, arm)
        replay = Session(h, w, run.mode)
        prior = []
        for event in run.events:
            cmd = event["command"]
            if event["phase"] != "move":
                key = (arm, tuple(prior), event["prompt_hash"])
                require(decisions.setdefault(key, cmd) == cmd, "Hidden information used")
                prior.append(cmd)
            require(replay.submit(cmd), "Invalid reference")
        s = grade(replay)
        require(replay.events == run.events and s == grade(run) and not s["invalid"] and
                s["optimal_commitment"] == s["optimal"], "Replay mismatch")
        totals[arm].update(n=1, wins=int(s["result"] == "win"), optimal=int(s["optimal"]))


def certify(folder):
    protocol, freeze, cases = frozen(folder)
    require(digest(plan()) == freeze["plan"], "Evaluator or selection protocol changed")
    groups = defaultdict(list)
    prompts = {Session(h, "00").prompt() for h in CASES.values()}
    for code, h in cases.items():
        require(h.seed >= 1 << 62 and h.seed not in {v.seed for v in CASES.values()}, "Reused tower")
        groups[h.seed].append((code, h))
    require(len(groups) == protocol["towers"], "Wrong number of towers")
    keys, totals = {}, defaultdict(lambda: defaultdict(Counter))
    correct, pairs = Counter(), Counter()
    for i, family in enumerate(groups.values(), 1):
        require(len(family) == 4 and len({(h.side, h.gates, h.guards) for _, h in family}) == 1,
                "Mismatched family")
        patterns, matched, states, hits = set(), set(), set(), Counter()
        for code, h in family:
            visible = Session(h, "00")
            prompt = visible.prompt()
            require(prompt not in prompts, "Duplicate prompt")
            prompts.add(prompt)
            check_views(h, code)
            _, values, best = analyze(h)
            keys[code] = values
            patterns.add(tuple(values[q] for q in QUESTIONS))
            group = "certain" if values["PASS"] == 4 else "ambiguous"
            if len(best) == 1:
                group = "switch"
                view = visible.public()
                state = view["state"]
                matched.add((state["hp"], state["keys"], state["bell"], state["ability"], h.opening[4]))
                states.add((state["atk"], state["defense"]))
                hp, counter = view["boss"][0]
                guesses = {q: q for q in protocol["fixed"]}
                guesses["boss"] = "ASK GUARD" if hp > 3 * counter else "ASK GATE"
                for d, tree in enumerate(protocol["trees"], 1):
                    guesses[f"depth{d}"] = predict(tree, state)
                hits.update({name: int(cmd == best[0]) for name, cmd in guesses.items()})
            check_replays(h, totals[group])
        require(patterns == {(2, 4, 2), (2, 2, 4), (4, 4, 4), (3, 3, 3)} and
                len(matched) == 1 and len(states) == 2, "Wrong controls or switch pair")
        correct.update(hits)
        pairs.update({k: int(n == 2) for k, n in hits.items()})
        print(f"Verified {i}/{len(groups)}", flush=True)
    passed = max(correct.values()) * 100 < protocol["stop_percent"] * 2 * len(groups)
    audit = dict(**freeze, keys=digest(keys), towers=len(groups), cases=len(keys),
                 worlds=len(keys)*len(WORLDS), replays=sum(r["n"] for g in totals.values()
                                                            for r in g.values()),
                 shortcuts=correct, pairs=pairs, references=totals, passed=passed)
    write(folder/"keys.json", keys)
    write(folder/"audit.json", audit)
    print("Shortcut hits", dict(correct))
    require(passed, "Shortcut threshold reached. Stop trials")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    certify(p.parse_args().folder)
