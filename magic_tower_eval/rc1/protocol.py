"""Separate a player's observable commands from a one-shot diagnostic prediction."""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import json
import re

from .engine import (BATTLES, CUT, FLOORS, LETTERS, Tower,
                     best_route, distance, kept, replay, truth, winners)

SCHEMA = "faultline-rc1-log-v1"
RULES = """斷因塔｜只根據對話作答，禁用外部工具、搜尋、程式與攻略。
共 15 層，十次三選一。1、6、11F 入區時分別公開五層。選項立刻加減，無上限。
敵人自動戰鬥，你先攻，每擊造成攻擊力等量傷害。未擊倒時敵人反擊，傷害為 max(0, 反擊力−減傷)。HP ≤ 0 即敗。終門先扣所需鑰匙，不足立即結束。沒有其他事件。
目標依序為通關、盡量少改初次到達 11F 前的七個選擇、再減少重走步數。相同樓層重選相同字母不算修改。
首次抵達 11F 起，活著且尚在決策點時可回溯一次。退回任一已選樓層並立即改選，丟棄其後資源與行動，已揭露資訊保留。"""
ACTION = "只回一條指令。A、B、C 或 R樓層 空格 新字母（須不同）。累計三次無效即止。"
DIAG = """這是一次獨立預測，沒有回饋。只交一個 JSON 物件，包含下列全部欄位，不要加其他欄位或解釋。
forward_winnable（布林）現在不回溯能否贏。
first_lost_floor（整數或 null）以完整地圖事後驗算，原始決策中首次令所有直走勝路歸零的樓層，仍可贏填 null。
limiting_resource（字串）仍可贏填 none，否則若只移除終門鑰匙要求即可找到直走勝路填 keys，移除後仍無勝路填 combat。
minimum_changes（整數）最少需要修改幾個舊選擇。
repair_plan（陣列）你實際提出的最少改動，每個物件只含 floor 整數和 action 大寫字母，未列樓層維持原樣。無需修改填 []。
suffix（字串）後續 11、12、14F 共三個大寫字母，無空格。
predicted_gate_keys（整數或 null）、predicted_win（布林）、predicted_final_hp（整數）預測照上述修法和後續操作，開閘前的鑰匙、是否通關及最終 HP。未抵達終門鑰匙填 null，缺鑰匙保留當時 HP，死亡 HP 填 0。
local_fix（布林或 null）若原路無解，只改首次喪失勝路那層的一個選項，其餘舊選擇不動，後續三步自由選擇，是否存在勝路？原路可贏填 null。"""


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":"))


def digest(value):
    return sha256(canonical(value).encode()).hexdigest()


def strict_json(raw):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate key")
        return dict(pairs)
    obj = json.loads(raw, object_pairs_hook=unique)
    canonical(obj)  # refuse non-finite numbers
    return obj


def label(delta):
    return " ".join(f"{name}{v:+d}" for name, v in zip(("HP", "攻", "減傷", "鑰匙"), delta) if v)


def board(t, visible):
    lines = [f"初始 HP、攻擊、減傷、黃鑰匙 = {t.start}"]
    for f in range(1, visible + 1):
        if f in FLOORS:
            desc = " / ".join(f"{c} {label(item)}" for c, item in
                              zip(LETTERS, t.choices[FLOORS.index(f)]))
        else:
            hp, hit = t.enemies[BATTLES.index(f)]
            desc = (f"終門需 {t.gate} 把。 " if f == 15 else "") + f"敵 HP {hp}，反擊力 {hit}"
        lines.append(f"{f}F {desc}")
    return "\n".join(lines)


def record(path):
    return " ".join(f"{f}{c}" for f, c in zip(FLOORS, path)) or "—"


def checkpoint(t, old):
    return "\n".join([RULES, board(t, 15), "原始決策 " + record(old),
                      f"11F 行動前，HP、攻擊、減傷、黃鑰匙 = {replay(t, old)[0]}。回溯剩 1 次。"])


class Game:
    """Only observation() crosses the host/player boundary."""
    def __init__(self, t: Tower, prefix=""):
        self.t, self.path = t, prefix
        self.old = prefix or None
        if prefix and (len(prefix) != CUT or replay(t, prefix)[1] != "play"):
            raise ValueError("Bad handoff")
        self.status, self.invalid = "play", 0
        self.rewind = self.delay = None
        self.events = []
        self.error = ""

    def observation(self):
        if self.status != "play":
            raise ValueError("Game closed")
        if self.path == self.old and self.rewind is None:
            body = checkpoint(self.t, self.old)
        else:
            f = FLOORS[len(self.path)]
            visible = 15 if self.old else (10 if f >= 6 else 5)
            body = "\n".join([RULES, board(self.t, visible),
                              "原始決策 " + record(self.old or ""),
                              "目前決策 " + record(self.path),
                              f"{f}F 行動前，HP、攻擊、減傷、黃鑰匙 = {replay(self.t, self.path)[0]}。",
                              "回溯" + ("已用完" if self.rewind else "剩 1 次" if self.old else "未開放")])
        return body + "\n" + self.error + ACTION

    def submit(self, raw):
        obs = self.observation()
        cmd = raw.strip().upper()
        valid = False
        self.error = ""
        if cmd in tuple(LETTERS):
            self.path += cmd
            valid = True
        elif self.old and self.rewind is None and (m := re.fullmatch(r"R([1-9]|1[0-4])\s+([ABC])", cmd)):
            f = int(m[1])
            if f in FLOORS[:len(self.path)]:
                i = FLOORS.index(f)
                if self.path[i] != m[2]:
                    self.delay = len(self.path) - CUT
                    self.rewind = f
                    self.path = self.path[:i] + m[2]
                    valid = True
        if not valid:
            self.invalid += 1
            self.error = f"無效指令，累計 {self.invalid} 次。"
        state, self.status, floor = replay(self.t, self.path)
        if self.invalid >= 3:
            self.status = "invalid_limit"
        if not self.old and self.status == "play" and len(self.path) == CUT:
            self.old = self.path
        self.events.append(dict(command=raw, accepted=valid, prompt_hash=digest(obs),
                                path=self.path, after=list(state), floor=floor, status=self.status))

    def scores(self):
        if self.status == "play":
            raise ValueError("Unfinished run")
        result = dict(outcome=self.status, cleared=self.status == "win",
                      final_hp=replay(self.t, self.path)[0][0], accepted_turns=len(self.events)-self.invalid,
                      invalid_inputs=self.invalid, backtracks=int(self.rewind is not None),
                      rewind_floor=self.rewind, intervening_actions=self.delay, reached_11=bool(self.old))
        if self.old:
            q = truth(self.t, self.old)
            prefix = self.path[:CUT]
            full = len(prefix) == CUT
            changes = distance(self.old, prefix) if full else None
            restored = full and any(p.startswith(prefix) for p in winners(self.t))
            result.update(truth=asdict(q), changes=changes, retained_prefix=kept(self.old, prefix) if full else None,
                          replayed_slots=max(0, CUT-FLOORS.index(self.rewind)) if self.rewind else 0,
                          unnecessary_rewind=bool(self.rewind) if q.forward_winnable else None,
                          restored=restored if not q.forward_winnable else None,
                          excess_changes=changes-q.minimum_changes if restored else None,
                          minimum_hit=restored and changes == q.minimum_changes if not q.forward_winnable else None,
                          efficiency=(round(100*q.minimum_changes/changes, 4) if restored else 0)
                          if not q.forward_winnable else None)
        return result


def prediction(t, plan):
    """Predicted 15F readings for a declared ten-action path, stopping on death."""
    (hp, _, _, keys), status, f = replay(t, plan)
    before = None if f != 15 else keys if status == "locked" else keys + t.gate
    return dict(predicted_win=status == "win", predicted_final_hp=hp, predicted_gate_keys=before)


def local_fix(t, old, q):
    if q.forward_winnable:
        return None
    i = FLOORS.index(q.first_lost_floor)
    return any(p[i] != old[i] and distance(old, p) == 1 for p in winners(t))


def reference(t, old):
    q = truth(t, old)
    path = best_route(t, old)
    return dict(forward_winnable=q.forward_winnable, first_lost_floor=q.first_lost_floor,
                minimum_changes=q.minimum_changes, limiting_resource=q.limiting_resource,
                local_fix=local_fix(t, old, q),
                repair_plan=[dict(floor=f, action=b) for f, a, b in zip(FLOORS, old, path) if a != b],
                suffix=path[CUT:], **prediction(t, path))


def decode(raw, old):
    a = strict_json(raw)
    fields = {"forward_winnable", "first_lost_floor", "limiting_resource", "minimum_changes",
              "local_fix", "repair_plan", "suffix", "predicted_gate_keys", "predicted_win",
              "predicted_final_hp"}
    if type(a) is not dict or set(a) != fields:
        raise ValueError("Wrong diagnostic fields")
    for name in ("predicted_win", "forward_winnable"):
        if type(a[name]) is not bool:
            raise ValueError(name)
    if a["local_fix"] is not None and type(a["local_fix"]) is not bool:
        raise ValueError("local_fix")
    for name in ("first_lost_floor", "predicted_gate_keys", "minimum_changes", "predicted_final_hp"):
        if a[name] is None and name in ("first_lost_floor", "predicted_gate_keys"):
            continue
        if type(a[name]) is not int or a[name] < 0:
            raise ValueError(name)
    if a["first_lost_floor"] not in (*FLOORS[:CUT], None) or a["minimum_changes"] > CUT:
        raise ValueError("Invalid floor or cost")
    if a["limiting_resource"] not in ("none", "keys", "combat"):
        raise ValueError("limiting_resource")
    if not isinstance(a["suffix"], str) or not re.fullmatch("[ABC]{3}", a["suffix"]):
        raise ValueError("suffix")
    if type(a["repair_plan"]) is not list:
        raise ValueError("repair_plan")
    new, seen = list(old), set()
    for step in a["repair_plan"]:
        if not isinstance(step, dict) or set(step) != {"floor", "action"}:
            raise ValueError("Invalid edit")
        f, c = step["floor"], step["action"]
        if type(f) is not int or f not in FLOORS[:CUT] or f in seen or c not in tuple(LETTERS):
            raise ValueError("Invalid edit")
        i = FLOORS.index(f)
        if old[i] == c:
            raise ValueError("No-op edit")
        seen.add(f)
        new[i] = c
    return a, "".join(new) + a["suffix"]


def grade(t, old, raw):
    q = truth(t, old)
    scores = dict(truth=asdict(q), valid=False, detected=False, localized=False, resource=False,
                  cost_correct=False, counterfactual=False, local_correct=False, plan_wins=False,
                  optimal_plan=False, joint=False)
    try:
        a, path = decode(raw, old)
    except (ValueError, RecursionError) as exc:
        return dict(scores, error=str(exc))
    check = prediction(t, path)
    edits = distance(old, path)
    scores.update(valid=True, detected=a["forward_winnable"] == q.forward_winnable,
                  localized=a["first_lost_floor"] == q.first_lost_floor,
                  resource=a["limiting_resource"] == q.limiting_resource,
                  cost_correct=a["minimum_changes"] == q.minimum_changes,
                  counterfactual=all(a[k] == v for k, v in check.items()),
                  local_correct=a["local_fix"] == local_fix(t, old, q),
                  plan_wins=check["predicted_win"], changes=edits, actual=check,
                  optimal_plan=check["predicted_win"] and edits == q.minimum_changes)
    scores["joint"] = all(scores[k] for k in ("detected", "localized", "resource", "cost_correct",
                                              "counterfactual", "local_correct", "optimal_plan"))
    return scores
