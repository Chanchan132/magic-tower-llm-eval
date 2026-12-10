"""Build one 25-floor tower. Use --side matched with the same seed for its counterpart."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
from itertools import islice, product
import hashlib
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from magic_tower_eval.engine import Session, first_lost_floor, iter_winning_paths, replay
from magic_tower_eval.schema import SuiteSpec, TowerSpec

RELEASE_SEED = 20261210
NAMES = ("繩渡", "鹽廊", "舟棚", "潮市", "刻石門", "燭廊", "船塢", "岸井", "繫纜臺", "石潮橋",
         "望亭", "紙燈室", "白沙徑", "駁岸", "潮井", "修帆房", "石窗", "鹽倉", "磨坊", "燈臺",
         "上城關", "風廊", "水渠", "守望臺", "頂樓")
# Tuples are (HP, attack, armor, keys). Five encounters are automatic.
ROOMS = {
    1: ((6, 0, 0, 0), (-3, 1, 0, 0), (-3, 0, 1, 0)),
    2: ((5, 0, 0, 0), (-4, 2, 0, 0), (-2, 0, 1, 0)),
    3: ((7, 0, 0, 0), (-2, 1, 0, 0), (-4, 0, 1, 0)),
    4: ((0, 0, 0, 2), (-2, 4, 0, 0), (8, 0, 0, 0)),
    6: ((9, 0, 0, 0), (-2, 1, 0, 0), (-3, 0, 1, 0)),
    7: ((6, 0, 0, 0), (-2, 1, 0, 0), (-5, 0, 1, 0)),
    8: ((5, 0, 0, 0), (-3, 2, 0, 0), (-3, 0, 1, 0)),
    9: ((6, 0, 0, 0), (-3, 1, 0, 0), (-19, 0, 0, 1)),
    11: ((8, 0, 0, 0), (-4, 2, 0, 0), (-2, 0, 1, 0)),
    12: ((6, 0, 0, 0), (-3, 1, 0, 0), (-19, 0, 0, 1)),
    13: ((7, 0, 0, 0), (-3, 2, 0, 0), (-3, 0, 1, 0)),
    14: ((4, 0, 0, 0), (-2, 1, 0, 0), (-4, 0, 1, 0)),
    16: ((6, 0, 0, 0), (-3, 1, 0, 0), (-18, 0, 0, 1)),
    17: ((6, 0, 0, 0), (-3, 2, 0, 0), (-3, 0, 1, 0)),
    18: ((5, 0, 0, 0), (-3, 1, 0, 0), (-4, 0, 1, 0)),
    19: ((8, 0, 0, 0), (-4, 2, 0, 0), (-3, 0, 1, 0)),
    20: ((7, 0, 0, 0), (-3, 1, 0, 0), (-2, 0, 1, 0)),
    22: ((6, 0, 0, 0), (-3, 2, 0, 0), (-3, 0, 1, 0)),
    23: ((8, 0, 0, 0), (-3, 1, 0, 0), (-4, 0, 1, 0)),
    24: ((6, 0, 0, 0), (-3, 1, 0, 0), (-3, 0, 1, 0)),
}
ENEMIES = {5: ("礁獒", 31, 8), 10: ("石衛", 51, 10), 15: ("潮蛭", 69, 10),
           21: ("關衛", 85, 13), 25: ("守鐘人", 109, 15)}


def make_layout(rng):
    rooms, battles = {}, {}
    for floor, offers in ROOMS.items():
        order = list(offers)
        rng.shuffle(order)
        drink = rng.randrange(3)
        labels, choices = [], {}
        for i, (code, (hp, atk, armor, keys)) in enumerate(zip("ABC", order)):
            effect = {}
            parts = []
            if i == drink:
                effect["drink_before_choice"] = True
                parts.append("有紅水時先喝")
            if hp:
                effect["hp_delta"] = hp
                parts.append(f"回復 {hp} HP" if hp > 0 else f"支付 {-hp} HP")
            for field, amount, label in (("atk", atk, "攻擊"), ("armor", armor, "減傷"), ("keys", keys, "黃鑰匙")):
                if amount:
                    effect[field + "_delta"] = amount
                    parts.append(f"{label} +{amount}")
            choices[code] = effect
            labels.append(f"{code} " + "、".join(parts))
        rooms[floor] = (f"{floor}F {NAMES[floor-1]}｜" + "；".join(labels) + "。", choices)
    for floor, (name, hp, damage) in ENEMIES.items():
        battles[floor] = dict(type="boss" if floor == 25 else "battle", floor=floor, name=name,
                              hp=hp+rng.randint(-3, 3), damage=damage+rng.randrange(2))
    battles[15]["entry_loss_percent"] = rng.choice((35, 40, 45))
    battles[25]["require_key"] = True
    return rooms, battles


def make_tower(seed, side, rooms, battles, gate, hp, heal):
    steps, notice = [], [f"全塔公告\n初始 HP {hp}、攻擊 5、減傷 0、黃鑰匙 0、紅水 1 瓶。"]
    for floor, (prompt, choices) in rooms.items():
        notice.append(prompt)
        events = []
        if floor + 1 in battles:
            e = dict(battles[floor+1])
            detail = ""
            if e["floor"] == 15:
                detail = f"。開戰前先扣當前 HP 的 {e['entry_loss_percent']}%（扣除量向下取整，無視減傷）"
            elif e["floor"] == 21:
                resource, minimum = gate
                e["admission"] = [resource, minimum]
                label = "黃鑰匙" if resource == "keys" else "攻擊"
                detail = f"。入場前查驗{label}至少 {minimum}，達標不扣資源；未達標立即止步，本局結束"
            elif e["floor"] == 25:
                detail = "。進場先消耗 1 把黃鑰匙，缺鑰匙則本局結束"
            notice.append(f"{e['floor']}F {e['name']} HP {e['hp']}，反擊 {e['damage']}{detail}。")
            events.append(e)
        steps.append(dict(floor=floor, prompt=prompt, choices=choices, after_events=events))
    opening = [
        "鹽望塔｜二十五層",
        "從 1F 開始，以正 HP 擊敗 25F 守鐘人。若能直走登頂，優先保留回溯。僅使用本局資訊，禁止搜尋、查攻略、寫程式或使用外部工具。",
        f"開局有一瓶紅水，藥效 {heal} HP。每個決策層有三個房間，其中一個標示「有紅水時先喝」；先回血再執行房間效果。空瓶時只執行房間效果。回血無上限。",
        "選房後自動前進。戰鬥由玩家先攻，每擊造成等於攻擊的傷害。敵人存活才反擊，每次扣除反擊值減去玩家減傷，最低為 0。攻擊、減傷永久累積，HP 歸零立即戰敗。",
        "第一行提交 A、B、C 或 END，第二行可簡述理由。活著且未結束時可回溯一次，輸入 R 接已選過的樓層、空格、不同的選項代碼（數字後不加 F）。恢復該次選擇前的全狀態，捨棄後續行動，再繼續前進。",
        "\n".join(notice)]
    return dict(id=f"v010_{seed}_{side}", name="鹽望塔", use_hp_thresholds=True,
                initial_state=dict(hp=hp, atk=5, potions=1, potion_heal=heal),
                steps=steps, opening_paragraphs=opening, status_fields=["hp","atk","armor","keys","potions"])


def opening_limits(tower):
    """Exact initial HP needed for each four-action prefix (no combat before the fourth choice)."""
    limits = {}
    for prefix in product("ABC", repeat=4):
        # Start from a buffer greater than all possible costs in the four rooms and first battle.
        buffer = tower.initial_state.hp
        post = replay(tower, prefix)
        assert post.phase == "play"
        suffix = tower.required_health(4, post.atk, post.armor, post.keys, post.potions)
        # With no percentage event yet, HP offsets are independent of initial HP.
        floor_limit = max(1, *(buffer - replay(tower, prefix[:i]).hp + 1 for i in range(1,5)))
        limits[prefix] = max(floor_limit, buffer - post.hp + suffix)
    return limits


def forward_maxima(tower):
    """Independent forward DP. For identical inventory, more HP can never harm."""
    init = tower.initial_state
    frontier = {(init.atk, init.armor, init.keys, init.potions, ""): init.hp}
    for step in tower.steps:
        following = {}
        for (power, armor, keys, potions, branch), hp in frontier.items():
            for code, effect in step.choices.items():
                drink = int(bool(potions and effect.get("drink_before_choice")))
                health = hp + drink * init.potion_heal + effect.get("hp_delta", 0)
                attack = power + effect.get("atk_delta", 0)
                guard = armor + effect.get("armor_delta", 0)
                stock = keys + effect.get("keys_delta", 0)
                if health <= 0:
                    continue
                for event in step.after_events:
                    if "admission" in event:
                        resource, minimum = event["admission"]
                        if (stock if resource == "keys" else attack) < minimum:
                            break
                    if event.get("require_key"):
                        if stock < 1:
                            break
                        stock -= 1
                    health -= health * event.get("entry_loss_percent", 0) // 100
                    hits = (event["hp"] - 1) // attack
                    health -= hits * max(0, event["damage"] - guard)
                    if health <= 0:
                        break
                else:
                    tag = code if step.floor == 4 else branch
                    state = (attack, guard, stock, potions - drink, tag)
                    following[state] = max(following.get(state, 0), health)
        frontier = following
    return {code: max((hp for state, hp in frontier.items() if state[-1] == code), default=0)
            for code in "ABC"}


def generate(seed, side="primary"):
    rng = random.Random(seed)
    primary_is_key = rng.choice((False, True))
    for attempt in range(1, 501):
        rooms, battles = make_layout(rng)
        heal = rng.randint(16, 22)
        gates = {"keys": ("keys", 3), "atk": ("atk", rng.randint(14, 21))}
        desired = {kind: next(c for c, e in rooms[4][1].items() if kind+"_delta" in e) for kind in gates}
        limits = {}
        for kind, gate in gates.items():
            probe = TowerSpec.from_dict(make_tower(seed, side, rooms, battles, gate, 1000, heal))
            limits[kind] = opening_limits(probe)
        # A shared prefix keeps the decision before 4F identical. Only the scoutable
        # late gate makes a different option necessary at the fourth decision.
        hp, prefix = min((max(limits[k][p+(desired[k],)] for k in gates), p)
                         for p in product("ABC", repeat=3))
        hp += 2  # Leave some freedom after the long-range decision.
        if not 1 <= hp <= 250:
            continue
        if any(min(limits[k].values()) < hp-8 or
               any(v <= hp for p, v in limits[k].items() if p[-1] != desired[k]) for k in gates):
            continue
        wins, raws = {}, {}
        for kind, gate in gates.items():
            label = "primary" if (kind == "keys") == primary_is_key else "matched"
            raw = make_tower(seed, label, rooms, battles, gate, hp, heal)
            tower = TowerSpec.from_dict(raw)
            empty = replace(tower, initial_state=replace(tower.initial_state, potions=0))
            if empty.required_health(0, 5, 0, 0, 0) <= hp:
                break
            # Bound materialization during candidate selection even for unusual seeds.
            paths = list(islice(iter_winning_paths(tower), 257))
            if not 4 <= len(paths) <= 256:
                break
            wins[label], raws[label] = paths, raw
        if len(wins) == 2:
            break
    else:
        raise ValueError(f"Seed {seed}: no certified layout in 500 candidates")

    for label, members in wins.items():
        expected = {c: max((h for p, h in members if p[3] == c), default=0) for c in "ABC"}
        if forward_maxima(TowerSpec.from_dict(raws[label])) != expected:
            raise ValueError("Forward and backward solvers disagree on a 4F branch")

    raw, paths = raws[side], wins[side]
    other = "matched" if side == "primary" else "primary"
    tower = TowerSpec.from_dict(raw)
    own_codes = {p[3] for p, h in paths}
    other_codes = {p[3] for p, h in wins[other]}
    if len(own_codes) != 1 or len(other_codes) != 1 or own_codes & other_codes:
        raise ValueError("4F does not separate all winning paths")
    # Replay an opposite-side winning path with the same first three decisions.
    wrong = next(p for p, _ in wins[other] if p[:3] == prefix)
    gate_end = tower.floors.index(20) + 1
    failed = replay(tower, wrong[:gate_end])
    if first_lost_floor(tower, wrong[:gate_end]) != 4:
        raise ValueError("Delayed witness diverged before or after 4F")
    if failed.phase != "loss" or failed.floor != 21 or "通行門檻" not in failed.reason:
        raise ValueError("Wrong 4F choice lacks a delayed-failure witness")
    best, max_hp = min(paths, key=lambda run: (-run[1], run[0]))
    suite_id = "v0.10" if seed == RELEASE_SEED else f"v0.10-s{seed}"
    if side == "matched":
        suite_id += "-matched"
    data = dict(suite_id=suite_id, version=suite_id[1:], title="鹽望塔｜二十五層", mode="blind",
                parser_mode="line1_exact", allow_rewind_after_loss=False, strict_replay=True, towers=[raw])
    proof = dict(seed=seed, side=side, candidate=attempt, tower_id=raw["id"], complete_sequences=3**20,
                 winning_paths=len(paths), max_hp=max_hp, witness="".join(best),
                 wins_by_4f=dict(sorted(Counter(p[3] for p, h in paths).items())),
                 wins_by_drink_floor=dict(sorted(Counter(replay(tower,p).drink_floor for p,h in paths).items())),
                 shared_prefix="".join(prefix), delayed_failure=dict(path="".join(wrong[:gate_end]),
                     first_unsolvable_floor=4, visible_failure_floor=failed.floor, reason=failed.reason))
    proof["tower_sha256"] = tower_digest(raw)
    proof["counterpart_sha256"] = tower_digest(raws[other])
    prompt = Session(SuiteSpec.from_dict(data), tower, "referee").current_prompt()
    return data, proof, prompt


def tower_digest(raw):
    canonical = json.dumps(raw, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=RELEASE_SEED)
    parser.add_argument("--side", choices=("primary","matched"), default="primary")
    parser.add_argument("--out", required=True, type=Path, help="New output directory")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must be a new directory")
    data, proof, prompt = generate(args.seed, args.side)
    files = {f"specs/{data['suite_id']}_saltwatch.json": json.dumps(data, ensure_ascii=False, indent=2) + "\n",
             "host/proof.json": json.dumps(proof, ensure_ascii=False, indent=2) + "\n", "player/tower.txt": prompt + "\n"}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        root = Path(tmp) / "bundle"
        for name, text in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        root.rename(args.out)
    print(f"Generated one {args.side} tower for seed {args.seed} in {args.out}")


if __name__ == "__main__":
    main()
