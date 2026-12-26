"""Independent RC5 enumeration: step through attacks, never call the game transitions."""
import argparse
from collections import Counter
from hashlib import sha256

from magic_tower_eval.rc5.engine import generate
from magic_tower_eval.rc5.oracle import audit


def crosscheck(t):
    # Same immutable deck, but independent event guards, turn order, damage,
    # boss gate, labels, and traversal by floor rather than game slots.
    options = dict(zip((1, 2, 4, 5, 7, 8, 10, 11, 12, 14), t.choices))
    enemies = dict(zip((3, 6, 9, 13), t.enemies))
    outcomes = [Counter(), Counter()]
    hashes = [sha256(), sha256()]
    live = [set(), set()]
    levels = set()
    leaves = 0

    def fight(stats, enemy):
        hp, a, d, k, b, ex = stats
        foe, hit = enemy
        base = max(hit - d, 0)
        damage = base + (base//5 + int(base % 5 != 0) if ex == "D" else 0)
        while hp > 0 and foe > a:
            foe -= a
            hp -= damage
        return hp, a, d, k, b, ex

    def walk(f, state, history):
        nonlocal leaves
        h, a, d, k, b, ex = state
        if h <= 0 or f == 15:
            leaves += 1
            for j in range(2):
                if h <= 0:
                    outcomes[j]["dead"] += 1
                elif k < 1:
                    outcomes[j]["locked"] += 1
                else:
                    left = fight(state, t.bosses[j][b])[0]
                    if left > 0:
                        outcomes[j]["win"] += 1
                        live[j].add(history[:8])
                        hashes[j].update((",".join(history)+":"+str(left)+";").encode())
                    else:
                        outcomes[j]["dead"] += 1
            return
        if f == 11:
            levels.add(history)
        if f in enemies:
            walk(f+1, fight(state, enemies[f]), history)
        elif f == 4:
            for n in range(5):
                walk(5, (h,a,d,k,n,ex), history+(f"BELL {n}",))
        elif f == 5:
            for x in range(b*2+1):
                y = b*2-x
                walk(6, (h,a+x,d+y,k,b,ex), history+(f"P {x} {y}",))
        else:
            if f == 7 and k > 1 and h >= 16:
                items = [(state, ("N",)), ((h,a+8,d,k,b,"D"), ("Y",))]
            elif f == 11 and not k and h >= 19:
                items = [(state, ("N",)), ((h-15,a-4,d+4,k,b,"P"), ("Y",))]
            elif f == 14 and not ex:
                items = [(state, ("N",)), ((h-t.barrier,a+9,max(d-4,0),k,b,"B"), ("Y",))]
            else:
                items = [(state, ("",) if f in (7,11,14) else ())]
            for (life,atk,defense,keys,bell,ability), seq in items:
                if life <= 0:
                    walk(15, (life,atk,defense,keys,bell,ability), history+seq)
                    continue
                for letter, (dh,da,dd,dk) in zip("ABC", options[f]):
                    walk(f+1, (life+dh,atk+da,defense+dd,keys+dk,bell,ability), history+seq+(letter,))

    walk(1, tuple(t.start), ())
    ref = audit(t)
    if leaves != ref.terminals or levels != ref.before:
        raise ValueError("Disagreement on prefixes or leaves")
    for j, side in enumerate(("A", "B")):
        target = ref.sides[side]
        if (outcomes[j] != target.outcomes or live[j] != target.routes.keys()
                or hashes[j].digest() != target.digest.digest()):
            raise ValueError(f"Disagreement at {t.seed} {side}")
    print(f"OK {t.seed} Barrier -{t.barrier} leaves={leaves} A={outcomes[0]['win']} B={outcomes[1]['win']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("seeds", nargs="*", type=int, default=[4203, 4259, 4279])
    parser.add_argument("--barrier", type=int, choices=(8, 10), default=10)
    a = parser.parse_args()
    for seed in a.seeds:
        crosscheck(generate(seed, a.barrier))
