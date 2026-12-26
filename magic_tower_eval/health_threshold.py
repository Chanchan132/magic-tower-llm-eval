"""Exact minimum HP for a suffix of a tower with uncapped, monotone health effects."""
from functools import cache
from math import inf

from .schema import TowerSpec


def build_threshold(tower: TowerSpec):
    """Compile only this ruleset. Cache by decision index and non-HP resources."""
    init = tower.initial_state
    if init.hp_cap is not None or init.atk <= 0 or init.hp <= 0 or init.potion_heal < 0:
        raise ValueError("HP thresholds require uncapped health and positive attack")
    rooms = []
    for step in tower.steps:
        options = []
        for e in step.choices.values():
            if set(e) - {"hp_delta", "atk_delta", "armor_delta", "keys_delta", "drink_before_choice"}:
                raise ValueError("Unsupported room effect in HP-threshold solver")
            if any(type(e.get(k, 0)) is not int for k in ("hp_delta", "atk_delta", "armor_delta", "keys_delta")):
                raise ValueError("Thresholds require integer effects")
            if e.get("atk_delta", 0) < 0:
                raise ValueError("Attack must remain positive")
            options.append((e.get("hp_delta", 0), e.get("atk_delta", 0), e.get("armor_delta", 0),
                            e.get("keys_delta", 0), e.get("drink_before_choice", False)))
        encounters = []
        for e in step.after_events:
            if e["type"] not in ("battle", "boss"):
                raise ValueError("Unsupported encounter in HP-threshold solver")
            if type(e["hp"]) is not int or e["hp"] <= 0 or type(e["damage"]) is not int:
                raise ValueError("Invalid enemy stats for HP thresholds")
            boss = e["type"] == "boss"
            if boss and (step is not tower.steps[-1] or e is not step.after_events[-1]):
                raise ValueError("The boss must be the final encounter")
            resource, minimum = e.get("admission", (None, 0))
            percent = e.get("entry_loss_percent", 0)
            if (resource not in (None, "keys", "atk") or type(percent) is not int
                    or not 0 <= percent < 100 or ("entry_loss_percent" in e and not percent)
                    or (boss and (resource or percent))):
                raise ValueError("Invalid gate or percentage damage in HP-threshold solver")
            encounters.append((e["hp"], e["damage"], percent, resource, minimum, boss and e.get("require_key", True)))
        rooms.append((options, encounters))
    if not tower.steps[-1].after_events or tower.steps[-1].after_events[-1]["type"] != "boss":
        raise ValueError("A terminal boss is required")

    @cache
    def required(index, atk, armor, keys, potions):
        if index == len(rooms):
            return 1
        best = inf
        choices, encounters = rooms[index]
        for hp_delta, weapon, guard, key_gain, drink in choices:
            power, defense, stock = atk + weapon, armor + guard, keys + key_gain
            consumed = int(drink and potions > 0)
            losses = []
            for enemy_hp, damage, percent, resource, minimum, spend in encounters:
                if (resource == "keys" and stock < minimum) or (resource == "atk" and power < minimum):
                    break
                if spend and stock < 1:
                    break
                stock -= int(spend)
                losses.append((((enemy_hp - 1) // power) * max(0, damage - defense), percent))
            else:
                need = required(index + 1, power, defense, stock, potions - consumed)
                if need == inf:
                    continue
                for damage, percent in reversed(losses):
                    need += damage
                    # Remaining HP after entry is ceil(HP * (100-percent) / 100).
                    need = (need - 1) * 100 // (100 - percent) + 1
                need -= hp_delta + consumed * init.potion_heal
                best = min(best, max(1, need))
        return best
    return required
