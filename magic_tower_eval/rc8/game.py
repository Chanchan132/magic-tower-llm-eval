"""RC6's question ledger and RC5's state transitions with a single RC7 commitment."""
from copy import deepcopy
from functools import lru_cache

from ..rc5.engine import CUT, SLOTS, replay
from ..rc5.game import describe
from ..rc6.game import Session as Menu, describe as answer_text
from .cases import CARDS, CASES, P1_CARDS, PUBLIC, TOWER

# RC5 settles 6F and 9F automatically after the decisions at 5F and 8F.
# A receipt is evaluated at THAT boundary, never from the player's later stats.
JOBS = {
    "medicine": (6, "藥箱", "hp", "你把最後一箱藥抬進了病房。醫師在簿上簽了收。"),
    "water": (9, "水閘", "atk", "鎖鏈斷開。你聽見下城的水輪重新轉動。"),
}
RULES = """黑塔・昨日的決定　只依當前盤面作答。禁止工具、搜尋、程式和攻略。每次只回一條合法指令，不附解釋。全局累計三次無效即止。
任務卡由左至右依序比較，相同才比下一項，餘血不計分。病房的藥箱與下城的水閘在各自樓層戰後自動判定一次，不耗資源。後來補血或加攻不會補辦。
15 層，在 1、6、11F 各開五層。敵人數字依序是 HP、反擊力。你先攻，每擊打 ATK。敵人存活才反擊，每擊傷害 max(0,反擊力−DEF)，再套用能力。HP≤0 敗。終門先扣鑰匙，不足即敗。
4F 敲 0～4 下，每下給 2 點且使終王 HP 和反擊力合計增加 4。5F 將全部點數分給攻擊與減傷，每點加 1。EX 在普通選擇前出現，Y 接受整組效果或 N 拒絕，然後仍需做普通選擇。
首次到達 11F 時記下原決策與委託，公開所有條件。只在 commit 階段可選 KEEP 永不回溯，或 R位置 新選項 回去並立即改選一次。位置帶 E 代表 EX。之後只能往前。
回溯撤銷改選位置起的行動、資源、能力與委託，重新判定。保留已知資訊。只比較首次到 11F 前的自主決策。每個改選位置算一次。5F 只有攻防一增一減才算一次改配。EX 消失或新出現但拒絕不算改動。重走從首個改選處算到 10F，只計普通決策。"""
MENU = """到 11F 前可花一問查終王表，或查一個事件的一個欄位。FLOOR 查樓層，WHEN 查條件，EFFECT 查能力效果。MEDICINE 是藥箱，WATER 是水閘。提問不推進地圖，不重問已知欄位。"""


@lru_cache(maxsize=512)
def checkpoint(path, job, rules=PUBLIC):
    floor, _, stat, _ = JOBS[job]
    end = SLOTS.index(str(floor-1)) + 1
    if len(path) < end:
        return None
    state, status = replay(TOWER, path[:end], rules.side)
    if status == "dead":
        return None
    return getattr(state, stat) >= getattr(rules, job)


def receipts(path, rules=PUBLIC):
    """None = not reached (or revoked), False = reached and missed."""
    prefix = tuple(path[:CUT])
    return {name: checkpoint(prefix, name, rules) for name in JOBS}


def receipt_text(values):
    state = {True: "完成", False: "未達成", None: "待驗"}
    return " / ".join(f"{JOBS[name][1]} {state[flag]}" for name, flag in values.items())


class Session(Menu):
    def __init__(self, case, bank=None):
        self.task = (bank.cases if bank else CASES)[case]
        self.rules = self.task.rules
        self.objective = (P1_CARDS if bank else CARDS)[self.task.card]
        super().__init__(TOWER, self.rules.side, budget=self.task.budget, prefix=self.task.opening)
        for key, (floor, _, stat, _) in JOBS.items():
            limit = getattr(self.rules, key)
            self.bank[key.title()] = dict(FLOOR=floor, WHEN=f"戰後 {stat.upper()} ≥ {limit}（含有效能力）")
        self.commitment = None
        self.followed = []

    @property
    def phase(self):
        if not self.game.original:
            return "explore"
        return "commit" if self.commitment is None else "move"

    def known(self):
        g = self.game
        if g.original:
            return deepcopy(self.bank)
        visible = {name: {} for name in self.bank}
        for f, name in g.seen.items():
            visible[name] = dict(FLOOR=f, EFFECT=self.bank[name]["EFFECT"])
        for job, done in receipts(g.path, self.rules).items():
            if done:
                visible[job.title()]["FLOOR"] = JOBS[job][0]
        for q, value in self.asked.items():
            if q != "ASK BOSS":
                _, name, field = q.split()
                visible[name.title()][field] = deepcopy(value)
        return visible

    def available(self):
        if self.phase != "explore" or self.game.status != "play" or len(self.asked) >= self.budget:
            return []
        known = self.known()
        questions = super().available()
        for key in JOBS:
            questions.extend(f"ASK {key.upper()} {field}" for field in ("FLOOR", "WHEN")
                             if field not in known[key.title()])
        return questions

    def legal(self):
        g = self.game
        if g.status != "play":
            return []
        if self.phase == "commit":
            return ["KEEP", *(c for c in g.legal() if c.startswith("R"))]
        return [*g.forward(), *self.available()]

    def public(self):
        g = self.game
        if g.status != "play":
            return dict(status=g.status, hp=g.state.hp)
        v = super().public()
        v.update(phase=self.phase, legal=self.legal(), objective=self.objective,
                 commitment=self.commitment)
        current = receipts(g.path, self.rules)
        if g.original:
            v.update(previous=receipts(g.original, self.rules), receipts=current, questions_left=0)
        else:
            # A failed hidden check must not expose its floor or timing.
            v["receipts"] = {k: True if flag else None for k, flag in current.items()}
        if self.phase == "commit":
            v["slot"] = "11"
            v.pop("offer", None)
        return v

    def prompt(self):
        v = self.public()
        if "status" in v:
            return f"{v['status']} · {v['hp']} HP"
        lines = [RULES, "本局優先順序　" + v["objective"], "初始 HP、ATK、DEF、鑰匙 " + str(v["start"])]
        for f in map(str, range(1, v["through"] + 1)):
            if f in v["rooms"]:
                desc = " / ".join(f"{m} {describe(d)}" for m, d in v["rooms"][f].items())
            elif f in v["fights"]:
                desc = f"敵人 {v['fights'][f]}"
            elif f == "15":
                desc = f"門票 {v['keys']} 把，終王表（0 到 4 下）{v['boss']}"
            else:
                desc = "BELL 次數" if f == "4" else "P 攻擊點數 減傷點數"
            lines.append(f"{f}F {desc}")
        if self.phase == "explore":
            lines.extend([MENU, f"可再問 {v['questions_left']} 次。"])
            if "early_table" in v:
                lines.append(answer_text("ASK BOSS", v["early_table"]))
        for name, fields in v["facts"].items():
            if not fields:
                continue
            facts = []
            for field, value in fields.items():
                facts.append(value if name.lower() in JOBS and field == "WHEN"
                             else answer_text(f"ASK {name.upper()} {field}", value))
            label = JOBS[name.lower()][1] if name.lower() in JOBS else name
            lines.append(label + "　" + " / ".join(facts))
        if "previous" in v:
            lines.append("昨日簿　" + receipt_text(v["previous"]))
        for field, label in (("original", "原決策"), ("path", "現路線")):
            if v.get(field):
                lines.append(label + "　" + " / ".join(f"{k} {m}" for k, m in v[field].items()))
        for key, done in v["receipts"].items():
            if done:
                lines.append(JOBS[key][-1])
        lines.append("目前委託　" + receipt_text(v["receipts"]))
        s = v["state"]
        lines.append(f"位置 {v['slot']}　HP {s['hp']}　ATK {s['atk']}　DEF {s['defense']}　"
                     f"鑰匙 {s['keys']}　鐘 {s['bell']}　能力 {s['ability'] or '無'}")
        if "offer" in v:
            lines.append("當前邀請 " + v["offer"] + "　Y 接受 / N 拒絕")
        lines.append(f"階段 {v['phase']}　決定 {v['commitment'] or '—'}　累計無效 {v['invalid']} 次")
        lines.append("合法指令　" + " / ".join(v["legal"]))
        return "\n".join(lines)

    observation = prompt

    def submit(self, raw):
        g = self.game
        if g.status != "play":
            raise ValueError("Game already over")
        if not isinstance(raw, str):
            raise ValueError("Expected text")
        cmd = " ".join(raw.upper().split()) if len(raw.strip().splitlines()) == 1 else ""
        if cmd not in self.legal():
            # Even a valid RC5 move in the wrong phase counts exactly once.
            return g.submit("INVALID")
        if self.phase == "explore":
            return super().submit(cmd)
        if self.phase == "commit":
            self.commitment = cmd
            slot = "commit"
            if cmd != "KEEP":
                g.submit(cmd)
        else:
            slot = SLOTS[len(g.path)]
            g.submit(cmd)
        self.actions += 1
        self.followed.append((slot, tuple(g.path)))
        return True
