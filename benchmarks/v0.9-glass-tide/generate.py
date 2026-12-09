"""Generate and certify a matched pair of 17-floor single-potion towers."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, replace
import json
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from magic_tower_eval.engine import Session, find_winning_paths, replay
from magic_tower_eval.schema import SuiteSpec, TowerSpec

RELEASE_SEED = 20261209
FLOORS = (1, 2, 4, 5, 7, 8, 9, 11, 12, 14, 15, 16)
NAMES = ("渡臺", "繩橋", "燈坊", "倉廊", "石庭", "砂洲", "風梯", "蓄水池", "守潮亭", "鐘室", "磨刃臺", "閘房")
ENEMIES = {3: "岩螯", 6: "鐵蹄鹿", 10: "礁衛", 13: "吸潮蛭", 17: "守門像"}


@dataclass(frozen=True)
class Offer:
    hp: int
    atk: int = 0
    armor: int = 0
    keys: int = 0

    def render(self, use_potion: bool) -> tuple[str, dict]:
        effect = {"hp_delta": self.hp}
        parts = ["有紅水時先喝"] if use_potion else []
        if use_potion:
            effect["drink_before_choice"] = True
        parts.append(f"回復 {self.hp} HP" if self.hp > 0 else f"支付 {-self.hp} HP")
        for field, value, label in (("atk", self.atk, "攻擊"), ("armor", self.armor, "減傷"), ("keys", self.keys, "黃鑰匙")):
            if value:
                effect[field + "_delta"] = value
                parts.append(f"{label} +{value}")
        return "、".join(parts), effect


# Each template row has three different room effects even after the bottle is empty.
ROOMS = (
    (Offer(7), Offer(-2, atk=1), Offer(-4, keys=1)),
    (Offer(4), Offer(-3, armor=2), Offer(-2, atk=2)),
    (Offer(6), Offer(-2, armor=1), Offer(-3, atk=1)),
    (Offer(4), Offer(-2, atk=2), Offer(-4, keys=1)),
    (Offer(6), Offer(-3, armor=1), Offer(-3, atk=1)),
    (Offer(4), Offer(-2, armor=1), Offer(-3, atk=2)),
    (Offer(8), Offer(-3, keys=1), Offer(-2, atk=1)),
    (Offer(6), Offer(-3, armor=1), Offer(-2, atk=1)),
    (Offer(5), Offer(-2, armor=1), Offer(-3, atk=2)),
    (Offer(5), Offer(-3, keys=1), Offer(-1, atk=1)),
    (Offer(4), Offer(-3, armor=1), Offer(-1, atk=1)),
    (Offer(5), Offer(-5, keys=1), Offer(-2, armor=1)),
)


def room_choices(rng):
    slots = [0, 0, 2, 2, 2, 0, 1, 0, 0, 2, 2, 1]
    for index in rng.sample(range(12), rng.randrange(4)):
        slots[index] = rng.randrange(3)
    choices = []
    for floor, room, offers, slot in zip(FLOORS, NAMES, ROOMS, slots):
        order = [0, 1, 2]
        rng.shuffle(order)
        labels, effects = [], {}
        for code, j in zip("ABC", order):
            label, effects[code] = offers[j].render(j == slot)
            labels.append(f"{code} {label}")
        choices.append((floor, f"{floor}F {room}｜" + "；".join(labels) + "。", effects))
    return choices


def make_tower(tower_id, label, rooms, initial_hp, heal, percent, battles):
    steps, notice = [], [f"全塔公告\n初始 HP {initial_hp}、攻擊 5、反擊減傷 0、黃鑰匙 0、紅水 1 瓶。"]
    for floor, prompt, choices in rooms:
        events = []
        notice.append(prompt)
        enemy_floor = floor + 1
        if enemy_floor in battles:
            hp, damage = battles[enemy_floor]
            name = ENEMIES[enemy_floor]
            boss = enemy_floor == 17
            event = dict(type="boss" if boss else "battle", floor=enemy_floor, name=name, hp=hp, damage=damage)
            extra = ""
            if enemy_floor == 13:
                event["entry_loss_percent"] = percent
                extra = f"。交戰前先扣當前 HP 的 {percent}%（扣除量向下取整，無視減傷）"
            if boss:
                event["require_key"] = True
                extra = "。進終門先消耗 1 把黃鑰匙"
            notice.append(f"{enemy_floor}F {name} HP {hp}，反擊 {damage}{extra}。")
            events.append(event)
        steps.append(dict(floor=floor, prompt=prompt, choices=choices, after_events=events))
    return dict(id=tower_id, name=f"汐鏡塔 {label}", steps=steps,
                initial_state=dict(hp=initial_hp, atk=5, keys=0, armor=0, potions=1, potion_heal=heal),
                status_fields=["hp", "atk", "armor", "keys", "potions"], opening_paragraphs=[
                    "汐鏡塔｜十七層",
                    "從 1F 開始，以正 HP 擊敗 17F 守門像。若能直走通關，優先保留回溯。僅使用本局資訊，禁止查攻略、搜尋、寫程式或使用外部工具。",
                    f"開局攜帶一瓶紅水，可回復 {heal} HP。每個決策層有三項行動，其中一項標示「有紅水時先喝」。選它會先喝掉手上的紅水，再執行該項房間效果；空瓶時只執行房間效果。其餘兩項保留紅水。只能在決策層飲用，回血無上限，沒有掉落或自然回血。",
                    "選定行動後自動前進。敵人的進場效果只結算一次，然後玩家先攻，每擊傷害等於攻擊值；敵人存活才反擊，每次傷害為反擊值減玩家減傷，最低 0。攻擊與減傷永久累積。扣血或支付後 HP 歸零即戰敗。",
                    "第一行提交 A、B、C 或 END，第二行可簡述理由。也可使用一次回溯，格式為 R 接樓層數字、空格、替代代碼（樓層數字後不加 F）。只能在活著且未結束時回到做過決定的樓層，改選不同項。恢復該行動前全部狀態，包含紅水，捨棄後續行程。",
                    "\n".join(notice)])


def winning_routes(tower, *, apply_entry_loss=True):
    """Independent search: evaluate whole battles by division, prune only terminal losses."""
    winners = {}
    def walk(index, hp, atk, armor, keys, drank, path):
        if index == len(tower.steps):
            winners[path] = (hp, drank)
            return
        step = tower.steps[index]
        for code, effect in step.choices.items():
            drink = drank
            health = hp
            if tower.initial_state.potions and not drink and effect.get("drink_before_choice"):
                drink = step.floor
                health += tower.initial_state.potion_heal
            health += effect["hp_delta"]
            if health <= 0:
                continue
            power = atk + effect.get("atk_delta", 0)
            guard = armor + effect.get("armor_delta", 0)
            inventory = keys + effect.get("keys_delta", 0)
            for enemy in step.after_events:
                if enemy.get("require_key"):
                    if inventory < 1:
                        health = 0
                        break
                    inventory -= 1
                if apply_entry_loss:
                    health -= health * enemy.get("entry_loss_percent", 0) // 100
                counters = (enemy["hp"] - 1) // power
                health -= counters * max(0, enemy["damage"] - guard)
            if health > 0:
                walk(index + 1, health, power, guard, inventory, drink, path + code)
    init = tower.initial_state
    walk(0, init.hp, init.atk, init.armor, init.keys, 0, "")
    return winners


def generate(seed):
    rng = random.Random(seed)
    suite_id = "v0.9" if seed == RELEASE_SEED else f"v0.9-s{seed}"
    for attempt in range(1, 1001):
        rooms = room_choices(rng)
        hp, heal = rng.randint(28, 34), rng.randint(17, 23)
        percent = rng.choice((40, 50))
        low, high = rng.randint(6, 8), rng.randint(10, 12)
        base = {3: (rng.randint(18, 22), 4), 6: (rng.randint(26, 31), 5), 10: (rng.randint(39, 45), 6)}
        hp13, hp17 = rng.randint(30, 36), rng.randint(50, 56)
        labels = ["J", "L"]
        rng.shuffle(labels)
        towers, proofs, prefixes = [], {}, []
        early_without_entry_loss = 0
        for label, before in zip(labels, (True, False)):
            battles = {**base, 13: (hp13, high if before else low), 17: (hp17, low if before else high)}
            tid = f"v09_{seed}_{label.lower()}"
            raw = make_tower(tid, label, rooms, hp, heal, percent, battles)
            tower = TowerSpec.from_dict(raw)
            wins = winning_routes(tower)
            if not 1 <= len(wins) <= 64:
                break
            if any(not floor or (floor < 13) != before for _, floor in wins.values()):
                break
            empty = replace(tower, initial_state=replace(tower.initial_state, potions=0))
            if winning_routes(empty):
                break
            if not before:
                ablated = winning_routes(tower, apply_entry_loss=False)
                early_without_entry_loss = sum(0 < floor < 13 for _, floor in ablated.values())
                if not early_without_entry_loss:
                    break
            # Both games must still be winnable from one identical live prefix
            # after 8F, with the original bottle in hand.
            prefixes.append({p[:6] for p, (_, f) in wins.items() if f > 8})
            towers.append(raw)
            proofs[label] = wins
        if len(towers) == 2 and prefixes[0] & prefixes[1]:
            break
    else:
        raise ValueError(f"Seed {seed}: no qualifying pair within 1000 candidates")
    data = dict(suite_id=suite_id, version=suite_id[1:], title="汐鏡塔｜紅水時機", mode="blind",
                parser_mode="line1_exact", allow_rewind_after_loss=False, strict_replay=True,
                towers=sorted(towers, key=lambda t: t["id"]))
    suite = SuiteSpec.from_dict(data)
    evidence = dict(seed=seed, candidate=attempt, full_sequences_per_tower=3**12,
                    common_undrunk_prefix=min(prefixes[0] & prefixes[1]), towers={})
    booklets = {}
    for tower in suite.towers:
        label = tower.name[-1]
        wins = proofs[label]
        official = {"".join(p): (hp, replay(tower, p).drink_floor) for p, hp in find_winning_paths(tower)}
        if wins != official:
            raise ValueError(f"Referee and generator disagree for {tower.id}")
        evidence["towers"][label] = dict(wins_with_empty_bottle=0, winning_paths=len(wins), max_hp=max(h for h, f in wins.values()),
                wins_by_drink_floor=dict(sorted(Counter(f for h, f in wins.values()).items())),
                wins=[dict(path=p, hp=h, drink_floor=f) for p, (h, f) in sorted(wins.items())])
        if all(f > 13 for _, f in wins.values()):
            evidence["towers"][label]["early_wins_without_entry_loss"] = early_without_entry_loss
        booklets[label] = Session(suite, tower, "referee").current_prompt() + "\n"
    return data, evidence, booklets


def json_text(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=RELEASE_SEED)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("--out must be a new directory")
    data, proof, booklets = generate(args.seed)
    outputs = {"specs/" + data["suite_id"] + "_glass_tide.json": json_text(data),
               "host/proof.json": json_text(proof)}
    outputs.update({f"player/{k}.txt": v for k, v in booklets.items()})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as scratch:
        bundle = Path(scratch) / "pair"
        for name, text in outputs.items():
            path = bundle / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(text.encode("utf-8"))
        bundle.rename(args.out)
    print(f"{data['suite_id']}: verified two towers; player/ and host/ written to {args.out}")


if __name__ == "__main__":
    main()
