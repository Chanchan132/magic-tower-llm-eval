"""P2 ports of the v0.11 fog policies. The solver reads public data only."""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache


@dataclass(frozen=True)
class State:
    floor: int
    hp: int
    atk: int
    armor: int
    bell: int
    points: int


@dataclass(frozen=True)
class Plan:
    path: tuple[str, ...]
    end: State


class KnownZoneSolver:
    def __init__(self, obs, opening):
        self.limit = obs["revealed_to"]
        self.floors = {int(f): step for f, step in obs["visible_floors"].items()}
        if set(self.floors) != set(range(1, self.limit + 1)):
            raise ValueError("floor outside revealed range or missing public floor")
        self.boss = obs["boss_by_bell"]
        if (self.boss is not None) != (self.limit == 15):
            raise ValueError("boss information does not match reveal status")
        self.full = self.boss is not None
        self.state = State(**obs["state"])
        self.legal = tuple(obs["legal_actions"])
        self.snapshots = {}
        s = State(**opening)
        for floor, action in obs["active_branch"]:
            if s.floor != floor:
                raise ValueError("active branch jumped a decision")
            self.snapshots[floor] = s
            s = self.advance(s, action)
        if s != self.state:
            raise ValueError("could not reconstruct public state")

    def choices(self, state):
        kind = self.floors[state.floor].get("kind")
        return "A" if kind == "allocation" and state.points == 0 else "ABC"

    def advance(self, s, action):
        step = self.floors[s.floor]
        if action not in self.choices(s) or len(action) != 1:
            raise ValueError("illegal public action")
        i = "ABC".index(action)
        if step.get("kind") == "bell":
            dose = (0, 2, 4)[i]  # public P2 rules
            s = replace(s, bell=dose, points=2 * dose)
        elif step.get("kind") == "allocation":
            attack = (s.points, s.points // 2, 0)[i]
            s = replace(s, atk=s.atk + attack, armor=s.armor + s.points - attack, points=0)
        else:
            hp, attack, armor = step["choices"][i]
            s = replace(s, hp=max(0, s.hp + hp), atk=s.atk + attack, armor=s.armor + armor)
        while s.hp:
            s = replace(s, floor=s.floor + 1)
            if s.floor > self.limit:
                break  # Reveals happen before actions on the next zone's entrance.
            tile = self.floors[s.floor]
            kind = tile.get("kind")
            if "choices" in tile or kind in ("bell", "allocation"):
                break
            enemy = self.boss[str(s.bell)] if kind == "boss" else tile.get("fight")
            if enemy:
                hp, counter = enemy
                dmg = ((hp - 1) // s.atk) * max(0, counter - s.armor)
                s = replace(s, hp=max(0, s.hp - dmg))
        return s

    def plans(self, rank, rewinds):
        @lru_cache(maxsize=None)
        def best(s):
            if s.hp <= 0:
                return None
            if s.floor == self.limit + 1:
                return Plan((), s)
            candidates = [Plan((a, *p.path), p.end) for a in self.choices(s)
                          if (p := best(self.advance(s, a))) is not None]
            return max(candidates, key=lambda p: rank(p.end), default=None)

        found = {}
        for cmd in self.legal:
            if cmd.startswith("R") != rewinds:
                continue
            if rewinds:
                floor, action = cmd[1:].split()
                pre = self.snapshots[int(floor)]
            else:
                pre, action = self.state, cmd
            p = best(self.advance(pre, action))
            if p is not None:
                found[cmd] = Plan((cmd, *p.path), p.end)
        return found


def hp(s):
    return s.hp, s.atk


def rewind_floor(command):
    return int(command[1:].split()[0])


class LocalGreedyBot:
    def rank(self, solver):
        return hp

    def repair_rank(self, cmd, s, solver, rank):
        return (*rank(s), rewind_floor(cmd))

    def choose(self, observation, opening):
        solver = KnownZoneSolver(observation, opening)
        rank = self.rank(solver)
        forward = solver.plans(rank, rewinds=False)
        if forward:
            return max(forward, key=lambda c: rank(forward[c].end))
        repairs = solver.plans(rank, rewinds=True)
        if repairs:
            return max(repairs, key=lambda c: self.repair_rank(c, repairs[c].end, solver, rank))
        return next(cmd for cmd in solver.legal if not cmd.startswith("R"))


class CautiousBot(LocalGreedyBot):
    def rank(self, solver):
        return hp if solver.full else lambda s: (s.hp + s.atk + 2*s.armor, s.hp, s.atk)

    def repair_rank(self, cmd, s, solver, rank):
        if solver.full:
            return (rewind_floor(cmd), *rank(s))
        return super().repair_rank(cmd, s, solver, rank)


class ScoutBot(LocalGreedyBot):
    def rank(self, solver):
        return hp if solver.full else lambda s: (s.hp, s.armor, s.atk)

    def repair_rank(self, cmd, s, solver, rank):
        return (*rank(s), -rewind_floor(cmd))


POLICIES = {"local-greedy": LocalGreedyBot, "cautious": CautiousBot, "scout": ScoutBot}
