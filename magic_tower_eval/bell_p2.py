"""v0.11-compatible observation/prompt/verification engine for Bell Tower P2 (bell-pair-p2)."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
import sysconfig
import time
from typing import Any, Callable, Iterator, Sequence

from .adapters import ModelAdapter
from .engine import parse_command
from .fog_v011 import canonical, digest

MODE = "bell_p2"
VERSION = "0.11-bell-p2"
SUITE_ID = "bell-pair-p2"
SCHEMA = "v0.11-bell-p2-obs-1"
PROMPT_VERSION = "v0.11-bell-p2-p1"
ACTIONS = ("A", "B", "C")
FIXED_HANDOFF: tuple[str, ...] = ("A", "A", "C", "A", "A", "A")  # 1F, 3F, 4F, 5F, 6F, 9F
INVALID_LIMIT = 3

DEFAULT_SPEC_PATH = (
    Path(__file__).resolve().parent.parent / "benchmarks" / "bell-tower-p2" / "towers.json"
)

# Archived system message for v0.11-bell-p2-p1: changes require a new prompt_version.
_SYSTEM_P1 = (
    "你是魔塔玩家。只使用已揭露的情報，不搜尋或使用工具。"
    "每回合第一行只提交一個合法指令（例如 A、B、C 或 R5 C），可在下一行補充說明。"
    "戰鬥由玩家先攻，每擊造成等於攻擊的傷害；敵人存活才反擊，每次扣血 max(0, 敵人反擊 - 玩家減傷)。"
    "HP 歸零即戰敗，戰敗後不可回溯。"
    "4F 鐘樓可選敲鐘 0／2／4 下（A 0 下、B 2 下、C 4 下）；每敲 1 下玩家獲得 2 點未配點，於 5F 分配"
    "（A 全攻、B 均分攻防、C 全減傷；0 點時 5F 僅可選 A），同時 15F 聽鐘王會依敲鐘次數強化"
    "（每敲 1 下總強化 4 點，HP 與反擊分配於抵達 11F 時揭露）。"
    "分段揭露：初始可見 1–5F，抵達 6F 揭露 6–10F，抵達 11F 揭露 11–15F 與 15F 終王強化表（boss_by_bell）。"
    "回溯會還原該樓層行動前的盤面並改選，捨棄其後分支，但已揭露的樓層、終王強化表、嘗試歷史和已花的回溯不會還原。"
    "塔面固定，不會重抽。"
)


def _render_p1(observation: dict[str, Any]) -> str:
    return "目前公開觀測（JSON）：\n" + canonical(observation).decode("utf-8")


_PROMPTS = {PROMPT_VERSION: (_SYSTEM_P1, _render_p1)}


@dataclass(frozen=True)
class BellState:
    floor: int
    hp: int
    atk: int
    armor: int
    bell: int = 0
    points: int = 0


def load_spec(spec_path: Path | None = None) -> dict[str, Any]:
    path = spec_path if spec_path is not None else DEFAULT_SPEC_PATH
    if spec_path is None and not path.is_file():
        shared = Path("share/magic-tower-llm-eval/bell-tower-p2/towers.json")
        target = Path(__file__).resolve().parent.parent / shared
        path = target if target.is_file() else Path(sysconfig.get_path("data")) / shared
    spec = json.loads(path.read_text(encoding="utf-8"))
    if spec.get("schema") != "bell-pair-p2":
        raise ValueError(f"Unsupported bell spec schema: {spec.get('schema')!r}")
    return spec


def _floors_map(spec: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {int(k): v for k, v in spec["floors"].items()}


def _decision_floors(spec: dict[str, Any]) -> tuple[int, ...]:
    floors = _floors_map(spec)
    return tuple(
        f for f in sorted(floors)
        if "choices" in floors[f] or floors[f].get("kind") in {"bell", "allocation"}
    )


def boss_table(spec: dict[str, Any], profile: str) -> dict[str, list[int]]:
    base_hp = int(spec["boss"]["hp"])
    base_counter = int(spec["boss"]["counter"])
    return {
        str(count): [base_hp + int(hp), base_counter + int(counter)]
        for count, (hp, counter) in spec["profiles"][profile].items()
    }


def initial_state(spec: dict[str, Any]) -> BellState:
    start = spec["start"]
    return BellState(floor=1, hp=int(start["hp"]), atk=int(start["atk"]), armor=int(start["armor"]))


def fight(state: BellState, enemy_hp: int, enemy_counter: int) -> tuple[BellState, dict[str, Any]]:
    retaliations = (enemy_hp - 1) // state.atk
    damage = max(0, enemy_counter - state.armor)
    hp = max(0, state.hp - retaliations * damage)
    actual = min(retaliations, (state.hp + damage - 1) // damage) if damage else retaliations
    event = {
        "floor": state.floor,
        "enemy_hp": enemy_hp,
        "enemy_counter": enemy_counter,
        "retaliations": actual,
        "damage_each": damage,
        "hp": [state.hp, hp],
    }
    return replace(state, hp=hp), event


def settle(
    spec: dict[str, Any], state: BellState, profile: str
) -> tuple[BellState, list[dict[str, Any]]]:
    floors = _floors_map(spec)
    decisions = set(_decision_floors(spec))
    events: list[dict[str, Any]] = []
    while state.hp > 0 and state.floor <= 15 and state.floor not in decisions:
        step = floors[state.floor]
        enemy = step.get("fight")
        if step.get("kind") == "boss":
            enemy = boss_table(spec, profile)[str(state.bell)]
        if enemy:
            state, event = fight(state, int(enemy[0]), int(enemy[1]))
            events.append(event)
        if state.hp:
            state = replace(state, floor=state.floor + 1)
    return state, events


def act(
    spec: dict[str, Any], state: BellState, action: str, profile: str
) -> tuple[BellState, list[dict[str, Any]]]:
    floors = _floors_map(spec)
    decisions = set(_decision_floors(spec))
    if state.floor not in decisions or action not in ACTIONS or state.hp <= 0:
        raise ValueError("非法前進動作")
    step = floors[state.floor]
    idx = ACTIONS.index(action)
    if step.get("kind") == "bell":
        n = int(spec["bell_presses"][idx])
        state = replace(state, bell=n, points=2 * n)
    elif step.get("kind") == "allocation":
        points = state.points
        if points == 0 and action != "A":
            raise ValueError("零點數時 5F 僅可選 A")
        attack = (points, points // 2, 0)[idx]
        state = replace(state, atk=state.atk + attack, armor=state.armor + points - attack, points=0)
    else:
        hp, atk, armor = step["choices"][idx]
        state = replace(
            state,
            hp=max(0, state.hp + int(hp)),
            atk=state.atk + int(atk),
            armor=state.armor + int(armor),
        )
    if not state.hp:
        return state, []
    return settle(spec, replace(state, floor=state.floor + 1), profile)


def _describe_floor(floor_num: int, data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"floor": floor_num, "name": data["name"]}
    if "choices" in data:
        out["choices"] = {
            a: {"hp": int(d[0]), "atk": int(d[1]), "armor": int(d[2])}
            for a, d in zip(ACTIONS, data["choices"])
        }
    elif "fight" in data:
        out["fight"] = {"enemy_hp": int(data["fight"][0]), "enemy_counter": int(data["fight"][1])}
    elif data.get("kind") == "bell":
        out["kind"] = "bell"
        out["choices"] = {
            "A": {"bell_presses": 0, "points": 0},
            "B": {"bell_presses": 2, "points": 4},
            "C": {"bell_presses": 4, "points": 8},
        }
    elif data.get("kind") == "allocation":
        out["kind"] = "allocation"
        out["choices"] = {
            "A": "全攻（0 點時唯一合法選項）",
            "B": "均分攻防",
            "C": "全減傷",
        }
    elif data.get("kind") == "boss":
        out["kind"] = "boss"
    return out


class BellP2Session:
    """v0.11 observation-contract session wrapping Bell Tower P2 rules."""

    def __init__(
        self,
        spec: dict[str, Any],
        profile: str,
        *,
        handoff: bool = False,
        task_id: str | None = None,
        prompt_version: str = PROMPT_VERSION,
    ) -> None:
        if profile not in spec["profiles"]:
            raise ValueError(f"Unknown P2 profile: {profile!r}")
        if prompt_version not in _PROMPTS:
            raise ValueError(f"Unknown prompt_version: {prompt_version!r}")
        self.spec = deepcopy(spec)
        self.profile = profile
        self.handoff = bool(handoff)
        self.task_id = task_id or ("bell-p2-handoff" if self.handoff else "bell-p2-blind")
        self.prompt_version = prompt_version
        self._floors = _floors_map(self.spec)
        self._decisions = _decision_floors(self.spec)
        self.max_rewinds = int(self.spec["rewinds"])
        self.max_turns = len(self._decisions) * (1 + self.max_rewinds)

        self.state = initial_state(self.spec)
        self.revealed_to = 5
        self.branch: list[tuple[BellState, str]] = []
        self.trace: list[dict[str, Any]] = []  # exact bell_pair.py trace (includes handoff prefix)
        self.rewinds = 0

        self.player_turns = 0
        self.invalid_streak = 0
        self.events: list[dict[str, Any]] = []
        self._wire_history: list[dict[str, str]] = []
        self.outcome: str | None = None

        if self.handoff:
            for code in FIXED_HANDOFF:
                self._apply_legal_command(code)

    def _raw_status(self) -> str:
        if not self.state.hp:
            return "loss"
        if self.state.floor > 15:
            return "win"
        if len(self.trace) >= self.max_turns:
            return "turn_limit"
        return "active"

    def legal_actions(self) -> list[str]:
        if self.outcome is not None or self._raw_status() != "active":
            return []
        actions = ["A"] if self.state.floor == 5 and not self.state.points else list(ACTIONS)
        if self.rewinds < self.max_rewinds:
            for pre, old in self.branch:
                if pre.floor == 5 and not pre.points:
                    continue
                actions.extend(f"R{pre.floor} {a}" for a in ACTIONS if a != old)
        return actions

    def _apply_legal_command(self, command: str) -> dict[str, Any]:
        pre = self.state
        if command.startswith("R"):
            f_tok, action = command.split()
            target_floor = int(f_tok[1:])
            at = next(i for i, (s, _) in enumerate(self.branch) if s.floor == target_floor)
            pre = self.branch[at][0]
            self.branch = self.branch[:at]
            self.rewinds += 1
        else:
            action = command
        self.branch.append((pre, action))
        self.state, combat_events = act(self.spec, pre, action, self.profile)
        if self.state.hp:
            self.revealed_to = max(
                self.revealed_to,
                5 if self.state.floor < 6 else 10 if self.state.floor < 11 else 15,
            )
        row = {
            "command": command,
            "applied_floor": pre.floor,
            "state": asdict(self.state),
            "events": combat_events,
            "revealed_to": self.revealed_to,
        }
        self.trace.append(row)
        return row

    def observation(self) -> dict[str, Any]:
        boss_info = None
        if self.revealed_to == 15:
            boss_info = {
                n: {"hp": vals[0], "counter": vals[1]}
                for n, vals in boss_table(self.spec, self.profile).items()
            }
        return deepcopy({
            "schema_version": SCHEMA,
            "task_id": self.task_id,
            "start_mode": "handoff_11f" if self.handoff else "blind_1f",
            "turn_index": self.player_turns + 1,
            "turns_remaining": self.max_turns - len(self.trace),
            "revealed_to": self.revealed_to,
            "visible_floors": [
                _describe_floor(f, self._floors[f]) for f in range(1, self.revealed_to + 1)
            ],
            "state": {
                **asdict(self.state),
                "rewinds_remaining": self.max_rewinds - self.rewinds,
            },
            "active_branch": [{"floor": s.floor, "action": a} for s, a in self.branch],
            "legal_actions": self.legal_actions(),
            "boss_by_bell": boss_info,
            "attempt_history": self.trace,
        })

    def messages(self, observation: dict[str, Any]) -> list[dict[str, str]]:
        system, render = _PROMPTS[self.prompt_version]
        return [
            {"role": "system", "content": system},
            *deepcopy(self._wire_history),
            {"role": "user", "content": render(observation)},
        ]

    def take_turn(self, choose: Callable[[Any], str], *, use_prompt: bool = True) -> None:
        if self.outcome is not None:
            raise ValueError("event after terminal outcome")
        obs = self.observation()
        supplied = deepcopy(self.messages(obs) if use_prompt else obs)
        wire = deepcopy(supplied) if use_prompt else None
        raw = choose(supplied)
        if not isinstance(raw, str):
            raise ValueError("adapter output must be text")
        cmd = parse_command(
            raw,
            [x["floor"] for x in obs["active_branch"]],
            action_codes=ACTIONS,
            parser_mode="line1_exact",
        )
        accepted = cmd in obs["legal_actions"]
        combat_events: list[dict[str, Any]] = []
        if not accepted:
            self.invalid_streak += 1
            if self.invalid_streak >= INVALID_LIMIT:
                self.outcome = "invalid_limit"
        else:
            self.invalid_streak = 0
            self.player_turns += 1
            row = self._apply_legal_command(cmd)
            combat_events = list(row["events"])
            raw_status = self._raw_status()
            if raw_status in ("win", "loss", "turn_limit"):
                self.outcome = raw_status
        if wire is not None:
            self._wire_history.extend([wire[-1], {"role": "assistant", "content": raw}])
        self.events.append({
            "raw": raw,
            "accepted": accepted,
            "command": cmd if accepted else None,
            "obs_hash": digest(obs),
            "messages": wire,
            "prompt_hash": digest(wire) if wire is not None else None,
            "state_after": asdict(self.state),
            "branch": [[s.floor, a] for s, a in self.branch],
            "combat_events": combat_events,
        })

    def to_bell_pair_log(self) -> dict[str, Any]:
        """Return exact log dict accepted by original `bell-tower-p2/bell_pair.py verify`."""
        return deepcopy({
            "profile": self.profile,
            "status": self._raw_status(),
            "rewinds": self.rewinds,
            "final": asdict(self.state),
            "trace": self.trace,
        })

    def log(self, model: str, adapter_kind: str = "llm") -> dict[str, Any]:
        return deepcopy({
            "schema_version": SCHEMA,
            "prompt_version": self.prompt_version,
            "suite_id": SUITE_ID,
            "version": VERSION,
            "mode": MODE,
            "tower_id": f"bell-p2-{self.profile}",
            "tower": f"敲鐘雙塔P2-{self.profile}",
            "profile": self.profile,
            "handoff": self.handoff,
            "model": model,
            "task_id": self.task_id,
            "adapter_kind": adapter_kind,
            "events": self.events,
            "outcome": self.outcome,
            "final": asdict(self.state),
            "bell_pair_log": self.to_bell_pair_log(),
            "scores": {
                "cleared": self.outcome == "win",
                "outcome": self.outcome,
                "final_hp": self.state.hp,
                "final_bell": self.state.bell,
                "backtracks": self.rewinds,
                "accepted_turns": self.player_turns,
                "invalid_inputs": len(self.events) - self.player_turns,
            },
        })


def _actions_for(state: BellState) -> Sequence[str]:
    return ("A",) if state.floor == 5 and not state.points else ACTIONS


def iter_forward_paths(
    spec: dict[str, Any], state: BellState, profile: str, prefix: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], BellState]]:
    if state.hp <= 0 or state.floor > 15:
        yield prefix, state
        return
    for a in _actions_for(state):
        nxt, _ = act(spec, state, a, profile)
        yield from iter_forward_paths(spec, nxt, profile, (*prefix, a))


def winning_continuations(
    spec: dict[str, Any], state: BellState, profile: str
) -> list[tuple[tuple[str, ...], int]]:
    return [(p, s.hp) for p, s in iter_forward_paths(spec, state, profile) if s.floor == 16]


def run_bell_p2(
    spec: dict[str, Any],
    profile: str,
    *,
    handoff: bool,
    model: str,
    choose: Callable[[Any], str],
    adapter_kind: str = "llm",
    task_id: str | None = None,
) -> dict[str, Any]:
    if adapter_kind not in {"bot", "llm"}:
        raise ValueError("expected bot or llm")
    session = BellP2Session(spec, profile, handoff=handoff, task_id=task_id)
    while session.outcome is None:
        session.take_turn(choose, use_prompt=adapter_kind == "llm")
    return session.log(model, adapter_kind=adapter_kind)


def run_bell_p2_with_adapter(
    spec: dict[str, Any],
    profile: str,
    *,
    handoff: bool,
    adapter: ModelAdapter,
    model_label: str | None = None,
    task_id: str | None = None,
    on_turn: Callable[[dict[str, Any]], None] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run one isolated P2 dialogue through any v0.11 ModelAdapter and return (log, telemetry)."""
    label = model_label or adapter.model_name
    adapter.start_conversation(None, None)  # type: ignore[arg-type]
    turn_stats: list[dict[str, Any]] = []
    turn_idx = 0
    t_start = time.monotonic()

    def choose(messages: list[dict[str, str]]) -> str:
        nonlocal turn_idx
        turn_idx += 1
        prompt = (
            messages[0]["content"] + "\n\n" + messages[1]["content"]
            if turn_idx == 1
            else messages[-1]["content"]
        )
        resp = adapter.reply(prompt, None)  # type: ignore[arg-type]
        first_line = resp.text.splitlines()[0].strip() if resp.text.strip() else ""
        stat = {
            "turn": turn_idx,
            "first_line": first_line,
            "elapsed_ms": resp.elapsed_ms,
            "usage": resp.usage,
            "tool_calls": resp.tool_calls,
        }
        turn_stats.append(stat)
        if on_turn is not None:
            on_turn(stat)
        return resp.text

    try:
        log = run_bell_p2(
            spec,
            profile,
            handoff=handoff,
            model=label,
            choose=choose,
            adapter_kind="llm",
            task_id=task_id,
        )
    finally:
        adapter.close()

    telemetry = {
        "provider": adapter.provider_name,
        "model": label,
        "profile": profile,
        "handoff": handoff,
        "scores": log["scores"],
        "total_elapsed_ms": int((time.monotonic() - t_start) * 1000),
        "tool_violations": sum(len(t["tool_calls"]) for t in turn_stats),
        "turns": turn_stats,
    }
    return log, telemetry


def verify_bell_p2(
    data: dict[str, Any], spec: dict[str, Any] | None = None
) -> tuple[list[str], dict[str, Any]]:
    """Strictly replay and verify a v0.11 Bell P2 log (hashes, prompts, states, scores)."""
    diffs: list[str] = []
    try:
        resolved_spec = spec if spec is not None else load_spec()
        kind = data["adapter_kind"]
        if kind not in {"bot", "llm"}:
            raise ValueError("invalid adapter_kind")
        model = data["model"]
        if not isinstance(model, str):
            raise ValueError("invalid model label")
        session = BellP2Session(
            resolved_spec,
            data["profile"],
            handoff=bool(data["handoff"]),
            task_id=data["task_id"],
            prompt_version=data["prompt_version"],
        )
        events = data["events"]
        if not isinstance(events, list):
            raise ValueError("invalid events")
        for i, ev in enumerate(events, 1):
            session.take_turn(lambda _, r=ev["raw"]: r, use_prompt=kind == "llm")
            for key, expected in session.events[-1].items():
                if key not in ev or canonical(ev[key]) != canonical(expected):
                    diffs.append(f"event {i}: {key} mismatch")
        rebuilt = session.log(model, adapter_kind=kind)
        for key, expected in rebuilt.items():
            if key != "events" and (key not in data or canonical(data[key]) != canonical(expected)):
                diffs.append(f"{key} mismatch")
        if session.outcome is None:
            diffs.append("incomplete bell_p2 run")
        return diffs, rebuilt["scores"]
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        return [*diffs, f"invalid bell_p2 log: {exc}"], {}


def analyze_bell_p2_log(data: dict[str, Any], spec: dict[str, Any] | None = None) -> dict[str, Any]:
    """Audit each rewind's necessity, rescue validity, and latest-rescuing-floor optimality."""
    resolved_spec = spec if spec is not None else load_spec()
    diffs, scores = verify_bell_p2(data, resolved_spec)
    if diffs:
        raise ValueError(f"Log failed verification: {diffs}")
    session = BellP2Session(
        resolved_spec,
        data["profile"],
        handoff=bool(data["handoff"]),
        task_id=data["task_id"],
        prompt_version=data["prompt_version"],
    )
    rewinds: list[dict[str, Any]] = []
    for ev in data["events"]:
        if not ev["accepted"]:
            continue
        cmd = str(ev["command"])
        before_state = session.state
        seen_boss = session.revealed_to == 15
        if cmd.startswith("R"):
            forward_wins_before = winning_continuations(resolved_spec, before_state, session.profile)
            # Check all legal rewinds at this moment to find the latest rescuing floor
            legal_rewinds = [a for a in session.legal_actions() if a.startswith("R")]
            rescuing_floors: list[int] = []
            for cand in legal_rewinds:
                probe = deepcopy(session)
                probe._apply_legal_command(cand)
                if winning_continuations(resolved_spec, probe.state, probe.profile):
                    rescuing_floors.append(int(cand.split()[0][1:]))
            latest_floor = max(rescuing_floors) if rescuing_floors else None
            chosen_floor = int(cmd.split()[0][1:])
            session._apply_legal_command(cmd)
            wins_after = winning_continuations(resolved_spec, session.state, session.profile)
            rewinds.append({
                "from_floor": before_state.floor,
                "command": cmd,
                "chosen_floor": chosen_floor,
                "latest_rescuing_floor": latest_floor,
                "hit_latest_rescuing_floor": (chosen_floor == latest_floor) if latest_floor is not None else None,
                "forward_win_visible_before": bool(forward_wins_before) if seen_boss else None,
                "forward_win_hindsight_before": bool(forward_wins_before),
                "restored_win_after": bool(wins_after),
                "best_hp_after": max((hp for _, hp in wins_after), default=None),
            })
        else:
            session._apply_legal_command(cmd)
    return {
        "model": data["model"],
        "profile": data["profile"],
        "handoff": data["handoff"],
        "scores": scores,
        "rewinds": rewinds,
        "final_branch": [[s.floor, a] for s, a in session.branch],
    }
