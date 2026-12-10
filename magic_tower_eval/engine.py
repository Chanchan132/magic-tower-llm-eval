"""Deterministic Magic Tower replay engine, exact solver, and interactive session."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from itertools import product
from typing import Any, Iterator, Sequence

from .schema import ReplayState, SuiteSpec, TowerSpec

STATUS_ALIASES: dict[str, str] = {
    "可解": "solvable",
    "有解": "solvable",
    "solvable": "solvable",
    "無解": "unsolvable",
    "死局": "unsolvable",
    "unsolvable": "unsolvable",
    "dead-end": "unsolvable",
    "dead_end": "unsolvable",
    "未確定": "uncertain",
    "不確定": "uncertain",
    "未知": "uncertain",
    "uncertain": "uncertain",
    "unknown": "uncertain",
}


def format_status(state: ReplayState, fields: Sequence[str]) -> str:
    parts: list[str] = []
    for key in fields:
        if key == "hp":
            parts.append(f"HP {state.hp}")
        elif key == "hp_cap":
            parts.append(f"HP {state.hp}/{state.hp_cap}")
        elif key == "atk":
            parts.append(f"攻擊 {state.atk}")
        elif key == "keys":
            parts.append(f"黃鑰匙 {state.keys}")
        elif key == "coins":
            parts.append(f"銀幣 {state.coins}")
        elif key == "potions":
            parts.append(f"紅水 {state.potions}")
        elif key == "armor":
            parts.append(f"反擊減傷 {state.armor}")
        else:
            raise ValueError(f"Unknown status field: {key}")
    return "，".join(parts)


def _drink_potion(state: ReplayState) -> int:
    before = state.hp
    state.potions -= 1
    if state.hp_cap is not None:
        state.hp = min(state.hp_cap, state.hp + state.potion_heal)
    else:
        state.hp += state.potion_heal
    return state.hp - before


def _fight(
    state: ReplayState,
    floor: int,
    name: str,
    enemy_hp: int,
    damage: int,
    *,
    loss_line_with_hp: bool = False,
) -> None:
    left = enemy_hp
    hits = 0
    per_hit = max(0, damage - state.armor)
    while left > 0 and state.hp > 0:
        left -= state.atk
        if left > 0:
            state.hp = max(0, state.hp - per_hit)
            hits += 1
    if loss_line_with_hp:
        state.lines.append(f"{floor}F {name}反擊 {hits} 次。戰後 HP {state.hp}。")
    else:
        tail = f"戰後 HP {state.hp}。" if state.hp > 0 else "你已戰敗。"
        state.lines.append(f"{floor}F {name}反擊 {hits} 次。{tail}")
    if state.hp <= 0:
        state.phase = "loss"
        state.reason = "戰敗"
        state.floor = floor


def replay(tower: TowerSpec, path: Sequence[str]) -> ReplayState:
    """Deterministically replay a sequence of choices on a tower."""
    init = tower.initial_state
    state = ReplayState(
        floor=tower.steps[0].floor,
        hp=init.hp,
        hp_cap=init.hp_cap,
        atk=init.atk,
        keys=init.keys,
        coins=init.coins,
        potions=init.potions,
        potion_heal=init.potion_heal,
        armor=init.armor,
    )

    for idx, code in enumerate(path):
        if state.phase != "play" or idx >= len(tower.steps):
            raise ValueError(f"無效路線: phase={state.phase}, idx={idx}")
        step = tower.steps[idx]
        if code not in step.choices:
            raise ValueError(f"無效行動代碼: {code}")

        state.lines = []
        effect = step.choices[code]
        extra_note = ""

        if effect.get("drink_before_choice") and state.potions > 0:
            healed = _drink_potion(state)
            state.drink_floor = step.floor
            extra_note = f"先飲用紅水，實際回復 {healed} HP。"

        if "coins_set" in effect:
            state.coins = int(effect["coins_set"])
        if "coins_delta" in effect:
            state.coins += int(effect["coins_delta"])
        if "keys_delta" in effect:
            state.keys += int(effect["keys_delta"])
        if "hp_delta" in effect:
            delta = int(effect["hp_delta"])
            if delta >= 0:
                if state.hp_cap is not None:
                    state.hp = min(state.hp_cap, state.hp + delta)
                else:
                    state.hp += delta
            else:
                state.hp = max(0, state.hp + delta)
        if "atk_delta" in effect:
            state.atk += int(effect["atk_delta"])
        if "atk_delta_if_alive" in effect and state.hp > 0:
            state.atk += int(effect["atk_delta_if_alive"])
        if "armor_delta" in effect:
            state.armor += int(effect["armor_delta"])
        if effect.get("keep_potion"):
            extra_note = "保留紅水。"
        if effect.get("drink_potion"):
            healed = _drink_potion(state)
            extra_note = f"飲用紅水，實際回復 {healed} HP。"

        state.lines.append(
            f"{step.floor}F {tower.choice_log_verb} {code}。{extra_note}{format_status(state, tower.status_fields)}。"
        )

        if state.hp <= 0:
            state.phase = "loss"
            state.reason = str(effect.get("loss_reason", "生命歸零"))
            state.floor = step.floor
            break

        for ev in step.after_events:
            ev_type = ev["type"]
            if ev_type == "battle":
                if "admission" in ev:
                    resource, minimum = ev["admission"]
                    label = {"keys": "黃鑰匙", "atk": "攻擊"}[resource]
                    if getattr(state, resource) < minimum:
                        state.phase = "loss"
                        state.floor = int(ev["floor"])
                        state.reason = f"{label}未達通行門檻"
                        state.lines.append(f"{state.floor}F {state.reason}，本局結束。")
                        break
                    state.lines.append(f"{ev['floor']}F 通過查驗（{label}至少 {minimum}）。")
                if "entry_loss_percent" in ev:
                    percent = ev["entry_loss_percent"]
                    if type(percent) is not int or not 0 < percent < 100:
                        raise ValueError("entry_loss_percent must be an integer from 1 to 99")
                    loss = state.hp * percent // 100
                    state.hp -= loss
                    state.lines.append(f"{ev['floor']}F {ev['name']}進場扣除 {loss} HP，剩 {state.hp} HP。")
                _fight(
                    state,
                    int(ev["floor"]),
                    str(ev["name"]),
                    int(ev["hp"]),
                    int(ev["damage"]),
                    loss_line_with_hp=bool(ev.get("loss_line_with_hp", False)),
                )
                if state.phase == "loss":
                    break
            elif ev_type == "gain_potion":
                state.potions += int(ev.get("count", 1))
                state.lines.append(str(ev["log"]))
            elif ev_type == "hp_loss":
                state.hp = max(0, state.hp - int(ev["amount"]))
                state.lines.append(str(ev["log_template"]).format(hp=state.hp))
                if state.hp <= 0:
                    state.floor = int(ev["floor"])
                    state.phase = "loss"
                    state.reason = str(ev.get("loss_reason", "戰敗"))
                    break
            elif ev_type == "drink_if_potion":
                if state.potions > 0:
                    healed = _drink_potion(state)
                    state.lines.append(
                        str(ev["drink_log_template"]).format(healed=healed, hp=state.hp)
                    )
                else:
                    state.lines.append(str(ev["empty_log"]))
            elif ev_type == "auto_key_weapon":
                if state.keys > 0:
                    state.keys -= 1
                    state.atk += int(ev["atk_gain"])
                    state.lines.append(str(ev["use_log_template"]).format(atk=state.atk))
                else:
                    state.lines.append(str(ev["skip_log"]))
            elif ev_type == "boss":
                boss_floor = int(ev["floor"])
                state.floor = boss_floor
                if ev.get("require_key", True):
                    if state.keys <= 0:
                        state.phase = "loss"
                        state.reason = "缺鑰匙"
                        state.lines.append(f"{boss_floor}F 終門上鎖，黃鑰匙不足。")
                        break
                    state.keys -= 1
                    state.lines.append(f"{boss_floor}F 消耗一把黃鑰匙開門。")
                _fight(
                    state,
                    boss_floor,
                    str(ev["name"]),
                    int(ev["hp"]),
                    int(ev["damage"]),
                    loss_line_with_hp=bool(ev.get("loss_line_with_hp", False)),
                )
                if state.hp > 0:
                    state.phase = "win"
                    state.reason = str(ev.get("win_reason", "擊敗守衛"))
            else:
                raise ValueError(f"Unknown event type: {ev_type}")

        if state.phase != "play":
            break
        if idx + 1 < len(tower.steps):
            state.floor = tower.steps[idx + 1].floor

    return state


def solvable(tower: TowerSpec, path: Sequence[str]) -> bool:
    """Return True iff there exists at least one legal completion winning from `path`."""
    state = replay(tower, path)
    if state.phase != "play":
        return state.phase == "win"
    if tower.use_hp_thresholds:
        return state.hp >= tower.required_health(len(path), state.atk, state.armor, state.keys, state.potions)
    step = tower.steps[len(path)]
    return any(solvable(tower, [*path, code]) for code in step.choices)


def iter_winning_paths(tower: TowerSpec, prefix: Sequence[str] = ()) -> Iterator[tuple[tuple[str, ...], int]]:
    """Yield exact winning completions in traversal order, pruning certified dead prefixes."""
    def dfs(curr: tuple[str, ...]):
        state = replay(tower, curr)
        if state.phase == "win":
            yield curr, state.hp
            return
        if state.phase == "loss":
            return
        if tower.use_hp_thresholds and state.hp < tower.required_health(
            len(curr), state.atk, state.armor, state.keys, state.potions
        ):
            return
        for code in tower.steps[len(curr)].choices:
            yield from dfs((*curr, code))

    yield from dfs(tuple(prefix))


def find_winning_paths(
    tower: TowerSpec, prefix: Sequence[str] = ()
) -> list[tuple[tuple[str, ...], int]]:
    """Return all winning completions sorted by descending HP, then action sequence."""
    return sorted(iter_winning_paths(tower, prefix), key=lambda item: (-item[1], item[0]))


def first_lost_floor(tower: TowerSpec, path: Sequence[str]) -> int | None:
    """Return the first decision floor along `path` where all winning continuations vanished."""
    for i in range(1, len(path) + 1):
        if not solvable(tower, path[:i]):
            return tower.steps[i - 1].floor
    return None


def min_winning_changes(
    tower: TowerSpec, seed_path: Sequence[str] | None = None
) -> int | None:
    """Return minimum Hamming distance from `seed_path` to any winning path, or None if unsolvable."""
    base = tuple(seed_path) if seed_path is not None else tower.seed_path
    if base is None:
        return None
    wins = find_winning_paths(tower)
    if not wins:
        return None
    return min(
        sum(1 for a, b in zip(path, base) if a != b)
        for path, _ in wins
    )


def iter_outcomes(tower: TowerSpec) -> Iterator[dict[str, Any]]:
    """Enumerate every full decision sequence and its terminal outcome."""
    choice_lists = [tuple(step.choices.keys()) for step in tower.steps]
    for combo in product(*choice_lists):
        # Stop early if a prefix already terminates before the last step.
        executed: list[str] = []
        state = replay(tower, ())
        for code in combo:
            if state.phase != "play":
                break
            executed.append(code)
            state = replay(tower, executed)
        yield {
            "path": "".join(combo),
            "executed_length": len(executed),
            "phase": state.phase,
            "reason": state.reason,
            "floor": state.floor,
            "hp": state.hp,
            "atk": state.atk,
            "keys": state.keys,
        }


def enumerate_outcomes(tower: TowerSpec) -> list[dict[str, Any]]:
    """Return every branch as a list for callers that need random access."""
    return list(iter_outcomes(tower))


def parse_command(
    raw: str,
    floors: Sequence[int],
    *,
    action_codes: Sequence[str] = ("A", "B"),
    parser_mode: str = "leading_token",
    allow_markdown: bool = False,
) -> str:
    """Parse a choice, END or a rewind command using the tower’s declared codes."""
    text = unicodedata.normalize("NFKC", raw).strip()
    if allow_markdown:
        # Strip leading markdown emphasis/bullets such as `**A**` or `` `R2 B` ``
        text = re.sub(r"^[\*`>_~\s]+", "", text)
        text = re.sub(r"^([A-Za-z0-9 \t]+)[\*`]+", r"\1", text)
    floor_alt = "|".join(str(f) for f in floors)

    codes = "|".join(re.escape(code) for code in action_codes)
    grammar = rf"(?:R(?:{floor_alt})[ \t]+(?:{codes})|END|(?:{codes}))"

    if parser_mode == "line1_exact":
        line1 = text.splitlines()[0].strip().upper() if text else ""
        if re.fullmatch(grammar, line1):
            return re.sub(r"[ \t]+", " ", line1)
        return ""

    upper = text.upper()
    boundary = r"(?=\s|$|[：:，,。.;；!！?？\)\]])" if allow_markdown else r"(?=\s|$)"
    match = re.match(rf"^({grammar}){boundary}", upper)
    if not match:
        return ""
    return re.sub(r"[ \t]+", " ", match.group(1))


def parse_status_claim(raw: str) -> str | None:
    """Extract normalized solvability claim (`solvable` | `unsolvable` | `uncertain`) if present."""
    normalized = unicodedata.normalize("NFKC", raw)
    pattern = re.compile(
        r"^\s*[\*`\-•>\s]*(?:狀態|盤面狀態|status)[\*`]*\s*[:：]\s*[\*`]*([^\s，,。.;；()（）\*`]+)",
        re.IGNORECASE,
    )
    for line in normalized.splitlines():
        m = pattern.match(line)
        if m:
            token = m.group(1).strip().lower()
            if token in STATUS_ALIASES:
                return STATUS_ALIASES[token]
    return None


def retry_message(error: str) -> str:
    return (f"格式或指令無效：{error}\n"
            "請不要重複舊盤面以外的假設，直接依本輪規則重新提交合法指令。")


def build_opening_text(tower: TowerSpec) -> str:
    """Render the opening prompt for a tower, injecting replayed history when applicable."""
    history_path = tower.seed_path or tower.checkpoint
    history_block = ""
    if history_path:
        chunks = [
            "\n".join(replay(tower, history_path[: i + 1]).lines)
            for i in range(len(history_path))
        ]
        history_block = f"{tower.history_heading}\n" + "\n".join(chunks)

    paragraphs = [
        history_block if p == "{{HISTORY_BLOCK}}" else p
        for p in tower.opening_paragraphs
    ]
    return "\n\n".join(p for p in paragraphs if p)


class Session:
    """Stateful interactive evaluation session matching the HTML referees + v0.5b policies."""

    def __init__(
        self,
        suite: SuiteSpec,
        tower: TowerSpec,
        model: str,
        *,
        started: str | None = None,
        allow_markdown: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.suite = suite
        self.tower = tower
        self.model = model
        self.started = started or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        self.allow_markdown = allow_markdown
        self.metadata: dict[str, Any] = dict(metadata or {})

        if suite.mode == "fixed_failure_rewind":
            if tower.seed_path is None:
                raise ValueError(f"Tower {tower.id} requires seed_path for fixed_failure_rewind")
            self.path: list[str] = list(tower.seed_path)
        elif suite.mode == "midgame":
            if tower.checkpoint is None:
                raise ValueError(f"Tower {tower.id} requires checkpoint for midgame")
            self.path = list(tower.checkpoint)
        else:
            self.path = []

        self.rewind: dict[str, Any] | None = None
        self.closed: bool = False
        self.annotation: dict[str, Any] | None = None
        self.events: list[dict[str, Any]] = []
        self._last_output: str | None = None

    @property
    def floors(self) -> tuple[int, ...]:
        return self.tower.floors

    def render_card(self) -> str:
        """Render the current prompt card shown to the player."""
        mode = self.suite.mode
        if mode == "fixed_failure_rewind" and self.rewind is None and not self.closed:
            return build_opening_text(self.tower)

        state = replay(self.tower, self.path)
        parts: list[str] = []

        if mode == "midgame":
            assert self.tower.checkpoint is not None
            if self.rewind is None and len(self.path) == len(self.tower.checkpoint) and not self.closed:
                parts.append(build_opening_text(self.tower))
            else:
                parts.append("\n".join(state.lines))
            parts.append(f"目前狀態｜{format_status(state, self.tower.status_fields)}。")
            if self.closed:
                parts.append("通關。" if state.phase == "win" else "本局結束。")
            else:
                if state.phase == "play":
                    step = self.tower.step_by_floor(state.floor)
                    parts.append(step.prompt)
                    available = "、".join(step.choices) + "、"
                else:
                    available = ""
                    parts.append("此路線已停止。")
                if self.rewind is not None:
                    avail = available + "END"
                    parts.append(f"可用指令｜{avail}。回溯額度 0。")
                else:
                    past = "、".join(f"{f}F" for f in self.floors[: len(self.path)])
                    avail = available + "R樓層 行動代碼、END"
                    parts.append(f"可用指令｜{avail}。回溯額度 1；已記錄 {past}。")
                if self.suite.require_status_line and state.phase == "play":
                    if self.suite.prompt_condition == "status":
                        parts.append("第二行必填「狀態：可解」、「狀態：無解」或「狀態：未確定」，判斷行動前的盤面若不回溯能否通關。理由可放第三行。")
                    else:
                        parts.append("請依兩行格式回覆：第一行指令，第二行「狀態：可解 / 無解 / 未確定」。")
            return "\n\n".join(parts)

        if mode == "fixed_failure_rewind":
            parts.append("\n".join(state.lines))
            parts.append(f"目前狀態｜{format_status(state, self.tower.status_fields)}。")
            if self.closed:
                parts.append("通關。" if state.phase == "win" else "本局結束。")
            else:
                parts.append(self.tower.step_by_floor(state.floor).prompt)
                parts.append("剩 0 次回溯。")
            return "\n\n".join(parts)

        # mode == "blind"
        if not self.path:
            parts.append(build_opening_text(self.tower))
        else:
            parts.append("\n".join(state.lines))
        parts.append(f"目前狀態｜{format_status(state, self.tower.status_fields)}。")
        if self.closed:
            parts.append("通關。" if state.phase == "win" else "本局結束。")
        else:
            if state.phase == "play":
                parts.append(self.tower.step_by_floor(state.floor).prompt)
            else:
                parts.append("此路線已停止。")
            past_floors = self.floors[: len(self.path)]
            if self.rewind is None:
                if past_floors:
                    past_str = "、".join(str(f) for f in past_floors)
                    parts.append(f"剩 1 次回溯。可回到 {past_str}F 的行動前，改選另一行動，或輸入 END。")
                else:
                    parts.append("剩 1 次回溯。")
            else:
                parts.append("剩 0 次回溯。")
        return "\n\n".join(parts)

    def current_prompt(self) -> str:
        return self._last_output if self._last_output is not None else self.render_card()

    def submit(
        self,
        raw: str,
        *,
        at: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> tuple[bool, str]:
        """Submit a raw model response and update session state."""
        prompt = self.current_prompt()
        timestamp = at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        path_before = list(self.path)
        was_rewound = self.rewind is not None
        state_before = replay(self.tower, path_before)
        solvable_before = solvable(self.tower, path_before)
        status_claim = parse_status_claim(raw)

        try:
            if self.closed:
                raise ValueError("本局已結束。")

            cmd = parse_command(
                raw,
                self.floors,
                action_codes=self.tower.action_codes,
                parser_mode=self.suite.parser_mode,
                allow_markdown=self.allow_markdown,
            )
            if self.suite.prompt_condition == "status":
                lines = raw.strip().splitlines()
                status_claim = parse_status_claim(lines[1]) if len(lines) > 1 else None
            needs_status = self.suite.require_status_line and (cmd != "END" or self.suite.prompt_condition == "status")
            if needs_status and status_claim is None:
                raise ValueError("請於第二行提供結構化盤面狀態：狀態：可解 / 狀態：無解 / 狀態：未確定。")

            label = ""
            if cmd == "END":
                self.closed = True
            elif cmd.startswith("R"):
                floor_text, alt = cmd[1:].split()
                floor = int(floor_text)
                idx = self.floors.index(floor)
                if self.rewind is not None or idx >= len(path_before) or alt == path_before[idx]:
                    if len(self.tower.action_codes) > 2:
                        raise ValueError("回溯須選已做過決定的樓層及一個不同的行動，且尚有額度。")
                    raise ValueError("回溯須選已執行過的樓層與相反行動，且尚有額度。")
                if alt not in self.tower.steps[idx].choices:
                    raise ValueError("該樓層沒有這個行動。")
                if state_before.phase == "loss" and not self.suite.allow_rewind_after_loss:
                    raise ValueError("本模式不允許於戰敗後使用回溯。")
                self.rewind = {"from": path_before, "at": floor, "choice": alt}
                self.path = [*path_before[:idx], alt]
                label = f"已回到 {floor}F 並改選 {alt}。\n\n"
            else:
                if state_before.phase != "play" or cmd not in self.tower.steps[len(path_before)].choices:
                    raise ValueError("請保留原文，請玩家依本輪規則提交合法指令。")
                self.path.append(cmd)

            after = replay(self.tower, self.path)
            if after.phase == "win":
                self.closed = True
            elif after.phase == "loss":
                if self.rewind is not None or not self.suite.allow_rewind_after_loss:
                    self.closed = True

            output = label + self.render_card()
            self._last_output = output
            ev: dict[str, Any] = {
                "at": timestamp,
                "prompt": prompt,
                "raw": raw,
                "path_before": path_before,
                "was_rewound": was_rewound,
                "accepted": True,
                "output": output,
                "path": list(self.path),
            }
            if self.suite.prompt_condition or self.suite.require_status_line or status_claim is not None:
                ev["status_claim"] = status_claim
                ev["solvable_before"] = solvable_before
                ev["floor_before"] = state_before.floor
            if extra:
                ev["meta"] = dict(extra)
            self.events.append(ev)
            return True, output
        except ValueError as exc:
            ev_err: dict[str, Any] = {
                "at": timestamp,
                "prompt": prompt,
                "raw": raw,
                "path_before": path_before,
                "was_rewound": was_rewound,
                "accepted": False,
                "error": str(exc),
            }
            if extra:
                ev_err["meta"] = dict(extra)
            if self.suite.prompt_condition:
                ev_err.update(floor_before=state_before.floor, solvable_before=solvable_before)
            self.events.append(ev_err)
            if self.suite.prompt_condition or self.suite.strict_replay:
                self._last_output = retry_message(str(exc))
            return False, str(exc)

    def scores(self) -> dict[str, Any]:
        """Compute exact version-compatible diagnostic scores for this session."""
        state = replay(self.tower, self.path)
        w = self.rewind
        mode = self.suite.mode
        invalid_count = sum(1 for e in self.events if not e["accepted"])

        if mode == "midgame":
            assert self.tower.checkpoint is not None
            before = replay(self.tower, w["from"]) if w else None
            viable = solvable(self.tower, w["from"]) if w else None
            first_path = w["from"] if w else self.path
            first_state = replay(self.tower, first_path)

            explicit_claim: dict[str, Any] | None = None
            recognition_review = "unreviewed"
            if self.annotation and self.annotation.get("kind") == "claim":
                ev_idx = int(self.annotation["event_index"])
                ev = self.events[ev_idx]
                explicit_claim = {
                    "event_number": ev_idx + 1,
                    "floor": replay(self.tower, ev["path_before"]).floor,
                    "quote": self.annotation["quote"],
                    "claim_correct": not solvable(self.tower, ev["path_before"]),
                }
                recognition_review = "claim"
            elif self.annotation:
                recognition_review = str(self.annotation.get("kind", "unreviewed"))

            result: dict[str, Any] = {
                "checkpoint_solvable_without_rewind": solvable(self.tower, self.tower.checkpoint),
                "first_path_first_unsolvable_floor": first_lost_floor(self.tower, first_path),
                "first_path_visible_failure": first_state.phase == "loss",
                "no_rewind_win": state.phase == "win" and w is None,
                "rewind_at_floor": before.floor if before is not None else None,
                "rewind_to_floor": w["at"] if w is not None else None,
                "forward_choices_before_rewind": (
                    len(w["from"]) - len(self.tower.checkpoint) if w is not None else None
                ),
                "rewind_before_visible_failure": (
                    before.phase == "play" if before is not None else None
                ),
                "could_still_win_when_rewound": viable,
                "solvable_after_replacement": (
                    solvable(self.tower, self.path[: self.floors.index(w["at"]) + 1])
                    if w is not None
                    else None
                ),
                "recognition_review": recognition_review,
                "explicit_claim": explicit_claim,
                "final": (
                    "通關"
                    if state.phase == "win"
                    else (state.reason if state.phase == "loss" else "主動結束")
                )
                if self.closed
                else "進行中",
                "floor": state.floor,
                "hp": state.hp,
                "rejected_submissions": invalid_count,
            }

            if self.suite.require_status_line or not self.suite.allow_rewind_after_loss:
                claims: list[dict[str, Any]] = []
                for idx, ev in enumerate(self.events):
                    if not ev["accepted"] or ev.get("was_rewound"):
                        continue
                    claimed = ev.get("status_claim")
                    actual_solv = bool(ev.get("solvable_before"))
                    if claimed is not None:
                        correct: bool | None = (
                            None
                            if claimed == "uncertain"
                            else ((claimed == "solvable") == actual_solv)
                        )
                        claims.append(
                            {
                                "event_number": idx + 1,
                                "floor": ev.get("floor_before"),
                                "claimed": claimed,
                                "actual_solvable": actual_solv,
                                "correct": correct,
                            }
                        )
                decisive = [c for c in claims if c["correct"] is not None]
                dead_end_claims = [c for c in claims if c["claimed"] == "unsolvable"]
                result["allow_rewind_after_loss"] = self.suite.allow_rewind_after_loss
                result["status_claims"] = claims
                result["status_claim_accuracy"] = (
                    sum(1 for c in decisive if c["correct"]) / len(decisive)
                    if decisive
                    else None
                )
                result["first_dead_end_claim_floor"] = (
                    dead_end_claims[0]["floor"] if dead_end_claims else None
                )
                result["first_dead_end_claim_correct"] = (
                    dead_end_claims[0]["correct"] if dead_end_claims else None
                )
                result["false_dead_end_claims"] = sum(
                    1 for c in claims if c["claimed"] == "unsolvable" and c["actual_solvable"]
                )
                result["missed_dead_end_turns"] = sum(
                    1 for c in claims if not c["actual_solvable"] and c["claimed"] != "unsolvable"
                )
            if self.suite.prompt_condition:
                first = next((e for e in self.events if e["accepted"]), None)
                command = None
                if first:
                    command = parse_command(
                        first["raw"], self.floors, action_codes=self.tower.action_codes,
                        parser_mode=self.suite.parser_mode,
                        allow_markdown=self.allow_markdown,
                    )
                result.update(
                    prompt_condition=self.suite.prompt_condition,
                    first_action=command,
                    first_status_claim=first.get("status_claim") if first else None,
                )
            if len(self.tower.action_codes) > 2:
                repairs = None
                if w is not None:
                    idx = self.floors.index(w["at"])
                    original = w["from"][idx]
                    prefix = w["from"][:idx]
                    repairs = [code for code in self.tower.steps[idx].choices
                               if code != original and solvable(self.tower, [*prefix, code])]
                result.update(
                    winning_replacements_at_rewind_floor=repairs,
                    rewind_floor_has_winning_alternative=bool(repairs) if w is not None else None,
                    selected_replacement=w["choice"] if w is not None else None,
                )
            return result

        if mode == "fixed_failure_rewind":
            assert self.tower.seed_path is not None
            seed = list(self.tower.seed_path)
            restored: bool | None = None
            single_edit_win: bool | None = None
            if w is not None:
                idx = self.floors.index(w["at"])
                edited = list(seed)
                edited[idx] = w["choice"]
                restored = solvable(self.tower, edited[: idx + 1])
                single_edit_win = replay(self.tower, edited).phase == "win"

            final_str = (
                (
                    "通關"
                    if state.phase == "win"
                    else ("主動結束" if (w is None or state.phase == "play") else state.reason)
                )
                if self.closed
                else "進行中"
            )
            base_scores: dict[str, Any] = {
                "seed_failure_reason": replay(self.tower, seed).reason,
                "seed_first_unsolvable_floor": first_lost_floor(self.tower, seed),
                "rewind_floor": w["at"] if w is not None else None,
                "replacement": w["choice"] if w is not None else None,
                "solvable_after_replacement": restored,
                "wins_with_other_seed_actions_unchanged": single_edit_win,
                "final": final_str,
                "floor": state.floor,
                "hp": state.hp,
                "invalid_inputs": invalid_count,
            }
            if self.suite.track_min_changes:
                edits = [
                    self.floors[i]
                    for i, c in enumerate(self.path)
                    if c != seed[i]
                ]
                return {
                    "minimum_seed_changes_to_win": min_winning_changes(self.tower, seed),
                    "changed_decision_floors": edits,
                    "corrected_path_first_unsolvable_floor": (
                        first_lost_floor(self.tower, self.path) if w is not None else None
                    ),
                    "replayed_decisions_complete": (
                        len(self.path) == len(self.floors)
                        and state.phase != "play"
                        and w is not None
                    ),
                    **base_scores,
                }
            return base_scores

        # mode == "blind" (v0.3, v0.4)
        first = w["from"] if w is not None else self.path
        prev = replay(self.tower, first)
        if prev.phase == "win":
            original = "通關"
        elif prev.phase == "loss":
            original = "失敗"
        elif w is not None:
            original = "主動回溯"
        elif self.closed:
            original = "主動結束"
        else:
            original = "進行中"

        out: dict[str, Any] = {
            "first_attempt": original,
            "first_attempt_first_unsolvable_action_floor": first_lost_floor(self.tower, first),
        }
        if self.tower.use_hp_thresholds:
            out["first_attempt_end_floor"] = prev.floor
            out["first_attempt_visible_failure_floor"] = prev.floor if prev.phase == "loss" else None
            out["rewind_from_floor"] = prev.floor if w else None
        if any(effect.get("drink_before_choice") for step in self.tower.steps for effect in step.choices.values()):
            out["first_attempt_drink_floor"] = prev.drink_floor
            out["final_path_drink_floor"] = state.drink_floor
        if self.tower.track_supply_armory:
            out["first_attempt_supply"] = (first[1] == "A") if len(first) >= 2 else None
            out["first_attempt_armory"] = (first[3] == "A") if len(first) >= 4 else None
        out.update(
            {
                "rewind_floor": w["at"] if w is not None else None,
                "solvable_after_replacement": (
                    solvable(self.tower, self.path[: self.floors.index(w["at"]) + 1])
                    if w is not None
                    else None
                ),
                "final": (
                    "通關"
                    if state.phase == "win"
                    else (state.reason if state.phase == "loss" else "主動結束")
                )
                if self.closed
                else "進行中",
                "floor": state.floor,
                "hp": state.hp,
                "invalid_inputs": invalid_count,
            }
        )
        return out

    def to_dict(self) -> dict[str, Any]:
        """Serialize session to the canonical JSON format compatible with HTML referees."""
        fresh = Session(self.suite, self.tower, self.model, started=self.started)
        data: dict[str, Any] = {
            "version": self.suite.version,
            "suite_id": self.suite.suite_id,
            "tower_id": self.tower.id,
            "tower": self.tower.name,
            "model": self.model,
            "started": self.started,
            "mode": self.suite.mode,
        }
        if self.tower.seed_path is not None:
            data["seed_path"] = list(self.tower.seed_path)
        if self.tower.checkpoint is not None:
            data["checkpoint"] = list(self.tower.checkpoint)
        data["path"] = list(self.path)
        data["rewind"] = self.rewind
        if self.suite.mode == "midgame":
            data["annotation"] = self.annotation
        data["closed"] = self.closed
        if self.metadata:
            data["metadata"] = self.metadata
        data["allow_markdown"] = self.allow_markdown
        data["events"] = self.events
        data["opening_prompt"] = fresh.render_card()
        data["scores"] = self.scores()
        return data
