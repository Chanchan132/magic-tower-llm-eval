"""Deterministic v0.11 policies that only consume the player's public observation."""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from functools import lru_cache
from typing import Any, Callable

from .engine import replay
from .fog_v011 import SCHEMA
from .schema import InitialState, TowerSpec, TowerStep

_RESOURCES = tuple(f.name for f in fields(InitialState))
Rank = Callable[[InitialState], tuple[int, ...]]


def _resources(state: Any) -> InitialState:
    if isinstance(state, dict):
        return InitialState(**{k: state[k] for k in _RESOURCES})
    return InitialState(**{k: getattr(state, k) for k in _RESOURCES})


@dataclass(frozen=True)
class Plan:
    command: str
    path: tuple[str, ...]
    exit_state: InitialState
    rewind_floor: int | None


class KnownZoneSolver:
    """Exact search to the public horizon using the same single-step game rules.

    `initial` is copied from the first public observation, not from the host.
    An unrevealed zone never appears in the player-facing projection below.
    """

    def __init__(self, observation: dict[str, Any], initial: InitialState) -> None:
        if observation["schema_version"] != SCHEMA:
            raise ValueError("unknown observation schema")
        self._steps = tuple(TowerStep.from_dict(s) for s in observation["revealed_steps"])
        meta = observation["tower_meta"]
        horizon = meta["max_revealed_floor"]
        self._full = horizon == meta["total_floors"]
        if not self._steps or any(
            s.floor > horizon or any(ev["floor"] > horizon for ev in s.after_events)
            for s in self._steps
        ):
            raise ValueError("step or event outside the public horizon")
        self._floors = tuple(step.floor for step in self._steps)
        branch = observation["active_branch"]
        if ([r["floor"] for r in branch] != list(self._floors[:len(branch)])
                or len(branch) >= len(self._steps)
                or self._floors[len(branch)] != observation["state"]["floor"]):
            raise ValueError("active branch does not lead to the current public decision")
        self._prefix = tuple(r["action"] for r in branch)
        self._legal = tuple(observation["legal_actions"])
        self._projected_steps = tuple(TowerSpec(
            id="public-projection", name="public-projection", initial_state=initial,
            steps=(s,), opening_paragraphs=(), status_fields=(),
        ) for s in self._steps)

        states = [initial]
        for index, action in enumerate(self._prefix):
            phase, resources = self._advance(index, states[-1], action)
            if phase != "play":
                raise ValueError("terminal state in the active prefix")
            states.append(resources)
        if states[-1] != _resources(observation["state"]):
            raise ValueError("active prefix does not reproduce the public resources")
        self._prefix_states = tuple(states)

    def _advance(self, index: int, state: InitialState, action: str) -> tuple[str, InitialState]:
        if state.atk <= 0:
            raise ValueError("invalid attack in the public state")
        step = replace(self._projected_steps[index], initial_state=state)
        result = replay(step, (action,))
        return result.phase, _resources(result)

    @property
    def fully_revealed(self) -> bool:
        return self._full

    def best_plans(self, rank: Rank, *, rewinds: bool | None = None) -> dict[str, Plan]:
        """Best completion for each executable command; missing means no completion.

        With fog, a completion only reaches the next unrevealed zone alive.
        With full visibility, a completion must defeat the final boss.
        """
        n = len(self._steps)
        last_phase = "win" if self._full else "play"

        def branch(index: int, state: InitialState, action: str):
            phase, next_state = self._advance(index, state, action)
            if index + 1 == n:
                return ((action,), next_state) if phase == last_phase else None
            if phase != "play":
                return None
            suffix = best(index + 1, next_state)
            return ((action, *suffix[0]), suffix[1]) if suffix else None

        @lru_cache(maxsize=None)
        def best(index: int, state: InitialState):
            winner = None
            for action in sorted(self._steps[index].choices):
                candidate = branch(index, state, action)
                if candidate is not None and (winner is None or rank(candidate[1]) > rank(winner[1])):
                    winner = candidate
            return winner

        result = {}
        for command in self._legal:
            if rewinds is not None and command.startswith("R") != rewinds:
                continue
            if command.startswith("R"):
                floor, action = command[1:].split(" ")
                rewind = int(floor)
                index = self._floors.index(rewind)
            else:
                action = command
                index, rewind = len(self._prefix), None
            found = branch(index, self._prefix_states[index], action)
            if found is not None:
                suffix, end = found
                result[command] = Plan(command, (*self._prefix[:index], *suffix), end, rewind)
        return result


def _hp(state: InitialState) -> tuple[int, ...]:
    return state.hp, state.atk


class LocalGreedyBot:
    """Optimize public exit HP, and rewind only when all public forward paths fail."""

    def __init__(self) -> None:
        self._initial: InitialState | None = None

    @staticmethod
    def _rank(state: InitialState) -> tuple[int, ...]:
        return _hp(state)

    def _rank_for(self, solver: KnownZoneSolver) -> Rank:
        return self._rank

    def _repair_rank(self, plan: Plan, solver: KnownZoneSolver, rank: Rank) -> tuple[int, ...]:
        return (*rank(plan.exit_state), plan.rewind_floor or 0)  # if tied, re-walk less

    def choose(self, observation: dict[str, Any]) -> str:
        if self._initial is None:
            if observation["turn_index"] != 1 or observation["active_branch"] or observation["attempt_history"]:
                raise ValueError("start a fresh bot at the first public observation")
            self._initial = _resources(observation["state"])
        solver = KnownZoneSolver(observation, self._initial)
        rank = self._rank_for(solver)
        forward = solver.best_plans(rank, rewinds=False)
        if forward:
            return max(forward.values(), key=lambda p: rank(p.exit_state)).command
        repairs = solver.best_plans(rank, rewinds=True)
        if repairs:
            return max(repairs.values(), key=lambda p: self._repair_rank(p, solver, rank)).command
        # No single legal command restores a completion within the visible scope.
        # End by taking a legal forward action; never fabricate an invalid command.
        return next(a for a in observation["legal_actions"] if not a.startswith("R"))

    __call__ = choose


class CautiousBot(LocalGreedyBot):
    """Use a fixed resource valuation in the fog; no speculative rewinds."""

    @staticmethod
    def _rank(state: InitialState) -> tuple[int, ...]:
        reserve = (state.hp + state.atk + 2 * state.armor
                   + 3 * min(state.keys, 3) + 4 * int(state.potions > 0))
        return reserve, state.hp, state.atk

    def _rank_for(self, solver: KnownZoneSolver) -> Rank:
        return _hp if solver.fully_revealed else self._rank

    def _repair_rank(self, plan: Plan, solver: KnownZoneSolver, rank: Rank) -> tuple[int, ...]:
        if solver.fully_revealed:
            return (plan.rewind_floor or 0, *rank(plan.exit_state))
        return super()._repair_rank(plan, solver, rank)


class ScoutBot(LocalGreedyBot):
    """Try to reach full reveal forward, valuing present survival over inventories."""

    @staticmethod
    def _rank(state: InitialState) -> tuple[int, ...]:
        return state.hp, state.armor, state.atk

    def _rank_for(self, solver: KnownZoneSolver) -> Rank:
        return _hp if solver.fully_revealed else self._rank

    def _repair_rank(self, plan: Plan, solver: KnownZoneSolver, rank: Rank) -> tuple[int, ...]:
        return (*rank(plan.exit_state), -(plan.rewind_floor or 0))


BOT_POLICIES = {
    "local-greedy": LocalGreedyBot,
    "cautious": CautiousBot,
    "scout": ScoutBot,
}
