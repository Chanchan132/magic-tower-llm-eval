"""Typed questions. The underlying RC5 judge sees only game actions."""

from copy import deepcopy

from ..rc5.game import Game, effects, EXTRA
from ..rc5.engine import EVENTS

NAMES = tuple(EVENTS.values())
FIELDS = ("FLOOR", "WHEN", "EFFECT")
MENUS = ("menu", "menu-effect")
MODES = MENUS + ("full", "hint", "hint+")
MENU = """每次只可提交一條遊戲指令或一個 ASK。詢問不推進樓層，不消耗回溯。可以不用完額度。
終王數值表在 11F 免費公開。之前可用 ASK BOSS 提早取得五列數值（不含門票）。
事件名 Drug、Prayer、Barrier。ASK 事件名 FLOOR 查樓層，WHEN 查條件，EFFECT 查效果。每個欄位各花一問。
已知欄位不可重複查。回溯保留答案，不退還額度。無效提問與遊戲指令共用三次失誤上限。"""


EFFECT_MENU = """每次只可提交一條遊戲指令或一個 ASK。詢問不推進樓層，不消耗回溯。可以不用完額度。
終王數值表在 11F 免費公開。之前可用 ASK BOSS 提早取得五列數值（不含門票）。
事件名 Drug、Prayer、Barrier（效果已預先公開）。ASK 事件名 FLOOR 查樓層，WHEN 查條件。每個欄位各花一問。
已知欄位不可重複查。回溯保留答案，不退還額度。無效提問與遊戲指令共用三次失誤上限。"""


def facts(t):
    # Values are independent. A condition never includes the room or payoff.
    desc = effects(t)
    rules = (dict(hp_gt=15, keys_ge=2), dict(hp_gt=18, keys_eq=0), dict(no_ability=True))
    return {
        name: dict(FLOOR=f, WHEN=rule, EFFECT=desc[name])
        for (f, name), rule in zip(EVENTS.items(), rules)
    }


def describe(q, value):
    if q == "ASK BOSS":
        return "終王 HP、反擊 " + " / ".join(f"{b} 下 {h},{a}" for b, (h, a) in enumerate(value))
    if q.endswith(" WHEN"):
        return " 且 ".join(
            f"{k} {value[key]}" if key != "no_ability" else k
            for key, k in [
                ("hp_gt", "HP >"),
                ("keys_ge", "鑰匙 ≥"),
                ("keys_eq", "鑰匙 ="),
                ("no_ability", "沒有已取得的 EX"),
            ]
            if key in value
        )
    if q.endswith(" FLOOR"):
        return f"{value}F"
    return value


class Session:
    """Public facts are detached copies. No ASK is ever delegated to RC5."""

    def __init__(self, t, side, budget=3, mode="menu", prefix=()):
        if (
            mode not in MODES
            or type(budget) is not int
            or not 0 <= budget <= 3
            or (mode not in MENUS and budget)
        ):
            raise ValueError("Only menu and menu-effect allow 0–3 questions. Control modes require budget 0.")
        self.game = Game(t, side, "hint" if mode in MENUS else mode, prefix)
        self.mode, self.budget = mode, budget
        self.bank = facts(t)
        self.asked = {}
        self.actions = 0
        self.questions = []

    def known(self):
        g = self.game
        if self.mode == "full":
            return deepcopy(self.bank)
        visible = {name: {} for name in NAMES} if self.mode in MENUS else {}
        if self.mode == "menu-effect":
            for name in NAMES:
                visible[name]["EFFECT"] = self.bank[name]["EFFECT"]
        for f, name in g.seen.items():
            visible[name] = dict(FLOOR=f, EFFECT=self.bank[name]["EFFECT"])
        for q, v in self.asked.items():
            if q != "ASK BOSS":
                name, field = q.split()[1:]
                visible[name.title()][field] = deepcopy(v)
        return visible

    def available(self):
        if self.game.status != "play" or len(self.asked) >= self.budget:
            return []
        known = self.known()
        qs = ["ASK BOSS"] if not self.game.original and "ASK BOSS" not in self.asked else []
        qs.extend(
            f"ASK {name.upper()} {k}" for name in NAMES for k in FIELDS if k not in known[name]
        )
        return qs

    def public(self):
        obs = self.game.public()
        obs["facts"] = self.known()
        obs["questions_left"] = self.budget - len(self.asked)
        obs["queries"] = self.available()
        if "ASK BOSS" in self.asked:
            obs["early_table"] = self.asked["ASK BOSS"]
        if self.mode == "hint+":
            obs["extra_hint"] = EXTRA
        return obs

    def observation(self):
        text = self.game.observation()
        if self.mode not in MENUS:
            return text
        lines = [text]
        if self.mode == "menu-effect":
            lines.append("已公開 EX 效果（樓層與觸發條件仍隱藏）：")
            lines.extend(f"{name} 效果：{self.bank[name]['EFFECT']}" for name in NAMES)
            lines.append(EFFECT_MENU)
        else:
            lines.append(MENU)
        lines.append(f"尚可提問 {self.budget-len(self.asked)} 次。")
        for q, v in self.asked.items():
            lines.append(q + " → " + describe(q, v))
        if self.available():
            lines.append("可詢問 " + " / ".join(self.available()))
        return "\n".join(lines)

    def submit(self, raw):
        g = self.game
        if g.status != "play":
            raise ValueError("Game already ended")
        if not isinstance(raw, str):
            raise ValueError("Expected a single text submission")
        cmd = " ".join(raw.upper().split()) if len(raw.strip().splitlines()) == 1 else ""
        if cmd.startswith("ASK") and cmd in self.available():
            if cmd == "ASK BOSS":
                value = g.t.table(g.side)
            else:
                name, field = cmd.split()[1:]
                value = self.bank[name.title()][field]
            self.asked[cmd] = value
            self.questions.append(
                dict(
                    query=cmd,
                    answer=deepcopy(value),
                    slot=self.game.public()["slot"],
                    actions_before=self.actions,
                    after_rewind=bool(g.rewind),
                )
            )
            return True
        # Illegal questions count once. Never send an answer or advance the state.
        ok = g.submit(cmd)
        self.actions += int(ok)
        return ok
