"""Host-only EX audit. Hold everything before the offer fixed and vary the reply."""
import csv
import sys
from collections import Counter
from magic_tower_eval.rc5.engine import EVENTS, SLOTS, apply, finish, generate, options
from scripts.rc5_sweep import SEEDS


def inspect(t):
    sides = ("A", "B")
    # A prefix is counted once, even when many continuations win. A viable
    # reply means at least one later strategy works without any rewind.
    branches = {side: {f: Counter() for f in EVENTS} for side in sides}
    stats = {f: Counter() for f in EVENTS}

    def walk(s, i):
        if not s.hp:
            return (False, False)
        if i == len(SLOTS):
            return tuple(finish(t, s, side)[1] == "win" for side in sides)
        slot = SLOTS[i]
        legal = options(s, slot)
        kids = {m: walk(apply(t, s, slot, m) if m else s, i + 1)
                for m in legal or ("",)}
        if slot.endswith("E"):
            f = int(slot[:-1])
            st = stats[f]
            st["visits"] += 1
            if f in (7, 11):
                keys = s.keys >= 2 if f == 7 else s.keys == 0
                hp = s.hp > (15 if f == 7 else 18)
                st["only_hp_blocks"] += keys and not hp
                st["only_keys_block"] += hp and not keys
            if legal:
                st["offers"] += 1
                for j, side in enumerate(sides):
                    branches[side][f][kids["Y"][j], kids["N"][j]] += 1
        return tuple(any(k[j] for k in kids.values()) for j in range(2))

    if not all(walk(t.start, 0)):
        raise ValueError("Unsolvable pair")
    for f, name in EVENTS.items():
        st = stats[f]
        for side in sides:
            counts = branches[side][f]
            if sum(counts.values()) != st["offers"]:
                raise ValueError("Missing EX decisions")
            yield dict(seed=t.seed, side=side, event=name, visits=st["visits"],
                       only_hp_blocks=st["only_hp_blocks"] if f != 14 else None,
                       only_keys_block=st["only_keys_block"] if f != 14 else None,
                       offers=st["offers"], only_Y=counts[True,False], only_N=counts[False,True],
                       both=counts[True,True], neither=counts[False,False])


if __name__ == "__main__":
    rows = [row for seed in SEEDS for row in inspect(generate(seed))]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
