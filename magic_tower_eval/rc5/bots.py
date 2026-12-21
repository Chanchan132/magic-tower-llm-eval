"""Deterministic controls. Only the explicitly privileged reference gets the oracle."""

PUBLIC = ("guard", "rush", "hoard", "explore", "react", "planner")
BOTS = (*PUBLIC, "oracle")
FORK_CONTROLS = ("flip", "flip_update")


def decide(view, policy):
    """No seed, side, judge state, unobserved floor or future EX conditions."""
    if policy == "planner":
        from .forward import plan
        return plan(view)
    if policy not in PUBLIC:
        raise ValueError("Unknown public policy")
    slot = view["slot"]
    state = view["state"]
    choices = view["legal"]
    exposed = "boss" in view
    # React to the visible boss once, using simple build targets. Explore tries
    # the other key strategy regardless of whether the original path is live.
    if exposed and not view["rewound"]:
        if policy == "explore":
            room = view["rooms"]["2"]
            has_key = bool(room[view["path"]["2"]][3])
            target = max(room, key=lambda c: (bool(room[c][3]) != has_key, room[c][1]))
            if "R2 " + target in choices:
                return "R2 " + target
        if policy == "react":
            hp, hit = view["boss"][0]
            durable = hp > hit*3
            best_bell = (min(range(5), key=lambda n: view["boss"][n][1]-2*n)
                         if durable else 4)
            room = view["rooms"]["2"]
            target = max(room, key=lambda c: (bool(room[c][3]) != durable, room[c][1]))
            for cmd in (f"R2 {target}", f"R4 BELL {best_bell}",
                        f"R5 P 0 {2*state['bell']}" if durable else f"R5 P {2*state['bell']} 0"):
                if cmd in choices:
                    return cmd
    style = policy
    if policy == "react":
        if exposed:
            hp, hit = view["boss"][0]
            style = "guard" if hp > hit*3 else "rush"
        else:
            style = "guard"
    if slot.endswith("E"):
        take = style in ("rush", "explore") or (policy == "react" and view["offer"] == "Prayer")
        return "Y" if take else "N"
    if slot == "4":
        return {"guard": "BELL 4", "rush": "BELL 4",
                "hoard": "BELL 0", "explore": "BELL 2"}[style]
    if slot == "5":
        points = 2*state["bell"]
        atk = {"guard": 0, "rush": points, "hoard": 0, "explore": points//2}[style]
        return f"P {atk} {points-atk}"
    room = view["rooms"][slot]
    if (slot == "12" or (slot == "2" and style == "rush")) and not state["keys"]:
        return max(room, key=lambda c: room[c][3])
    weights = {"guard": (1, 3, 12, 0), "rush": (1, 12, 2, 0),
               "hoard": (5, 1, 2, 0), "explore": (1, 5, 5, 0)}[style]
    return max(room, key=lambda c: sum(x*y for x, y in zip(weights, room[c])))
