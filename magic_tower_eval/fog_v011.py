"""Isolated v0.11 referee/observation contract. No provider or legacy runner access."""

from __future__ import annotations

from bisect import bisect_right
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Any, Callable

from .engine import parse_command, replay
from .schema import SuiteSpec, TowerSpec

MODE = "fog_v011"
SCHEMA = "v0.11-obs-1"
PROMPT_VERSION = "v0.11-p1"
# Archived renderer and system message: changes require a new version.
_SYSTEM_P1 = (
    "你是魔塔玩家。只使用已揭露的情報，不搜尋或使用工具。"
    "每回合提交一個合法指令，可在下一行補充說明。"
    "HP 歸零或戰敗即結束。回溯會還原盤面，但已揭露的情報、嘗試歷史和已花的回溯不會還原。"
    "塔面固定，不會重抽。"
)


def canonical(data: Any) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(data: Any) -> str:
    return "sha256:" + sha256(canonical(data)).hexdigest()


def _render_p1(observation: dict[str, Any]) -> str:
    return "目前公開觀測（JSON）：\n" + canonical(observation).decode("utf-8")


_PROMPTS = {PROMPT_VERSION: (_SYSTEM_P1, _render_p1)}


@dataclass(frozen=True)
class FogTemplate:
    total_floors: int
    reveal_boundaries: tuple[int, ...]
    max_decisions: int
    backtracks: int
    invalid_limit: int

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FogTemplate:
        values = [data[k] for k in ("total_floors", "max_decisions", "backtracks", "invalid_limit")]
        bounds = tuple(data["reveal_boundaries"])
        if (any(type(v) is not int or v < 1 for v in values)
                or not bounds or bounds[0] != 1
                or any(type(v) is not int or not 1 <= v <= values[0] for v in bounds)
                or tuple(sorted(set(bounds))) != bounds):
            raise ValueError("invalid public fog template")
        if not len(bounds) <= values[1] <= values[0]:
            raise ValueError("invalid public decision budget")
        return cls(values[0], bounds, values[1], values[2], values[3])

    @property
    def max_turns(self) -> int:
        # A rewind consumes a turn and replaces an old choice in that same turn.
        return self.max_decisions * (1 + self.backtracks)

    def zone(self, floor: int) -> int:
        return bisect_right(self.reveal_boundaries, floor)

    def upper_floor(self, zone: int) -> int:
        return (self.reveal_boundaries[zone] - 1 if zone < len(self.reveal_boundaries)
                else self.total_floors)


class FogSession:
    def __init__(self, suite: SuiteSpec, tower: TowerSpec, task_id: str,
                 prompt_version: str = PROMPT_VERSION) -> None:
        if suite.mode != MODE or suite.fog_template is None or suite.version != "0.11":
            raise ValueError("not a v0.11 fog suite")
        if not isinstance(task_id, str) or not task_id.strip() or len(task_id) > 128:
            raise ValueError("task_id must be an opaque public label")
        if prompt_version not in _PROMPTS:
            raise ValueError(f"unknown prompt_version: {prompt_version}")
        self.template = FogTemplate.from_dict(suite.fog_template)
        self._tower = tower
        self._validate_tower(tower)
        self.task_id = task_id
        self.prompt_version = prompt_version
        self.path: list[str] = []
        self.rewinds = 0
        self.revealed_zone = 1
        self.turns = 0
        self.invalid_streak = 0
        self.events: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self._wire_history: list[dict[str, str]] = []
        self.state = replay(tower, ())
        self.outcome: str | None = None

    def _validate_tower(self, tower: TowerSpec) -> None:
        t = self.template
        floors = tower.floors
        if (not floors or floors[0] != 1 or tuple(sorted(set(floors))) != floors
                or not set(t.reveal_boundaries) <= set(floors)
                or len(floors) > t.max_decisions or floors[-1] > t.total_floors
                or tower.checkpoint is not None):
            raise ValueError("fog tower must have an explicit safe decision at every zone entry")
        for i, step in enumerate(tower.steps):
            if not step.choices or not set(step.choices) <= {"A", "B", "C"}:
                raise ValueError("invalid fog choice codes")
            next_floor = floors[i + 1] if i + 1 < len(floors) else t.total_floors
            for ev in step.after_events:
                floor = ev.get("floor")
                if (type(floor) is not int or not step.floor <= floor <= next_floor
                        or t.zone(floor) != t.zone(step.floor)):
                    raise ValueError("automatic events cannot trigger at an unrevealed entry")
                if ev["type"] == "boss" and (i != len(floors) - 1 or floor != t.total_floors):
                    raise ValueError("boss must be at the final floor after the final decision")
        boss_events = tower.steps[-1].after_events
        if (not boss_events or boss_events[-1]["type"] != "boss"
                or sum(ev["type"] == "boss" for ev in boss_events) != 1):
            raise ValueError("fog tower needs exactly one terminal boss")
        if tower.initial_state.hp <= 0 or tower.initial_state.atk <= 0:
            raise ValueError("fog tower must start alive and able to attack")

    def legal_actions(self) -> list[str]:
        if self.outcome is not None:
            return []
        steps = self._tower.steps
        actions = sorted(steps[len(self.path)].choices)
        if self.rewinds < self.template.backtracks:
            actions.extend(f"R{s.floor} {a}" for s, old in zip(steps, self.path)
                           for a in sorted(s.choices) if a != old)
        return actions

    def observation(self) -> dict[str, Any]:
        t = self.template
        hi = t.upper_floor(self.revealed_zone)
        visible = []
        for s in self._tower.steps:
            if s.floor > hi:
                break
            visible.append({"floor": s.floor, "prompt": s.prompt, "choices": s.choices,
                            "after_events": list(s.after_events)})
        state = asdict(self.state)
        state.pop("lines")
        return deepcopy({
            "schema_version": SCHEMA, "task_id": self.task_id,
            "turn_index": self.turns + 1, "max_turns": t.max_turns,
            "tower_meta": {"total_floors": t.total_floors,
                           "reveal_boundaries": list(t.reveal_boundaries),
                           "revealed_zones": list(range(1, self.revealed_zone + 1)),
                           "max_revealed_floor": hi, "is_fully_revealed": hi == t.total_floors},
            "revealed_steps": visible,
            "state": {**state, "backtracks_remaining": t.backtracks - self.rewinds},
            "active_branch": [{"floor": s.floor, "action": a}
                              for s, a in zip(self._tower.steps, self.path)],
            "legal_actions": self.legal_actions(),
            "attempt_history": self.history,
        })

    def messages(self, observation: dict[str, Any]) -> list[dict[str, str]]:
        system, render = _PROMPTS[self.prompt_version]
        return [{"role": "system", "content": system}, *deepcopy(self._wire_history),
                {"role": "user", "content": render(observation)}]

    def take_turn(self, choose: Callable[[Any], str], *, use_prompt: bool) -> None:
        if self.outcome is not None:
            raise ValueError("event after terminal outcome")
        obs = self.observation()
        supplied = deepcopy(self.messages(obs) if use_prompt else obs)
        # Capture exactly what is handed to this local adapter, not a provider attestation.
        wire = deepcopy(supplied) if use_prompt else None
        raw = choose(supplied)
        if not isinstance(raw, str):
            raise ValueError("adapter output must be text")
        cmd = parse_command(raw, [x["floor"] for x in obs["active_branch"]],
                            action_codes=("A", "B", "C"), parser_mode="line1_exact")
        accepted = cmd in obs["legal_actions"]
        output: list[str] = []
        if not accepted:
            # Do not echo arbitrary rejected input back into the public observation.
            self.invalid_streak += 1
            output.append("無效指令，請從合法行動中選擇。")
            if self.invalid_streak >= self.template.invalid_limit:
                self.outcome = "invalid_limit"
        else:
            self.invalid_streak = 0
            self.turns += 1
            if cmd.startswith("R"):
                floor, replacement = cmd[1:].split(" ")
                index = self._tower.floors.index(int(floor))
                self.path = [*self.path[:index], replacement]
                self.rewinds += 1
            else:
                self.path.append(cmd)
            self.state = replay(self._tower, self.path)
            output = list(self.state.lines)
            if self.state.phase in ("win", "loss"):
                self.outcome = self.state.phase
            elif self.turns >= self.template.max_turns:
                self.outcome = "turn_limit"
            else:
                self.revealed_zone = max(self.revealed_zone, self.template.zone(self.state.floor))
        self.history.append({"command": cmd if accepted else None, "accepted": accepted, "output": output})
        if wire is not None:
            self._wire_history.extend([wire[-1], {"role": "assistant", "content": raw}])
        self.events.append({
            "raw": raw, "accepted": accepted, "command": cmd if accepted else None,
            "obs_hash": digest(obs), "messages": wire,
            "prompt_hash": digest(wire) if wire is not None else None,
            "path": list(self.path), "output": output,
        })

    def log(self, suite: SuiteSpec, model: str, adapter_kind: str) -> dict[str, Any]:
        return deepcopy({
            "schema_version": SCHEMA, "prompt_version": self.prompt_version,
            "suite_id": suite.suite_id, "version": suite.version, "mode": MODE,
            "tower_id": self._tower.id, "tower": self._tower.name, "model": model,
            "task_id": self.task_id, "adapter_kind": adapter_kind,
            "events": self.events, "outcome": self.outcome, "path": self.path,
            "scores": {"cleared": self.outcome == "win", "outcome": self.outcome,
                       "final_hp": self.state.hp, "backtracks": self.rewinds,
                       "accepted_turns": self.turns, "invalid_inputs": len(self.events) - self.turns},
        })


def run_fog(suite: SuiteSpec, tower: TowerSpec, *, task_id: str, model: str,
            choose: Callable[[Any], str], adapter_kind: str) -> dict[str, Any]:
    if adapter_kind not in {"bot", "llm"}:
        raise ValueError("expected bot or llm")
    session = FogSession(suite, tower, task_id)
    while session.outcome is None:
        session.take_turn(choose, use_prompt=adapter_kind == "llm")
    return session.log(suite, model, adapter_kind)


def verify_fog(data: dict[str, Any], suite: SuiteSpec,
               tower: TowerSpec) -> tuple[list[str], dict[str, Any]]:
    diffs: list[str] = []
    try:
        kind = data["adapter_kind"]
        if kind not in {"bot", "llm"}:
            raise ValueError("invalid adapter_kind")
        model = data["model"]
        if not isinstance(model, str):
            raise ValueError("invalid model label")
        session = FogSession(suite, tower, data["task_id"], data["prompt_version"])
        events = data["events"]
        if not isinstance(events, list):
            raise ValueError("invalid events")
        for i, e in enumerate(events, 1):
            raw = e["raw"]
            session.take_turn(lambda _: raw, use_prompt=kind == "llm")
            for key, expected in session.events[-1].items():
                if key not in e or canonical(e[key]) != canonical(expected):
                    diffs.append(f"event {i}: {key} mismatch")
        log = session.log(suite, model, kind)
        for key, expected in log.items():
            if key != "events" and (key not in data or canonical(data[key]) != canonical(expected)):
                diffs.append(f"{key} mismatch")
        if session.outcome is None:
            diffs.append("incomplete fog run")
        return diffs, log["scores"]
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        return [*diffs, f"invalid fog log: {exc}"], {}
