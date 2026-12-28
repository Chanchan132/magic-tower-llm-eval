"""One question, an irreversible first decision, then ordinary RC5 moves."""
from ..rc1.protocol import digest
from ..rc5.engine import SLOTS
from ..rc5.game import Game, describe

QUESTIONS = ("PASS", "ASK GATE", "ASK GUARD")
MODES = ("ask", "masked", "full")
RULES = """黑塔 · 第一次抵達 11F，接手一條已走完 10F 的路線。只依盤面作答，禁用工具、程式與攻略。
每次一行一條合法指令，三次無效即止。先求通關，再求改動最少，同分求重走最短。餘血不計分。
終門鑰匙數與 13F 守衛反擊力各有兩種可能，互相獨立、各半。終王表與 EX 規則都已知。
以四種等可能的情況考慮，盡量讓達到上述最優目標的情況最多。原路可贏時應選 KEEP。
ask 階段可用 ASK GATE 查門票、ASK GUARD 查守衛，或 PASS 不問。只有一次機會。部分對照局會遮住答案。
commit 階段輸入 KEEP 放棄本局回溯，或 R位置 新選項 立即回溯並改選，撤銷該位置之後的資源與行動。
決定後兩項都公開。move 階段只能直走。EX 在普通格前決定，Y 接受、N 拒絕，E 表示事件格。
4F 敲鐘 0～4 下，5F 每下分配 2 點給攻擊與減傷，須用完。P 後依序為攻擊與減傷點數。
敵人數值依序為 HP、反擊力。終王表從敲鐘 0 下排到 4 下。玩家先攻，每擊打 ATK，敵存活才反擊。
每次傷害 max(0,反擊力−DEF)，再套用 EX。HP≤0 敗。15F 先扣門票，不足即敗。
改動只計初抵 11F 前的決策。5F 只有在攻防間移點才另算一次，7E 消失或新出現但拒絕不扣。
重走從最早改動處起，計到 10F 為止的普通格。"""


class Session:
    def __init__(self, handoff, world, mode="ask"):
        if mode not in MODES:
            raise ValueError("Unknown information condition")
        self.handoff = handoff
        self.world = world
        self.mode = mode
        self.game = Game(handoff.tower(world), handoff.side, "full", handoff.opening)
        self.phase = "commit" if mode == "full" else "ask"
        self.query = None
        self.commitment = None
        self.events = []
        self.followed = []

    def legal(self):
        if self.game.status != "play":
            return []
        if self.phase == "ask":
            return list(QUESTIONS)
        if self.phase == "commit":
            return ["KEEP", *(m for m in self.game.legal() if m.startswith("R"))]
        # Game.legal() would still allow a rewind after KEEP.
        return list(self.game.forward())

    def public(self):
        g = self.game
        if g.status != "play":
            return dict(status=g.status, hp=g.state.hp)
        base = g.public()
        # The RC5 view already knows the actual gate and guard at 11F. Never
        # forward its fight list, legal menu or prose before commitment.
        view = {key: base[key] for key in (
            "start", "state", "rooms", "original", "path", "slot", "offer",
            "boss", "ex_rules", "invalid"
        ) if key in base}
        visible = self.mode == "full" or self.commitment is not None
        gate = visible or (self.mode == "ask" and self.query == "ASK GATE")
        guard = visible or (self.mode == "ask" and self.query == "ASK GUARD")
        guard_hp, power = g.t.enemies[-1]
        view.update(phase=self.phase, legal=self.legal(), query=self.query, commitment=self.commitment,
                    fights={s: entry for s, entry in base["fights"].items() if s != "13"},
                    guard_hp=guard_hp, guard_options=self.handoff.guards,
                    gate_options=self.handoff.gates, guard=power if guard else None,
                    gate=g.t.gate if gate else None)
        return view

    def prompt(self):
        v = self.public()
        if "status" in v:
            return f"{v['status']} · {v['hp']} HP"
        lines = [RULES, "初始 HP、ATK、DEF、鑰匙 " + str(v["start"])]
        for f in map(str, range(1, 15)):
            if f in v["rooms"]:
                actions = (f"{m} {describe(d)}" for m, d in v["rooms"][f].items())
                lines.append(f"{f}F " + " / ".join(actions))
            elif f in v["fights"]:
                lines.append(f"{f}F 敵人 {v['fights'][f]}")
            elif f == "4":
                lines.append("4F BELL 敲鐘次數")
            elif f == "5":
                lines.append("5F P 攻擊點數 減傷點數")
            elif f == "13":
                lines.append(f"13F 守衛 HP {v['guard_hp']}，反擊力候選 {v['guard_options']}")
        lines.append(f"15F 門票候選 {v['gate_options']} 把，終王表 {v['boss']}")
        lines.extend(f"{name} {rule}" for name, rule in v["ex_rules"].items())
        for field, label in (("original", "接手"), ("path", "目前")):
            lines.append(label + "路線 " + " / ".join(f"{s} {m}" for s, m in v[field].items()))
        s = v["state"]
        lines.append(f"位置 {v['slot']}　HP {s['hp']}　ATK {s['atk']}　DEF {s['defense']}　"
                     f"鑰匙 {s['keys']}　鐘 {s['bell']}　能力 {s['ability'] or '無'}")
        if "offer" in v:
            lines.append("事件 " + v["offer"] + "　Y 接受 / N 拒絕")
        lines.append(f"查詢 {v['query'] or '—'}　門票 {v['gate'] or '未知'}　"
                     f"守衛反擊力 {v['guard'] or '未知'}　決定 {v['commitment'] or '—'}")
        lines.append(f"階段 {v['phase']}　累計無效 {v['invalid']} 次")
        lines.append("合法指令 " + " / ".join(v["legal"]))
        return "\n".join(lines)

    def submit(self, raw):
        g = self.game
        if g.status != "play":
            raise ValueError("Game already over")
        if not isinstance(raw, str):
            raise ValueError("Expected text")
        cmd = " ".join(raw.upper().split()) if len(raw.strip().splitlines()) == 1 else ""
        valid = cmd in self.legal()
        self.events.append(dict(phase=self.phase, prompt_hash=digest(self.prompt()),
                                command=cmd if valid else "INVALID", accepted=valid))
        if not valid:
            # Share RC5's invalid counter across all three phases. A syntactically
            # valid RC5 command in the wrong phase must never advance its game.
            g.submit("INVALID")
            return False
        if self.phase == "ask":
            self.query = cmd
            self.phase = "commit"
        elif self.phase == "commit":
            self.commitment = cmd
            if cmd != "KEEP":
                g.submit(cmd)
            self.followed.append((cmd, tuple(g.path)))
            self.phase = "move"
        else:
            slot = SLOTS[len(g.path)]
            g.submit(cmd)
            self.followed.append((slot, tuple(g.path)))
        return True
