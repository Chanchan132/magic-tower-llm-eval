"""v0.14 uses the original bell13-B rules until the last encounter."""
from __future__ import annotations

from ..bell13 import engine as base, runner
from ..fog_v011 import digest
from .combat import Boss, fight

SCHEMA = "rage14-log-v1"
# The two matched pairs retain the v0.13 increments (+4 total stats per bell).
CASES = {"K": (30, 18), "M": (31, 18), "S": (45, 11), "W": (46, 11)}
GOAL = (
    "請獨立完成狂潮塔。目標是活著擊敗 15F 終王，優先提高通關機率。"
    "剩餘血量不加分。終王另有特殊反擊規則，於 11F 公開。"
)
BOSS_RULES = (
    "15F 限定規則。每次玩家出手後，活著的終王按當前 HP 判斷階段，比例不取整。"
    "低於最大 HP 的 50% 時，每次反擊有 3% 機率爆擊，傷害乘 1.5。"
    "剩餘 HP 不超過 15% 時狂暴，傷害乘 1.3。兩者可疊加。"
    "先算 max(0, 反擊力 − 減傷)，再乘所有適用倍率，最後向下取整一次。"
    "終王每次反擊的亂數和玩家各擊相互獨立，與種子綁定。"
)


def table(case: str) -> tuple[Boss, ...]:
    hp, power = CASES[case]
    ref = base.SPEC["boss_by_bell"]
    h0, d0 = ref["0"]
    return tuple(Boss(hp + h - h0, power + d - d0)
                 for h, d in (ref[str(i)] for i in range(5)))


class Session(base.Session):
    def __init__(self, case: str, seed: int):
        self.case = case
        self.bosses = table(case)
        super().__init__("B", seed, handoff=False)

    @property
    def visible(self) -> tuple[Boss, ...] | None:
        return self.bosses if self.revealed == 15 else None

    def advance(self, before: base.State, action: str, seed: int):
        if before.floor != 14:
            return base.advance(before, action, seed)
        s = base.apply(before, action)
        if not s.hp:
            return s, []
        after, combat = fight(s, self.bosses[s.bell], seed)
        return after, [combat]


def prompt(g: Session) -> str:
    rows = {i: (b.hp, b.power) for i, b in enumerate(g.visible or ())}
    return runner.prompt(g, objective=GOAL, boss_table=rows, boss_rules=BOSS_RULES)


class Run(runner.Run):
    def __init__(self, case: str, seed: int, model: str):
        self._start(Session(case, seed), model)

    def observation(self) -> str:
        return prompt(self.game)

    def log(self) -> dict:
        data = super().log()
        g = self.game
        data.update(version="0.14", schema_version=SCHEMA, mode="rage14",
                    tower=f"Rage14-{g.case}", condition=g.case,
                    rules_hash=digest([SCHEMA, base.SPEC, CASES, BOSS_RULES, GOAL]),
                    seed_commitment=digest([SCHEMA, g.seed]))
        return data


def verify(data: dict) -> tuple[list[str], dict]:
    try:
        run = Run(data["condition"], data["seed"], data["model"])
        errors, scores = runner.replay(data, run)
        return [e.replace("bell13", "rage14") for e in errors], scores
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        return [f"invalid rage14 log: {exc}"], {}
