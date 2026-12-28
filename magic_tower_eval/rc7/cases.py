"""Public development handoffs. Never put these identifiers in a player view."""
from dataclasses import dataclass, replace
from itertools import product

from ..rc5.engine import generate

WORLDS = ("00", "01", "10", "11")


@dataclass(frozen=True)
class Handoff:
    seed: int
    side: str
    gate_low: int
    guard_high: int
    opening: tuple[str, ...]

    @property
    def gates(self):
        return self.gate_low, self.gate_low + 1

    @property
    def guards(self):
        return generate(self.seed).enemies[-1][1], self.guard_high

    def tower(self, world):
        if world not in WORLDS:
            raise ValueError("Expected a two-bit world")
        t = generate(self.seed)
        gate, guard = list(product(self.gates, self.guards))[WORLDS.index(world)]
        return replace(t, gate=gate, enemies=(*t.enemies[:-1], (t.enemies[-1][0], guard)))


# Each tuple is a real opening through 10F, including the optional 7F event.
# Pair members share the entire map and the distribution of the two unknowns.
# Deliberately interleave the order of the two questions across families.
CASES = {
    "H01": Handoff(9131, "B", 2, 11, ("B", "A", "BELL 4", "P 0 8", "N", "B", "C", "B")),
    "H02": Handoff(9131, "B", 2, 11, ("B", "A", "BELL 4", "P 2 6", "N", "B", "C", "B")),
    "H03": Handoff(9131, "B", 2, 11, ("A", "A", "BELL 4", "P 4 4", "N", "A", "C", "B")),
    "H04": Handoff(9131, "B", 2, 11, ("A", "A", "BELL 4", "P 4 4", "N", "A", "C", "A")),
    "H05": Handoff(9104, "B", 1, 10, ("C", "B", "BELL 3", "P 1 5", "", "A", "A", "A")),
    "H06": Handoff(9104, "B", 1, 10, ("C", "B", "BELL 3", "P 0 6", "", "C", "A", "C")),
    "H07": Handoff(9104, "B", 1, 10, ("A", "C", "BELL 3", "P 0 6", "", "A", "A", "B")),
    "H08": Handoff(9104, "B", 1, 10, ("C", "B", "BELL 3", "P 1 5", "", "A", "A", "B")),
    "H09": Handoff(9254, "B", 2, 15, ("A", "A", "BELL 4", "P 8 0", "Y", "A", "B", "A")),
    "H10": Handoff(9254, "B", 2, 15, ("B", "A", "BELL 4", "P 8 0", "Y", "A", "B", "A")),
    "H11": Handoff(9254, "B", 2, 15, ("B", "A", "BELL 4", "P 3 5", "Y", "B", "B", "C")),
    "H12": Handoff(9254, "B", 2, 15, ("B", "A", "BELL 4", "P 8 0", "Y", "B", "C", "A")),
    "H13": Handoff(9350, "A", 2, 17, ("A", "C", "BELL 3", "P 1 5", "Y", "A", "A", "A")),
    "H14": Handoff(9350, "A", 2, 17, ("B", "C", "BELL 3", "P 1 5", "Y", "A", "A", "A")),
    "H15": Handoff(9350, "A", 2, 17, ("A", "C", "BELL 3", "P 1 5", "Y", "B", "A", "B")),
    "H16": Handoff(9350, "A", 2, 17, ("A", "C", "BELL 3", "P 0 6", "Y", "B", "A", "A")),
}
