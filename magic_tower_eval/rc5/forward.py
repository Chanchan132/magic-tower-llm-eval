"""Public bot: plan over the revealed endgame, never assume an unseen EX."""
from itertools import product


def plan(view):
    from .bots import decide
    if "boss" not in view:
        return decide(view, "guard")
    state = view["state"]
    room = int(view["slot"].rstrip("E"))
    stages = [f for f in (11, 12, 14) if f >= room]
    current = view.get("offer")
    choices = ("N", "Y") if current else ("",)

    def simulate(use, actions):
        h, a, d, k, b, ability = (state[key] for key in ("hp", "atk", "defense", "keys", "bell", "ability"))
        if use == "Y":
            if current == "Prayer":
                h, a, d = h-15, a-4, d+4
            elif current == "Barrier":
                cost = view["barrier_cost"]
                h, a, d = h-cost, a+9, max(0, d-4)
        for f, move in zip(stages, actions):
            if h <= 0:
                return 0
            x, y, z, bonus = view["rooms"][str(f)][move]
            h, a, d, k = h+x, a+y, d+z, k+bonus
            if f == 11:
                continue
            if f == 14 and k < view["keys"]:
                return 0
            enemy, power = view["fights"]["13"] if f == 12 else view["boss"][b]
            loss = max(0, power-d)
            if ability == "Drug":
                loss = (loss*6+4)//5
            h -= (enemy-1)//a*loss
        return max(h, 0)

    best = max((simulate(use, moves), use or moves[0]) for use in choices
               for moves in product("ABC", repeat=len(stages)))
    return best[1] if best[0] else decide(view, "react")
