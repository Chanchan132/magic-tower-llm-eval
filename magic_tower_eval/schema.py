"""Declarative data structures for Magic Tower suites, towers, and run states."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
from typing import Any


@dataclass(frozen=True)
class InitialState:
    hp: int
    atk: int
    keys: int = 0
    coins: int = 0
    hp_cap: int | None = None
    potions: int = 0
    potion_heal: int = 0
    armor: int = 0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InitialState:
        return cls(
            hp=int(data["hp"]),
            atk=int(data["atk"]),
            keys=int(data.get("keys", 0)),
            coins=int(data.get("coins", 0)),
            hp_cap=int(data["hp_cap"]) if data.get("hp_cap") is not None else None,
            potions=int(data.get("potions", 0)),
            potion_heal=int(data.get("potion_heal", 0)),
            armor=int(data.get("armor", 0)),
        )


@dataclass(frozen=True)
class TowerStep:
    floor: int
    prompt: str
    choices: dict[str, dict[str, Any]]
    after_events: tuple[dict[str, Any], ...] = ()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TowerStep:
        return cls(
            floor=int(data["floor"]),
            prompt=str(data["prompt"]),
            choices={str(k): dict(v) for k, v in data["choices"].items()},
            after_events=tuple(dict(ev) for ev in data.get("after_events", [])),
        )


@dataclass(frozen=True)
class TowerSpec:
    id: str
    name: str
    initial_state: InitialState
    steps: tuple[TowerStep, ...]
    opening_paragraphs: tuple[str, ...]
    status_fields: tuple[str, ...] = ("hp", "atk", "keys", "coins")
    seed_path: tuple[str, ...] | None = None
    checkpoint: tuple[str, ...] | None = None
    history_heading: str = "已結束的本局紀錄"
    choice_log_verb: str = "已執行"
    track_supply_armory: bool = False

    # v0.10 explicitly requires the solver and extra score fields. Earlier
    # specs omit the flag. They may use the solver without changing log format.
    # An explicit False always requests exhaustive search.
    use_hp_thresholds: bool | None = None

    @cached_property
    def required_health(self):
        from .health_threshold import build_threshold
        return build_threshold(self)

    @cached_property
    def health_bound(self):
        """Compile the exact bound once per compatible tower, never by tower id."""
        if self.use_hp_thresholds is False:
            return None
        try:
            return self.required_health
        except ValueError:
            if self.use_hp_thresholds:
                raise
            # Older towers can have capped healing, automatic items or other
            # effects that the monotone-health solver deliberately rejects.
            return None

    @property
    def floors(self) -> tuple[int, ...]:
        return tuple(step.floor for step in self.steps)

    @property
    def action_codes(self) -> tuple[str, ...]:
        return tuple(sorted({code for step in self.steps for code in step.choices}))

    def step_by_floor(self, floor: int) -> TowerStep:
        for step in self.steps:
            if step.floor == floor:
                return step
        raise KeyError(f"Unknown decision floor: {floor}")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TowerSpec:
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            initial_state=InitialState.from_dict(data["initial_state"]),
            steps=tuple(TowerStep.from_dict(s) for s in data["steps"]),
            opening_paragraphs=tuple(str(p) for p in data["opening_paragraphs"]),
            status_fields=tuple(str(f) for f in data.get("status_fields", ("hp", "atk", "keys", "coins"))),
            seed_path=tuple(str(c) for c in data["seed_path"]) if data.get("seed_path") is not None else None,
            checkpoint=tuple(str(c) for c in data["checkpoint"]) if data.get("checkpoint") is not None else None,
            history_heading=str(data.get("history_heading", "已結束的本局紀錄")),
            choice_log_verb=str(data.get("choice_log_verb", "已執行")),
            track_supply_armory=bool(data.get("track_supply_armory", False)),
            use_hp_thresholds=bool(data["use_hp_thresholds"]) if "use_hp_thresholds" in data else None,
        )


@dataclass(frozen=True)
class SuiteSpec:
    suite_id: str
    version: str
    title: str
    mode: str  # "blind" | "fixed_failure_rewind" | "midgame"
    towers: tuple[TowerSpec, ...]
    parser_mode: str = "leading_token"  # "line1_exact" | "leading_token"
    allow_rewind_after_loss: bool = True
    require_status_line: bool = False
    track_min_changes: bool = False
    prompt_condition: str | None = None
    strict_replay: bool = False
    fog_template: dict[str, Any] | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SuiteSpec:
        return cls(
            suite_id=str(data["suite_id"]),
            version=str(data["version"]),
            title=str(data["title"]),
            mode=str(data["mode"]),
            towers=tuple(TowerSpec.from_dict(t) for t in data["towers"]),
            parser_mode=str(data.get("parser_mode", "leading_token")),
            allow_rewind_after_loss=bool(data.get("allow_rewind_after_loss", True)),
            require_status_line=bool(data.get("require_status_line", False)),
            track_min_changes=bool(data.get("track_min_changes", False)),
            strict_replay=bool(data.get("strict_replay", False)),
            fog_template=data.get("fog_template"),
        )


@dataclass
class ReplayState:
    floor: int
    hp: int
    hp_cap: int | None
    atk: int
    keys: int
    coins: int
    potions: int
    potion_heal: int
    armor: int
    phase: str = "play"  # "play" | "win" | "loss"
    reason: str = ""
    lines: list[str] = field(default_factory=list)
    drink_floor: int | None = None
