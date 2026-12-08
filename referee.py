"""五層魔塔 v0.1。python3 referee.py 可列出所有路線。"""
from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True)
class Tower:
    hp: int
    guard: tuple
    boss: tuple


TOWERS = {
    "霧港": Tower(14, (6, 3), (12, 4)),
    "石潮": Tower(15, (10, 4), (3, 4)),
}


def damage(attack, monster):
    hp, counter = monster
    return ((hp - 1) // attack) * counter


def replay(tower, purchase, supply):
    if purchase not in ("鑰匙", "磨刀") or supply not in ("開門", "略過"):
        raise ValueError("未知行動")
    attack = 2 + int(purchase == "磨刀")
    keys = 1 + int(purchase == "鑰匙")
    hp = tower.hp - damage(attack, tower.guard)
    if hp <= 0:
        return "3F 戰敗", hp
    if supply == "開門":
        keys -= 1
        hp += 15
    if keys == 0:
        return "5F 缺鑰匙", hp
    hp -= damage(attack, tower.boss)
    return ("通關" if hp > 0 else "5F 戰敗"), hp


if __name__ == "__main__":
    for name, tower in TOWERS.items():
        for purchase, supply in product(("鑰匙", "磨刀"), ("開門", "略過")):
            result, hp = replay(tower, purchase, supply)
            print(name, purchase, supply, result, f"HP={hp}")
