"""Fixed no-rewind policies. The policy sees only public offers and option deltas."""
import argparse
from collections import Counter
from itertools import permutations, product

from magic_tower_eval.rc1.cli import emit
from magic_tower_eval.rc5.engine import generate, EVENTS
from magic_tower_eval.rc5.game import Game
from magic_tower_eval.rc5.oracle import audit

SEEDS = (4203, 4259, 4260, 4264, 4279, 4281)


def choose(v, bell, attack, priority, accept):
    slot = v["slot"]
    if slot == "4":
        return f"BELL {bell}"
    if slot == "5":
        return f"P {attack} {2*bell-attack}"
    if slot.endswith("E"):
        return "Y" if v["offer"] in accept else "N"
    opts = v["rooms"][slot]
    return max(opts, key=lambda a: tuple(opts[a][j] for j in priority))


def sweep(seeds=SEEDS):
    seeds = tuple(seeds)
    boards = [generate(n) for n in seeds]
    sols = [audit(t) for t in boards]
    if any(a.issues() for a in sols):
        raise ValueError("Only use certified pairs")
    scores, reachable, signatures = Counter(), Counter(), set()
    best, top = -1, None
    for b in range(5):
        for atk, order, flags in product(range(2*b+1), permutations(range(4)), product((0, 1), repeat=3)):
            accept = [name for flag, name in zip(flags, EVENTS.values()) if flag]
            won = live = 0
            trace = []
            for t, sol in zip(boards, sols):
                for side, oracle in sol.sides.items():
                    g = Game(t, side)
                    while g.status == "play":
                        if not g.submit(choose(g.public(), b, atk, order, accept)):
                            raise AssertionError("Invalid Bot instruction")
                    trace.append(tuple(g.path))
                    won += g.status == "win"
                    live += g.original in oracle.routes
            signatures.add(tuple(trace))
            scores[won] += 1
            reachable[live] += 1
            if won > best:
                best = won
                top = dict(bell=b, attack=atk, priority="".join("HADK"[i] for i in order), accepts=accept)
    return dict(seeds=seeds, towers=2*len(seeds), policies=sum(scores.values()),
                distinct_traces=len(signatures), best_wins=best, example=top,
                max_retain_live=max(reachable), win_histogram=dict(sorted(scores.items())),
                viable_histogram=dict(sorted(reachable.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("seeds", type=int, nargs="*", default=SEEDS)
    emit(sweep(parser.parse_args().seeds))
