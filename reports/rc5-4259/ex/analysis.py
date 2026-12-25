"""Rebuild the EX counterfactuals using the public RC5 commands (seed 4259)."""

import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from magic_tower_eval.published import replay_public
from magic_tower_eval.rc5.oracle import audit, cost, repair_commands
from magic_tower_eval.rc5.engine import generate, SLOTS, CUT, replay, options, apply, finish
from magic_tower_eval.rc5.game import Game
from collections import Counter, defaultdict


study = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path, nargs="?", help="Optional new table directory")
parser.add_argument("--write", action="store_true", help="Regenerate the published CSV files")
args = parser.parse_args()
out = args.output or study / "ex"


def save(file, rows):
    buf = StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    if args.write or args.output:
        out.mkdir(exist_ok=True, parents=True)
        (out / file).write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    elif (out / file).read_text(encoding="utf-8") != buf.getvalue():
        raise ValueError(f"EX table mismatch: {file}")


t = generate(4259, 10)
sol = audit(t)
winners = defaultdict(list)


def walk(s, h, side):
    if not s.hp:
        return
    if len(h) == len(SLOTS):
        final, status = finish(t, s, side)
        if status == "win":
            winners[side].append((h, s.ability, final.hp))
        return
    slot = SLOTS[len(h)]
    for a in options(s, slot) or ("",):
        walk(apply(t, s, slot, a) if a else s, h + (a,), side)


for side in "AB":
    for pref in sol.sides[side].routes:
        walk(replay(t, pref, side)[0], pref, side)
    assert len(winners[side]) == sol.sides[side].wins
    print(side, Counter(x[1] for x in winners[side]))


def locked(path, side, mode):
    s = t.start
    for slot, x in zip(SLOTS, path):
        if not s.hp:
            return 0
        if slot.endswith("E"):
            x = "N" if mode == "none" and options(s, slot) else x
            assert x in (options(s, slot) or ("",))
        if x:
            s = apply(t, s, slot, x)
            if x == "Y" and mode == "minus1":
                if s.ability == "Prayer":
                    s = s._replace(defense=s.defense - 1)
                else:
                    s = s._replace(atk=s.atk - 1)
    if not s.hp:
        return 0
    f, res = finish(t, s, side)
    return f.hp if res == "win" else 0


def fmt(p):
    return "|".join(x or "-" for x in p)


def names(items):
    return "/".join(sorted({x[1] for x in items})) or "-"


rows = []
alternatives = []
actions = []
for row in json.loads((study / "runs.json").read_text(encoding="utf-8")):
    group, side, model = row["condition"], row["tower"], row["model"]
    x = replay_public(5, row)
    s = x["scores"]
    orig = tuple(x["prefix"])
    path = tuple(x["path"])
    assert len(orig) == CUT
    allwin = winners[side]
    bestcost = min(cost(orig, r[0]) for r in allwin)
    assert bestcost == (s["minimum_edits"], s["minimum_replay"]) and not s["forward_of_27"]
    best = [r for r in allwin if cost(orig, r[0]) == bestcost]
    byex = {}
    info = {"tower": side, "condition": group, "model": model}
    for event in ["Prayer", "Drug", "Barrier"]:
        per = [r for r in allwin if r[1] == event]
        if per:
            c = min(cost(orig, r[0]) for r in per)
            top = [r for r in per if cost(orig, r[0]) == c]
            h, _, hp = max(top, key=lambda x: x[2])
            trial = Game(t, side, x["mode"], orig)
            cmds = repair_commands(orig, h)
            for mov in cmds:
                assert trial.submit(mov)
            assert trial.status == "win" and trial.state.hp == hp
            byex[event] = f"{c[0]}/{c[1]}"
            alternatives.append(
                dict(
                    **info,
                    ex=event,
                    min_edits=c[0],
                    min_replay=c[1],
                    tied_routes=len(top),
                    best_hp_among_ties=hp,
                    witness=fmt(cmds),
                )
            )
        else:
            byex[event] = "-"
    g = Game(t, side, x["mode"])
    after = None
    lost = ""
    rw = ""
    for e in x["records"]:
        prev = tuple(g.path)
        if g.public().get("offer") and e["accepted"]:
            y = sum(v[0][: len(prev) + 1] == prev + ("Y",) for v in allwin)
            n = sum(v[0][: len(prev) + 1] == prev + ("N",) for v in allwin)
            actions.append(
                dict(
                    **info,
                    after_rewind=int(bool(g.rewind)),
                    offer=g.public()["offer"],
                    choice=e["raw"].strip(),
                    win_if_yes=y,
                    win_if_no=n,
                )
            )
        old = g.rewind
        ok = g.submit(e["raw"])
        assert ok == e["accepted"]
        if not old and g.rewind:
            rw = e["raw"].strip()
            after = [v for v in allwin if v[0][: len(g.path)] == tuple(g.path)]
        if (
            ok
            and g.rewind
            and not lost
            and not any(v[0][: len(g.path)] == tuple(g.path) for v in allwin)
        ):
            lost = g.trace[-1][0] + " " + e["raw"].strip()
    if s["result"] == "win":
        assert locked(path, side, "orig") == s["hp"]
        minus = locked(path, side, "minus1")
        none = locked(path, side, "none")
        ordinary = tuple(a for a, b in zip(path, SLOTS) if not b.endswith("E"))
        same = [
            r
            for r in allwin
            if tuple(a for a, b in zip(r[0], SLOTS) if not b.endswith("E")) == ordinary
        ]
    else:
        minus = none = ""
        same = []
    rows.append(
        dict(
            **info,
            result=s["result"],
            hp=s["hp"],
            ex=s["ability"] or "-",
            optimal=int(s["optimal"]),
            cost_if_Prayer=byex["Prayer"],
            cost_if_Drug=byex["Drug"],
            cost_if_Barrier=byex["Barrier"],
            optimal_ex=names(best),
            rewind=rw,
            after_rewind_wins=len(after) if after is not None else "",
            after_rewind_ex=names(after or []),
            loss_after_rewind=lost,
            prayer_seen=int(s["events"]["Prayer"]["discovered"]),
            prayer_responses=fmt(s["events"]["Prayer"]["responses"]),
            ex_with_same_regular_moves=names(same),
            no_ex_hp=none,
            minus1_hp=minus,
            initial=fmt(orig),
            final=fmt(path),
        )
    )
assert len(rows) == len(set((r["tower"], r["condition"], r["model"]) for r in rows)) == 36
for rr in (rows, actions, alternatives):
    rr.sort(key=lambda r: (r["tower"], ["Hint", "Hint+", "Full"].index(r["condition"]), r["model"]))
save("cases.csv", rows)
save("ex-decisions.csv", actions)
save("alternatives.csv", alternatives)
for r in rows:
    print(
        *[r[k] for k in list(r)[:17]],
        "same",
        r["ex_with_same_regular_moves"],
        "weak",
        r["minus1_hp"],
    )
print(
    "prayer invitations",
    *[r for r in actions if r["tower"] == "A" and r["offer"] == "Prayer"],
    sep="\n",
)


def weak(s, slot, a):
    n = apply(t, s, slot, a) if a else s
    if a == "Y":
        if slot == "11E":
            return n._replace(defense=n.defense - 1)
        return n._replace(atk=n.atk - 1)
    return n


weakwins = defaultdict(list)


def visit(s, h):
    if s.hp <= 0:
        return
    if len(h) == len(SLOTS):
        for side in "AB":
            f, res = finish(t, s, side)
            if res == "win":
                weakwins[side].append((h, f.ability, f.hp))
        return
    slot = SLOTS[len(h)]
    for move in options(s, slot) or ("",):
        visit(weak(s, slot, move), h + (move,))


visit(t.start, ())
for side in "AB":
    print("weak", side, Counter(x[1] for x in weakwins[side]))
    assert len(weakwins[side]) == dict(A=20, B=32)[side]


def key(r):
    return {k: r[k] for k in ["tower", "condition", "model"]}


def parse(v):
    return tuple(x if x != "-" else "" for x in v.split("|"))


checks = []
for r in rows:
    if r["result"] != "win":
        continue
    side = r["tower"]
    h = parse(r["final"])
    old = parse(r["initial"])
    s = t.start
    u = t.start
    for slot, move in zip(SLOTS, h):
        if move:
            s = apply(t, s, slot, move)
        u = weak(u, slot, move)
    assert min(s.hp, u.hp) > 0
    assert finish(t, u, side)[0].hp == r["minus1_hp"]

    def desc(n):
        hp, hit = t.table(side)[n.bell]
        ct = (hp - 1) // n.atk
        d = max(0, hit - n.defense)
        if n.ability == "Drug":
            d = (6 * d + 4) // 5
        return [n.hp, n.atk, n.defense, ct, d, n.hp - ct * d]

    a = desc(s)
    b = desc(u)
    assert a[-1] == r["hp"] and max(0, b[-1]) == r["minus1_hp"]
    j = SLOTS.index(r["rewind"].split()[0][1:])
    keep = [x for x in weakwins[side] if h[: j + 1] == x[0][: j + 1]]
    same_first = [x for x in weakwins[side] if h[:j] == x[0][:j] and x[0][j] != old[j]]
    best = min(cost(old, x[0]) for x in weakwins[side])
    w = dict(
        **key(r),
        ex=r["ex"],
        actual_rewind=r["rewind"],
        boss_hp=t.table(side)[s.bell][0],
        boss_counter=t.table(side)[s.bell][1],
    )
    for label, vals in [("base", a), ("minus1", b)]:
        for k, v in zip(
            ["hp", "atk", "def", "counter_count", "per_counter", "survival_margin"], vals
        ):
            w[label + "_" + k] = v
    w.update(
        weak_wins_same_rewind=len(keep),
        weak_wins_same_floor=len(same_first),
        min_edits_weak=best[0],
        min_replay_weak=best[1],
    )
    checks.append(w)
save("weaker.csv", checks)
print("weaker reopt")
for r in checks:
    print(*r.values())
print(Counter((r["tower"], r["weak_wins_same_rewind"] > 0) for r in checks))
# Test the same remediating command issued directly at 11F in the modified rules.
for r in rows:
    if r["result"] != "win":
        continue
    old = parse(r["initial"])
    h = parse(r["final"])
    state = t.start
    for loc, move in zip(SLOTS, old):
        assert move in (options(state, loc) or ("",))
        state = weak(state, loc, move)
        assert state.hp > 0
    j = SLOTS.index(r["rewind"].split()[0][1:])
    assert old[:j] == h[:j] and old[j] != h[j]
    assert r["rewind"] == ("R" + SLOTS[j] + " " + h[j])
    assert r["no_ex_hp"] == 0
assert (
    len(checks) == 28
    and len({(r["tower"], r["final"]) for r in rows if r["result"] == "win"}) == 13
)
assert [(r["model"], r["condition"], r["tower"], r["minus1_hp"])
        for r in rows if r["result"] == "win" and r["minus1_hp"]] == [("gemini-4-neon", "Hint+", "A", 21)]
print(
    "36 verified. 28 wins, 13 different final paths. All winning histories still reached the first 11F under the reduced bonuses."
)
