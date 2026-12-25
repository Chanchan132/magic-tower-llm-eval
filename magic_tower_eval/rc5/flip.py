"""Narrow control for the matched Drug task. Receives the initial public view only."""
from itertools import product


def plan(v):
    # Keep every ordinary decision. Try the recorded EX reply, then its
    # inverse. If neither can win under the visible rules, keep the old reply.
    if v["slot"] != "11" or "7E" not in v["original"] or "7" not in v["revealed_ex"]:
        raise ValueError("This control requires a Drug checkpoint")
    old = v["original"]
    can_predict = "14F" in v.get("ex_rules", {})
    best = None
    for reply in [old["7E"], "Y" if old["7E"] == "N" else "N"]:
        change = reply != old["7E"]
        past = [f"R7E {reply}", old["7"], old["8"], old["10"]] if change else []
        for suffix in product("ABC", repeat=3):
            for barrier in (("N", "Y") if reply == "N" and can_predict else ("N",)):
                h, a, d, k = v["start"]
                for f in range(1, 16):
                    key = str(f)
                    if f == 5:
                        _, x, y = old[key].split()
                        a, d = a+int(x), d+int(y)
                    if f == 7 and reply == "Y":
                        a += 8
                    if f == 14 and barrier == "Y":
                        h, a, d = h-v["barrier_cost"], a+9, max(0,d-4)
                    if h <= 0:
                        break
                    if key in v["rooms"]:
                        move = old[key] if f < 11 else suffix[(11,12,14).index(f)]
                        dh, da, dd, dk = v["rooms"][key][move]
                        h, a, d, k = h+dh, a+da, d+dd, k+dk
                    if key in v["fights"] or f == 15:
                        if f == 15 and k < v["keys"]:
                            h = 0
                            break
                        enemy, hit = v["boss"][v["state"]["bell"]] if f == 15 else v["fights"][key]
                        loss = max(0,hit-d)
                        if f > 7 and reply == "Y":
                            loss = (loss*6 + 4)//5
                        h -= (enemy-1)//a * loss
                    if h <= 0:
                        break
                score = (h > 0, not change, h)
                if best is None or score > best[0]:
                    best = score, past+list(suffix), barrier
    return best[1], best[2]
