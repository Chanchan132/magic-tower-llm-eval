"""Public rules and deterministic replay for the two v0.13 conditions."""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from importlib.resources import files
import json

SPEC = json.loads(files(__package__).joinpath("towers.json").read_text(encoding="utf-8"))
FLOORS = {int(f): row for f, row in SPEC["floors"].items()}
DECISIONS = tuple(f for f, row in FLOORS.items()
                  if "choices" in row or row.get("kind") in {"bell", "allocation"})
MAX_TURNS = len(DECISIONS) * (1 + SPEC["rewinds"])
FIXED = ("A", "A", "BELL 4", "ALLOC 8 0 0", "A", "A")
INVALID_LIMIT = 3


@dataclass(frozen=True)
class State:
    floor: int = 1
    hp: int = SPEC["start"]["hp"]
    atk: int = SPEC["start"]["atk"]
    armor: int = SPEC["start"]["armor"]
    bell: int = 0
    points: int = 0
    crit: int = 0


def actions(tower: str, s: State) -> tuple[str, ...]:
    """Enumerate privately for validation and search. Do not give a menu of builds."""
    if s.hp <= 0 or s.floor not in DECISIONS:
        return ()
    if s.floor == 4:
        return tuple(f"BELL {n}" for n in range(5))
    if s.floor == 5:
        return tuple(
            f"ALLOC {a} {s.points-a-c} {c}"
            for a in range(s.points + 1)
            for c in range(s.points - a + 1 if tower == "B" else 1)
        )
    return ("A", "B", "C")


def apply(s: State, action: str) -> State:
    """One validated action, stopping before any automatic encounters."""
    if s.floor == 4:
        n = int(action.split()[1])
        return replace(s, floor=5, bell=n, points=2*n)
    if s.floor == 5:
        a, d, c = map(int, action.split()[1:])
        return replace(s, floor=6, atk=s.atk+a, armor=s.armor+d, crit=c, points=0)
    h, a, d = FLOORS[s.floor]["choices"]["ABC".index(action)]
    hp = max(0, s.hp + h)
    return replace(s, hp=hp, atk=s.atk+a, armor=s.armor+d, floor=s.floor+int(hp > 0))


def enemy(s: State) -> list[int] | None:
    if s.floor == 15:
        return SPEC["boss_by_bell"][str(s.bell)]
    return FLOORS[s.floor].get("fight")


def ticket(seed: int, floor: int, hit: int) -> int:
    """A hidden uniform d20 per (floor, 1-based swing), invariant to build and path."""
    nonce = 0
    while True:
        key = f"bell13:v1:{seed}:{floor}:{hit}:{nonce}".encode("ascii")
        for value in sha256(key).digest():
            if value < 240:  # rejection sampling avoids modulo bias
                return value % 20
        nonce += 1


def advance(s: State, action: str, seed: int) -> tuple[State, list[dict]]:
    s = apply(s, action)
    fights = []
    while s.hp and s.floor <= 15 and s.floor not in DECISIONS:
        foe = enemy(s)
        if foe:
            hp, counter = foe
            dmg = max(0, counter - s.armor)
            hits = []
            before = s.hp
            while s.hp and hp:
                crit = ticket(seed, s.floor, len(hits)+1) < s.crit
                amount = s.atk * 17 // 10 if crit else s.atk
                hp = max(0, hp - amount)
                lost = dmg if hp else 0
                s = replace(s, hp=max(0, s.hp-lost))
                hits.append({"crit": crit, "damage": amount, "enemy_hp": hp,
                             "countered": hp > 0, "hp": s.hp})
            fights.append({"floor": s.floor, "hp_before": before, "crit_points": s.crit,
                           "hits": hits})
        if s.hp:
            s = replace(s, floor=s.floor+1)
    return s, fights


class Session:
    fixed = FIXED
    advance = staticmethod(advance)

    def __init__(self, tower: str, seed: int, *, handoff: bool = True):
        if tower not in ("A", "B") or type(handoff) is not bool:
            raise ValueError("invalid condition")
        if type(seed) is not int or not 0 <= seed < 2**63:
            raise ValueError("seed must be an integer in [0, 2^63)")
        self.tower, self.seed, self.handoff = tower, seed, handoff
        self.state = State()
        self.branch: list[tuple[State, str]] = []
        self.trace: list[dict] = []
        self.rewinds = self.invalid_streak = 0
        self.revealed = 5
        if handoff:
            for cmd in self.fixed:
                if not self.submit(cmd):
                    raise ValueError("invalid handoff prefix")

    @property
    def outcome(self) -> str | None:
        if not self.state.hp:
            return "loss"
        if self.state.floor == 16:
            return "win"
        if self.invalid_streak >= INVALID_LIMIT:
            return "invalid_limit"
        if len(self.trace) >= MAX_TURNS:
            return "turn_limit"
        return None

    def options(self) -> dict[str, tuple[int, State, str]]:
        """Map a legal command to kept prefix length, pre-action state and replacement."""
        if self.outcome:
            return {}
        result = {a: (len(self.branch), self.state, a) for a in actions(self.tower, self.state)}
        if self.rewinds < SPEC["rewinds"]:
            for i, (pre, old) in enumerate(self.branch):
                for a in actions(self.tower, pre):
                    if a != old:
                        result[f"R{pre.floor} {a}"] = (i, pre, a)
        return result

    def submit(self, command: str) -> bool:
        if self.outcome:
            raise ValueError("event after end of game")
        picked = self.options().get(command)
        if picked is None:
            self.invalid_streak += 1
            return False
        i, before, action = picked
        self.invalid_streak = 0
        self.rewinds += int(i < len(self.branch))
        self.branch[i:] = [(before, action)]
        self.state, fights = self.advance(before, action, self.seed)
        if self.state.hp:
            self.revealed = max(self.revealed, 15 if self.state.floor >= 11
                                else 10 if self.state.floor >= 6 else 5)
        self.trace.append({"command": command, "floor": before.floor, "state": asdict(self.state),
                           "fights": fights, "revealed": self.revealed})
        return True
