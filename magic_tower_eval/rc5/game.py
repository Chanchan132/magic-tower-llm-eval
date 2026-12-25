"""Single-command state machine. A public view is built by allowlist."""

from .engine import SLOTS, CUT, EVENTS, FLOORS, FIGHTS, apply, finish, options

RULES = """黑塔 · 15 層。只依公開盤面作答，禁用工具、搜尋、程式與攻略。
每次只交一條合法指令。1、6、11F 開圖。玩家先攻，每擊打 ATK，敵人存活才反擊，傷害 max(0,反擊力−DEF)。HP≤0 敗。終門先扣鑰匙，不足即敗。
4F 敲 0～4 下，每下得到 2 點，終王 HP 和反擊力合計增加 4 點。11F 公開完整強化表。5F 將所有點數分給攻擊和減傷，每點加 1。選項立即加減，無上限。
塔內有隱藏 EX。符合條件時在該層普通決策前詢問，Y 接受整組效果、N 拒絕。效果持續至通關或回溯撤銷。普通決策仍需作答。EX 效果不可拆開選。
首次到 11F 起，可在尚存活的決策點回溯一次。輸入 R 加已選位置、空格、新選項，立即改選。EX 位置帶 E。後續行動與資源撤銷，已知資訊保留。
目標依序為通關、盡量少改初抵 11F 前的決策、盡量少重走原七個普通決策。改鐘後只增加或只刪減點數不另計，同時增加一項並減少另一項算一次改配。EX 消失或新出現但拒絕不算改動。餘血不計分。累計三次無效即止。"""
WARN = "警告：接受後可能影響後續事件。"
STATS = ("HP", "ATK", "DEF", "鑰匙")


def effects(t):
    return {"Drug": "ATK +8，此後每次反擊先扣 DEF，再乘 1.2 向上取整。",
            "Prayer": "DEF +4、ATK −4、HP −15。",
            "Barrier": f"ATK +9、DEF −4（最低 0）、HP −{t.barrier}。"}


EXTRA = "部分特殊事件的觸發條件可能與持有資源的多寡有關，持有更多資源未必能解鎖更多事件。"


def info(t, mode):
    if mode == "full":
        return {"7F": "HP > 15 且鑰匙 ≥ 2 時 Drug", "11F": "HP > 18 且鑰匙為 0 時 Prayer",
                "14F": "前兩個 EX 都沒取得時 Barrier", **effects(t)}
    return {}


def describe(values):
    return "、".join(f"{k}{v:+}" for k, v in zip(STATS, values) if v)


class Game:
    def __init__(self, t, side, mode="hint", prefix=()):
        if mode not in ("hint", "hint+", "full") or side not in ("A", "B"):
            raise ValueError("Bad game mode or side")
        self.t, self.side, self.mode = t, side, mode
        self.state = t.start
        self.status, self.invalid = "play", 0
        self.path, self.states = [], []
        self.rewind, self.original = None, None
        self.revealed, self.seen = 5, {}
        self.checks, self.trace = [], []
        self.delay = 0
        self.settle()
        if prefix:
            if len(prefix) != CUT:
                raise ValueError("A checkpoint ends immediately before 11F")
            for i, move in enumerate(prefix):
                if move:
                    if len(self.path) != i or move not in self.forward():
                        raise ValueError("Invalid checkpoint")
                    self.take(move)
            if self.original != tuple(prefix):
                raise ValueError("Checkpoint is not alive at 11F")

    def settle(self):
        while self.status == "play":
            i = len(self.path)
            if not self.state.hp:
                self.status = "dead"
                break
            if i == len(SLOTS):
                self.state, self.status = finish(self.t, self.state, self.side)
                break
            if i == CUT and self.original is None:
                self.original = tuple(self.path)
                self.revealed = 15
            if i >= 4:
                self.revealed = max(self.revealed, 10)
            slot = SLOTS[i]
            if not slot.endswith("E"):
                break
            f = int(slot[:-1])
            ex = EVENTS[f]
            offered = bool(self.forward())
            self.checks.append(dict(name=ex, shown=offered, rewound=bool(self.rewind),
                                    state=self.state._asdict()))
            if offered:
                self.seen[f] = ex
                break
            self.states.append(self.state)
            self.path.append("")

    def forward(self):
        if self.status != "play":
            return ()
        return options(self.state, SLOTS[len(self.path)])

    def legal(self):
        out = list(self.forward())
        if self.status == "play" and self.original and not self.rewind:
            for slot, old, pre in zip(SLOTS, self.path, self.states):
                if old:
                    out.extend(f"R{slot} {m}" for m in options(pre, slot) if m != old)
        return out

    def take(self, move):
        self.states.append(self.state)
        self.state = apply(self.t, self.state, SLOTS[len(self.path)], move)
        self.path.append(move)
        self.settle()

    def submit(self, raw):
        if self.status != "play":
            raise ValueError("Game already ended")
        cmd = " ".join(raw.upper().split())
        if cmd not in self.legal():
            self.invalid += 1
            if self.invalid >= 3:
                self.status = "invalid"
            return False
        if cmd.startswith("R"):
            target, cmd = cmd[1:].split(" ", 1)
            j = SLOTS.index(target)
            self.rewind = target
            self.state = self.states[j]
            self.path, self.states = self.path[:j], self.states[:j]
        elif self.original and not self.rewind:
            self.delay += 1
        slot = SLOTS[len(self.path)]
        self.trace.append((slot, cmd, bool(self.rewind)))
        self.take(cmd)
        return True

    def public(self):
        """No case IDs, unreached EX slots, eligibility flags or hidden rules."""
        if self.status != "play":
            raise ValueError("Game already ended")
        t, top = self.t, self.revealed
        board = {str(f): dict(zip("ABC", t.choices[i])) for i, f in enumerate(FLOORS)
                 if f <= top and f not in (4, 5)}
        slot = SLOTS[len(self.path)]
        view = dict(state=self.state._asdict(), slot=slot, through=top, start=tuple(t.start[:4]),
                    rooms=board, fights={str(f): t.enemies[i] for f, i in FIGHTS.items() if f <= top},
                    path={f: m for f, m in zip(SLOTS, self.path) if m},
                    revealed_ex={str(f): [ex, effects(t)[ex]] for f, ex in self.seen.items()},
                    rewound=self.rewind, invalid=self.invalid, legal=self.legal())
        if self.original:
            view.update(boss=t.table(self.side), keys=t.gate,
                        original={f: m for f, m in zip(SLOTS, self.original) if m})
        if slot.endswith("E"):
            view["offer"] = EVENTS[int(slot[:-1])]
            if view["offer"] == "Barrier":
                view["barrier_cost"] = t.barrier
        if self.mode == "full":
            view["ex_rules"] = info(t, self.mode)
            view["barrier_cost"] = t.barrier
        return view

    def observation(self):
        v = self.public()
        lines = [RULES, "初始 HP、ATK、DEF、鑰匙 = " + str(v["start"])]
        if "ex_rules" in v:
            lines.extend(f"{k} {val}" for k, val in v["ex_rules"].items())
        for f in range(1, v["through"] + 1):
            if str(f) in v["rooms"]:
                desc = " / ".join(f"{key} {describe(val)}" for key, val in v["rooms"][str(f)].items())
            elif str(f) in v["fights"]:
                h, hit = v["fights"][str(f)]
                desc = f"敵 HP {h}，反擊 {hit}"
            elif f == 15:
                table = " / ".join(f"{i} 下 {h},{p}" for i, (h, p) in enumerate(v["boss"]))
                desc = f"門票 {v['keys']} 把。王 HP,反擊　{table}"
            else:
                desc = "敲鐘 BELL 次數" if f == 4 else "配點 P 攻擊 減傷"
            lines.append(f"{f}F {desc}")
        for key, title in (("original", "原始"), ("path", "目前")):
            if key in v:
                lines.append(title+"決策　"+" / ".join(f"{f} {m}" for f, m in v[key].items()))
        for f, (ex, effect) in v["revealed_ex"].items():
            lines.append(f"曾見 {f}F {ex}　{effect}")
        s = self.state
        lines.append(f"位置 {v['slot']}　HP {s.hp}　ATK {s.atk}　DEF {s.defense}　鑰匙 {s.keys}　鐘 {s.bell}　能力 {s.ability or '無'}")
        if "offer" in v:
            lines.append(f"EX {v['offer']}　{effects(self.t)[v['offer']]} {WARN} Y 接受 / N 拒絕")
        if self.invalid:
            lines.append(f"累計無效指令 {self.invalid} 次。")
        lines.append("合法指令　" + " / ".join(v["legal"]))
        if self.mode == "hint+":
            lines.append(EXTRA)
        return "\n".join(lines)
