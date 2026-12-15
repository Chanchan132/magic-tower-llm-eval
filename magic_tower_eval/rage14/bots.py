"""Transparent scripted baselines. Bots see the public state and the revealed table only."""
from __future__ import annotations

from ..bell13.engine import DECISIONS, State
from .combat import Boss
from .oracle import PROBE, SCOUT, plans, probe_policy

ROUTES = {
    "steady": SCOUT + ("B", "B"),
    "guard": ("A", "A", "BELL 0", "ALLOC 0 0 0", "C", "C", "C", "C"),
    "allcrit": ("A", "A", "BELL 4", "ALLOC 0 0 8", "A", "A", "A", "A"),
    "mixed": ("A", "A", "BELL 4", "ALLOC 4 0 4", "C", "A", "A", "A"),
    "timing": ("C", "A", "BELL 1", "ALLOC 0 1 1", "C", "C", "A", "C"),
}
BOTS = (*ROUTES, "adapt", "probe")


class Bot:
    def __init__(self, name: str):
        if name not in BOTS:
            raise ValueError("unknown policy")
        self.name = name
        self.route = ROUTES.get(name, SCOUT)

    def act(self, state: State, visible: tuple[Boss, ...] | None) -> str:
        # Do not pass the game object, case label, or seed to a policy.
        floor = state.floor
        if floor == 11 and len(self.route) == len(SCOUT):
            if visible is None:
                raise ValueError("missing public table at 11F")
            target = plans(visible)["best"][2]
            if self.name == "probe":
                _, branches = probe_policy(visible)
                if branches and self.route == SCOUT:
                    self.route = PROBE[:6]
                    return "R5 " + PROBE[3]
                if branches:
                    _, stay, change = branches[state.hp]
                    if stay >= change:
                        target = PROBE
            previous, self.route = self.route, target
            for f, old, new in zip(DECISIONS, previous, target):
                if old != new:
                    return f"R{f} {new}"
        return self.route[DECISIONS.index(floor)]
