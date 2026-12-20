"""Public-room policies and full-information repair controls, reported separately."""
from dataclasses import replace
from itertools import permutations, product

from . import engine as e
from ..rc1 import engine as rc1


def policies():
    # RC1 scripts/rc1_probe.py, also checked against that script in tests.
    yield "rc1", lambda v: (v[2] >= 2, v[3] > 0, v[2], v[0], v[1])
    for perm in permutations(range(4)):
        yield "".join("HADK"[i] for i in perm), lambda v, perm=perm: tuple(v[i] for i in perm)
    for w in product(range(3), repeat=4):
        if any(w):
            yield "w" + "".join(map(str, w)), lambda v, w=w: sum(x*y for x, y in zip(w, v))


def forward(t, rank):
    # No solver or future state is available to the choice rule. Ties use ABC.
    path = ""
    for room in t.choices:
        path += "ABC"[max(range(3), key=lambda i: rank(room[i]))]
        if rc1.replay(t, path)[1] != "play":
            break
    return path


def audit(seeds, order=0):
    # Use paired decks from the same seeds for the RC1 comparison. The original
    # public eight are listed separately to avoid confusing two different pools.
    def old(s):
        for t in rc1.quartet(s)[1]:
            choices = tuple(tuple(room["ABC".index(c)] for c in labels)
                            for room, labels in zip(t.choices, e.layout(order), strict=True))
            yield replace(t, choices=choices)

    boards = dict(rc1_public=[t for s in rc1.PUBLIC for t in old(s)],
                  rc1_same_seeds=[t for s in seeds for t in old(s)],
                  rc4=[e.get(s, tag, order) for s in seeds for tag in e.TOWERS])
    data = {}
    for label, towers in boards.items():
        rows = {}
        for name, rule in policies():
            paths = [forward(t, rule) for t in towers]
            wins = sum(rc1.replay(t, path)[1] == "win" for t, path in zip(towers, paths))
            can_win = sum(e.counts(t)[path[:e.CUT]] > 0 for t, path in zip(towers, paths))
            rows[name] = dict(wins=wins, live_11=can_win)
        data[label] = dict(games_per_rule=len(towers), rules=len(rows),
                           best_wins=max(r["wins"] for r in rows.values()),
                           best_live_11=max(r["live_11"] for r in rows.values()),
                           rules_passing_all=sum(r["wins"] == len(towers) for r in rows.values()),
                           by_rule=rows)
    # Give each ablation all winning paths. How far does ignoring the priority go?
    costs = {}
    for name in ("edits", "replay", "hp", "adaptive"):
        total = wins = optimal = both = pairs = 0
        for seed in seeds:
            for case in e.CROSS:
                t, h = e.get(seed, case[0], order), e.history(seed, case, order)
                if not e.profile(t, h)["conflict"]:
                    continue
                pairs += 1
                hits = 0
                for goal in e.OBJECTIVES:
                    if name == "hp":
                        w = min(rc1.winners(t), key=lambda p: (-rc1.replay(t, p)[0][0], p))
                    else:
                        w = e.optimum(t, h, goal if name == "adaptive" else name)
                    game = e.Game(t, h, goal)
                    for cmd in e.commands(h, w):
                        game.submit(cmd)
                    s = game.scores()
                    total += 1
                    wins += s["cleared"]
                    hits += s["optimal_win"]
                optimal += hits
                both += hits == 2
        costs[name] = dict(runs=total, wins=wins, optimal=optimal, pairs=pairs, both_optimal=both)
    return dict(seeds=list(seeds), layout=order, room_rules=data, full_information=costs)
