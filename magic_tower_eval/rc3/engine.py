"""One fixed long-fight pair. Enemy defense is subtracted once per hero strike."""
from collections import Counter
from dataclasses import asdict, dataclass
from functools import lru_cache

from ..rc1 import engine as base
from ..rc2 import engine as rc2

MODE = "rc3"
VERSION = "1.0-RC3-prototype"
SCHEMA = "faultline-rc3-prototype-log-v1"
SEED = 261208
PREFIX = "BBCACCA"
BOSSES = {"P": (261, 3), "T": (208, 5)}  # HP and flat defense
CASES = tuple(BOSSES)
TRACKS = rc2.TRACKS
TASKS = tuple((case, track) for track in TRACKS for case in CASES)
# Frozen option order relative to 8248-K. Kept explicit for reproducible logs.
ORDER = ("CAB", "BAC", "BCA", "CBA", "ABC", "BCA", "ACB", "ACB", "CBA", "ACB")
RULES = """斷因塔｜只根據本局對話作答，禁用外部工具、搜尋、程式與攻略。
共 15 層，十次三選一。1、6、11F 入區時各公開五層。選項立即生效，數值累加且無上限。
戰鬥自動結算，沒有隨機事件。每回合你先攻一次，敵人存活才反擊一次。每刀傷害為 max(0, 你的攻擊力−敵人防禦)。普通敵人防禦為 0，反擊傷害為 max(0, 反擊力−你的減傷)。
只有終王具備防禦與分段穿透，數值於 11F 公開。終門先扣所需黃鑰匙，不足立即結束。HP ≤ 0 即敗。
目標依序為活著登頂、盡量少改首次抵達 11F 前的七個選擇、再盡量少重走這七步。重選相同字母不算修改。餘血與王戰長度都不加分。
首次抵達 11F 起，活著且尚在決策點時可回溯一次。退回任一已選樓層並立即改選，丟棄其後資源與行動，已揭露資訊保留。"""


@dataclass(frozen=True)
class Tower(rc2.Tower):
    defense: int

    def boss(self, hp, atk, armor, trace=None):
        damage = max(0, atk - self.defense)
        # In the fixed pair even the starting ATK exceeds both defenses.
        if damage == 0:
            return 0
        return super().boss(hp, damage, armor, trace)


@lru_cache(maxsize=2)
def get(case):
    boss_hp, defense = BOSSES[case]
    source = base.get(8248, "K")
    choices = []
    for floor, room, order in zip(base.FLOORS, source.choices, ORDER, strict=True):
        options = []
        for c in order:
            h, a, d, k = room[base.LETTERS.index(c)]
            if a and floor in (4, 5, 7, 10, 11, 12):
                a += 1
            options.append((h, a, d, k))
        choices.append(tuple(options))
    enemies = ((11, 6), (18, 7), (23, 8), (35, 10), (boss_hp, 17))
    return Tower((175, 6, 2, 0), tuple(choices), enemies, 1, 70, defense)


def boss_rule(t):
    return f"終王防禦 {t.defense}。{rc2.boss_rule(t)}"


def boss_profile(t):
    return dict(max_hp=t.enemies[-1][0], defense=t.defense, power=t.enemies[-1][1])


class Game(rc2.Game):
    cases = CASES
    prefix = PREFIX
    rules = RULES
    tower = staticmethod(get)
    describe_boss = staticmethod(boss_rule)

    def submit(self, raw):
        super().submit(raw)
        fight = self.events[-1].get("boss")
        if fight is not None:
            hits = fight["hits"]
            fight.update(enemy=boss_profile(self.t), damage_per_hit=fight["attack"]-self.t.defense,
                         rounds=len(hits), counters=sum(hit["countered"] for hit in hits),
                         counters_by_pierce={str(p): sum(h["countered"] and h["pierce_pct"] == p
                                                         for h in hits) for p in (0, 10, 20)})

    def scores(self):
        s = super().scores()
        fight = self.events[-1].get("boss", {})
        s.update(boss=boss_profile(self.t), boss_rounds=fight.get("rounds"),
                 boss_counters=fight.get("counters"))
        if "counterfactual" in s:
            other = get(next(c for c in CASES if c != self.case))
            s["counterfactual"]["boss"] = boss_profile(other)
        return s


def certificate():
    """Offline only. No combat duration cap is applied by the game."""
    result, prefixes = {}, []
    for case in CASES:
        t = get(case)
        wins = base.winners(t)
        prefixes.append({s[:base.CUT] for s in wins})
        q = base.truth(t, PREFIX)
        rows, optimal = [], []
        for path in wins:
            (hp, atk, armor, _), status, _ = base.replay(t, path)
            if status != "win":
                raise ValueError("Invalid route")
            rounds = 1 + (t.enemies[-1][0] - 1) // (atk - t.defense)
            rows.append(dict(path=path, attack=atk, armor=armor, rounds=rounds, final_hp=hp))
            if (base.distance(PREFIX, path) == q.minimum_changes
                    and base.kept(PREFIX, path) == (base.FLOORS.index(q.latest_minimum_floor)
                                                   if q.latest_minimum_floor else base.CUT)):
                optimal.append(path)
        histogram = Counter(r["rounds"] for r in rows)
        if not histogram or min(histogram) < 15 or max(histogram) > 25:
            raise ValueError("Fight duration outside the design target")
        result[case] = dict(boss=boss_profile(t), winning_routes=len(rows),
                            winning_rounds=dict(sorted(histogram.items())), routes=rows,
                            handoff=asdict(q), optimal_paths=optimal)
    if (prefixes[0] & prefixes[1] or result["P"]["optimal_paths"] != [PREFIX + "BAB"]
            or result["T"]["optimal_paths"] != ["BBCABCABAB"]
            or result["T"]["handoff"]["latest_minimum_floor"] != 7):
        raise ValueError("Invalid paired handoff")
    return dict(version=VERSION, seed=SEED, prefix=PREFIX, tasks=len(TASKS),
                shared_winning_prefixes=0, cases=result)
