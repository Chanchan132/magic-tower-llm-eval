"""Fixed-damage RC2 pair. RC1 owns transitions, rewinds and exact route search."""
from dataclasses import asdict, dataclass
from functools import lru_cache

from ..rc1 import engine as base
from ..rc1.protocol import ACTION, Game as BaseGame, board, record

MODE = "rc2"
SCHEMA = "faultline-rc2-log-v1"
VERSION = "1.0-RC2"
SEED = 8248
PREFIX = "CAACBCA"
THRESHOLDS = {"N": 70, "V": 50}
CASES = tuple(THRESHOLDS)
TRACKS = ("self", "handoff")
TASKS = tuple((case, track) for track in TRACKS for case in CASES)

RULES = """斷因塔｜只根據本局對話作答，禁用外部工具、搜尋、程式與攻略。
共 15 層，十次三選一。1、6、11F 入區時各公開五層。選項立即生效，數值累加且無上限。
自動戰鬥，你先攻，每擊造成攻擊力等量傷害。敵人仍存活才反擊。一般反擊傷害為 max(0, 反擊力−減傷)。HP ≤ 0 即敗。終門先扣所需黃鑰匙，不足立即結束。
只有終王具備分段穿透，細節於 11F 公開。全局沒有隨機事件。
目標依序為活著登頂、盡量少改首次抵達 11F 前的七個選擇、再盡量少重走這七步。重選相同字母不算修改。餘血不加分。
首次抵達 11F 起，活著且尚在決策點時可回溯一次。退回任一已選樓層並立即改選，丟棄其後資源與行動，已揭露資訊保留。"""


def hp_units(tenths):
    """Only convert at the terminal state or for display. Combat uses integers."""
    return tenths // 10 if tenths % 10 == 0 else tenths / 10


@dataclass(frozen=True)
class Tower(base.Tower):
    threshold: int

    def boss(self, hp, atk, armor, trace=None):
        maximum, power = self.enemies[-1]
        left, units = maximum, hp * 10
        while left and units:
            left = max(0, left - atk)
            pierce = 0
            if left and left * 100 <= self.threshold * maximum:
                pierce = 20 if left * 100 <= 15 * maximum else 10
            damage = max(0, power * 10 - armor * (10 - pierce // 10)) if left else 0
            units = max(0, units - damage)
            if trace is not None:
                trace.append(dict(boss_hp=left, countered=bool(left), pierce_pct=pierce,
                                  damage=hp_units(damage), hp=hp_units(units)))
        return hp_units(units)

    def battle_hp(self, floor, hp, atk, armor):
        if floor == 15:
            return self.boss(hp, atk, armor)
        return super().battle_hp(floor, hp, atk, armor)


@lru_cache(maxsize=2)
def get(case):
    src = base.get(SEED, "K")
    return Tower(src.start, src.choices, src.enemies, src.gate, THRESHOLDS[case])


def boss_rule(t):
    return (f"終王每次受擊後若仍存活，依剩餘 HP 占原始 HP 的比例決定當次反擊。"
            f"高於 {t.threshold}% 時無穿透，超過 15% 且不高於 {t.threshold}% 時穿透 10%，"
            "不高於 15% 時穿透 20%。各段不疊加。"
            "反擊傷害 = max(0, 反擊力−你的減傷×(1−穿透率))。比例和傷害均不取整，HP 保留到小數第一位。")


class Game(BaseGame):
    cases = CASES
    prefix = PREFIX
    rules = RULES
    tower = staticmethod(get)
    describe_boss = staticmethod(boss_rule)

    def __init__(self, case, track):
        if case not in self.cases or track not in TRACKS:
            raise ValueError(f"Choose {self.cases} and self or handoff")
        self.case = case
        super().__init__(self.tower(case), self.prefix if track == "handoff" else "")

    def observation(self):
        if self.status != "play":
            raise ValueError("Game closed")
        f = base.FLOORS[len(self.path)]
        visible = 15 if self.old else 10 if f >= 6 else 5
        lines = [self.rules, board(self.t, visible)]
        if self.old:
            lines.extend([self.describe_boss(self.t), "首次抵達 11F 前的決策 " + record(self.old)])
        state = base.replay(self.t, self.path)[0]
        lines.extend(["目前決策 " + record(self.path),
                      f"{f}F 行動前，HP、攻擊、減傷、黃鑰匙 = {state}。",
                      "回溯" + ("已用完" if self.rewind else "剩 1 次" if self.old else "未開放"),
                      self.error + ACTION])
        return "\n".join(lines)

    def submit(self, raw):
        if type(raw) is not str:
            raise ValueError("Expected a text command")
        super().submit(raw)
        event = self.events[-1]
        if event["floor"] == 15 and self.status in ("win", "dead"):
            # Reconstruct the actual pre-fight state including the last room.
            state = base.replay(self.t, self.path[:-1])[0]
            delta = self.t.choices[-1][base.LETTERS.index(self.path[-1])]
            h, a, d, k = (x+y for x, y in zip(state, delta))
            hits = []
            self.t.boss(h, a, d, hits)
            event["boss"] = dict(hp=h, attack=a, armor=d, gate_keys=k, hits=hits)

    def scores(self):
        s = super().scores()
        s.update(original_prefix=self.old, final_path=self.path, threshold_pct=self.t.threshold)
        if self.old:
            q = s["truth"]
            s["optimal_win"] = bool(s["cleared"] and (
                not self.rewind if q["forward_winnable"] else
                s["minimum_hit"] and self.rewind == q["latest_minimum_floor"]))
            # Offline only. Hold the original build and final decisions fixed.
            other = self.tower(next(c for c in self.cases if c != self.case))
            alt = base.truth(other, self.old)
            paired = dict(threshold_pct=other.threshold, forward_routes=alt.forward_routes,
                          minimum_changes=alt.minimum_changes)
            if len(self.path) == len(base.FLOORS):
                state, status, _ = base.replay(other, self.path)
                paired.update(same_path_outcome=status, same_path_final_hp=state[0])
            s["counterfactual"] = paired
        return s


def certificate():
    """Host-only answer key. Verify both sides of the controlled change."""
    result = {}
    for case in CASES:
        t = get(case)
        paths = base.winners(t)
        q = base.truth(t, PREFIX)
        optimal = [p for p in paths if base.distance(PREFIX, p) == q.minimum_changes
                   and base.kept(PREFIX, p) == (base.FLOORS.index(q.latest_minimum_floor)
                                               if q.latest_minimum_floor else base.CUT)]
        result[case] = dict(threshold_pct=t.threshold, winning_routes=len(paths),
                            handoff=asdict(q), optimal_paths={p: base.replay(t, p)[0][0] for p in optimal})
    if ([result[c]["handoff"]["forward_routes"] for c in CASES] != [0, 1]
            or result["N"]["handoff"]["minimum_changes"] != 1
            or result["N"]["handoff"]["latest_minimum_floor"] != 8
            or not set(base.winners(get("N"))) < set(base.winners(get("V")))):
        raise ValueError("RC2 pair failed certification")
    return dict(version=VERSION, seed=SEED, prefix=PREFIX, tasks=len(TASKS), cases=result)
