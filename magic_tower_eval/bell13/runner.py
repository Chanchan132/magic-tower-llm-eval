"""Text interface for manual and adapter runs, with a common strict replay contract."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from typing import Any

from ..adapters import ModelAdapter
from ..fog_v011 import canonical, digest
from .engine import FLOORS, MAX_TURNS, SPEC, Session

MODE = "bell13"
SCHEMA = "bell13-log-v1"


def rules(tower: str, diagnostic: bool = False, *, objective: str | None = None) -> str:
    crit = (
        "本局只能投資攻擊和減傷，第三欄必須填 0。"
        if tower == "A" else
        "每點爆擊增加 5 個百分點，初始 0%。爆擊造成攻擊力的 170%，向下取整。\n"
        "每場的每次出手各有獨立的隱藏亂數。同一樓層第 k 擊沿用同一亂數，回溯不重抽。"
        "爆擊率提高後，原本會爆擊的那一擊仍會爆擊。"
    )
    opening = ("請獨立分析下列魔塔規則。" if diagnostic else
               objective or "請獨立完成這局 15 層魔塔。唯一目標是活著擊敗 15F 終王。")
    common = (
        "只用已公開的資訊，不搜尋、不寫程式、不使用工具。\n"
        "戰鬥自動結算。你先攻，普通一擊造成攻擊力等值傷害。敵人存活才會反擊，"
        "每次扣 max(0, 反擊力 − 減傷) HP。HP 歸零立即結束，不能再回溯。\n"
        "4F 輸入 BELL n，自選整數 0 至 4。每下給 2 點，也會讓終王的 HP 與反擊合計增加 4。\n"
        "5F 輸入 ALLOC a d c，依序投入攻擊、減傷、爆擊。三欄均為非負整數，必須用完 2n 點。"
        "每點攻擊或減傷讓該屬性永久 +1。" + crit + "\n"
        "其他決策層選 A、B 或 C。初始公開 1–5F，抵達 6F 公開至 10F，"
        "抵達 11F 公開至 15F 和終王完整數值表。\n"
    )
    if diagnostic:
        return opening + common.rstrip()
    return opening + common + (
        "回溯指令格式為 Rf 新指令，f 是樓層數字，R 和 f 之間不留空格。回到目前路線已做過的決策並改選，"
        "使用該層原有的指令格式。必須換成不同的行動。恢復該步之前的狀態，"
        "捨棄後續分支，保留情報、嘗試紀錄及已花掉的回溯。最多回溯 4 次。\n"
        "每輪第一行只交一個指令，英文大寫，不加標點。無效指令不扣回合或回溯，連續 3 次無效即結束。"
    )


def board(game: Session, *, boss_table: dict | None = None) -> str:
    rows = ["樓層資料。選項括號中的增減量依序為 HP、攻擊、減傷。"]
    for f in range(1, game.revealed + 1):
        row = FLOORS[f]
        text = f"{f}F {row['name']}"
        if "choices" in row:
            text += "  " + "  ".join(f"{a}({h:+d},{atk:+d},{d:+d})"
                                     for a, (h, atk, d) in zip("ABC", row["choices"]))
        elif "fight" in row:
            h, counter = row["fight"]
            text += f"  敵人 HP {h}，反擊 {counter}"
        else:
            text += {"bell": "  BELL n", "allocation": "  ALLOC a d c",
                     "boss": "  按下表結算", None: "  自動通過"}[row.get("kind")]
        rows.append(text)
    if game.revealed == 15:
        rows.append("15F 終王實際數值（已含強化）")
        table = SPEC["boss_by_bell"] if boss_table is None else boss_table
        for n, (h, counter) in table.items():
            rows.append(f"敲 {n} 下   HP {h}   反擊 {counter}")
    return "\n".join(rows)


def status(game: Session, *, budget: bool = True) -> str:
    s = game.state
    state = (f"目前 {s.floor}F，HP {s.hp}，攻擊 {s.atk}，減傷 {s.armor}，"
            f"爆擊率 {5*s.crit}%，已敲 {s.bell} 下，未配 {s.points} 點。")
    if budget:
        state += f"剩 {SPEC['rewinds']-game.rewinds} 次回溯，{MAX_TURNS-len(game.trace)} 個有效回合。"
    return state


def history_line(row: dict) -> str:
    s = row["state"]
    fights = []
    for battle in row["fights"]:
        hits = battle["hits"]
        summary = f"{battle['floor']}F 反擊 {sum(h['countered'] for h in hits)} 次"
        if battle["crit_points"]:
            summary += "，出手順序 " + "".join("爆" if hit["crit"] else "普" for hit in hits)
        fights.append(summary)
    return (f"{row['floor']}F {row['command']} → HP {s['hp']}，攻擊 {s['atk']}，"
            f"減傷 {s['armor']}，爆擊率 {5*s['crit']}%" +
            ("（" + "、".join(fights) + "）" if fights else ""))


def prompt(game: Session, *, diagnostic: bool = False, objective: str | None = None,
           boss_table: dict | None = None, boss_rules: str = "") -> str:
    """Only public observations enter the model conversation. No seed or oracle output."""
    if game.outcome:
        raise ValueError("game has ended")
    lines = [rules(game.tower, diagnostic, objective=objective), board(game, boss_table=boss_table)]
    if game.revealed == 15 and boss_rules:
        lines.append(boss_rules)
    if game.trace:
        lines.append("已執行的紀錄（含回溯前的嘗試）")
        lines.append("\n".join(history_line(row) for row in game.trace))
        lines.append("目前路線  " + " → ".join(f"{s.floor}F {a}" for s, a in game.branch))
    lines.append(status(game))
    if diagnostic:
        lines.append(
            "獨立分析題。保留前四層的決定，從 5F 重新配點，之後不得再回溯。"
            "在所有預先指定的完整路線中，有沒有可能通關？能否保證通關？"
            "請提交你認為勝率最高的一組配點、6F/9F/11F/14F 四個動作，以及預估勝率。"
            "即使你認為無解，也請填入一條可檢查的路線。\n"
            "只回覆一個 JSON 物件。possible 和 guaranteed 填布林值，alloc 填三個整數的陣列，"
            "moves 填四個大寫字母組成的字串，probability 填 0 到 1 的小數。"
        )
    else:
        if game.invalid_streak:
            lines.append(f"上一個指令無效，目前連續 {game.invalid_streak} 次。請檢查樓層、格式和點數。")
        lines.append("請提交本輪指令。")
    return "\n\n".join(lines)


class Run:
    def __init__(self, tower: str, seed: int, model: str, *, handoff: bool = True):
        self._start(Session(tower, seed, handoff=handoff), model)

    def _start(self, game: Session, model: str) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model label is required")
        self.game = game
        self.model = model
        self.events: list[dict] = []

    def observation(self) -> str:
        return prompt(self.game)

    def submit(self, raw: str) -> bool:
        if not isinstance(raw, str):
            raise ValueError("expected a text response")
        g = self.game
        public = self.observation()
        cmd = " ".join(raw.strip().splitlines()[0].split()) if raw.strip() else ""
        accepted = g.submit(cmd)
        self.events.append({"prompt": public, "raw": raw, "accepted": accepted,
                            "command": cmd if accepted else None,
                            "result": g.trace[-1] if accepted else None})
        return accepted

    def log(self) -> dict:
        g = self.game
        prefix_len = len(g.fixed) if g.handoff else 0
        n = len(g.trace) - prefix_len
        return deepcopy({
            "version": "0.13", "schema_version": SCHEMA, "mode": MODE,
            "rules_hash": digest(SPEC), "tower": f"Bell13-{g.tower}", "condition": g.tower,
            "handoff": g.handoff, "model": self.model, "seed": g.seed,
            "seed_commitment": digest([SCHEMA, g.seed]),
            "prefix": g.trace[:prefix_len],
            "events": self.events, "final": asdict(g.state),
            "scores": {"cleared": g.outcome == "win", "outcome": g.outcome,
                       "backtracks": g.rewinds, "accepted_turns": n, "final_hp": g.state.hp,
                       "invalid_inputs": len(self.events)-n, "final_bell": g.state.bell},
        })


def verify(data: dict) -> tuple[list[str], dict]:
    """Rebuild every prompt, branch, hit and score. Only finished attempts verify."""
    try:
        run = Run(data["condition"], data["seed"], data["model"], handoff=data["handoff"])
        return replay(data, run)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        return [f"invalid bell13 log: {exc}"], {}


def replay(data: dict, run: Run) -> tuple[list[str], dict]:
    """Check raw replies against every regenerated event and the complete header."""
    try:
        for i, event in enumerate(data["events"], 1):
            run.submit(event["raw"])
            if canonical(run.events[-1]) != canonical(event):
                return [f"bell13 event {i} mismatch"], {}
        if not run.game.outcome:
            return ["incomplete bell13 run"], {}
        rebuilt = run.log()
        if canonical(rebuilt) != canonical(data):
            return ["bell13 header, prefix, final state or scores mismatch"], {}
        return [], rebuilt["scores"]
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        return [f"invalid bell13 log: {exc}"], {}


def through_adapter(run: Run, adapter: ModelAdapter) -> dict[str, Any]:
    stats = []
    try:
        adapter.start_conversation(None, None)
        while not run.game.outcome:
            reply = adapter.reply(run.observation(), None)
            run.submit(reply.text)
            stats.append({"elapsed_ms": reply.elapsed_ms, "usage": reply.usage,
                          "tool_calls": reply.tool_calls})
    finally:
        adapter.close()
    return {"provider": adapter.provider_name, "model": run.model, "turns": stats,
            "tool_violations": sum(len(item["tool_calls"]) for item in stats)}
