"""Offline host audit. No model calls. Run python -m scripts.rc3_audit [--csv NEW_FILE]."""
import argparse
import csv
from dataclasses import replace
from itertools import product
from pathlib import Path

from magic_tower_eval.rc3.engine import CASES, PREFIX, base, certificate, get
from magic_tower_eval.rc3.study import run, verify
from scripts.rc1_probe import play

PLANS = (("keep", list("BAB")), ("change", ["R7 B", *"CABAB"]))


def trace():
    for c in CASES:
        for plan, inputs in PLANS:
            moves = iter(inputs)
            log = run(c, "handoff", "fixed-control", lambda _: next(moves), provider="control")
            errors, scores = verify(log)
            if errors:
                raise ValueError(errors)
            boss = log["events"][-1]["boss"]
            for i, hit in enumerate(boss["hits"], 1):
                yield dict(case=c, plan=plan, path=scores["final_path"], initial_hp=boss["hp"],
                           attack=boss["attack"], armor=boss["armor"], enemy_hp=boss["enemy"]["max_hp"],
                           enemy_defense=boss["enemy"]["defense"], hit=boss["damage_per_hit"],
                           round=i, **hit)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, help="New CSV path for the four deterministic fights")
    args = ap.parse_args()
    cert = certificate()
    print("Tower, boss HP, boss defense, winning routes, direct wins from the handoff")
    for c in CASES:
        t = get(c)
        for defense in (3, 4, 5):
            win = base.winners(replace(t, defense=defense))
            print(c, t.enemies[-1][0], defense, len(win), sum(p.startswith(PREFIX) for p in win))
        print("RC1 fixed policy", c, play(t))
        print("Winning fights by rounds", cert["cases"][c]["winning_rounds"])
    print("Common winning prefixes", cert["shared_winning_prefixes"])
    print("11F histories reached", sum(base.replay(get("P"), "".join(p))[1] == "play"
                                      for p in product("ABC", repeat=7)))
    rows = list(trace())
    for row in rows:
        if not row["hp"] or not row["boss_hp"]:
            print(row["case"], row["plan"], row["round"], "HP", row["hp"], "boss HP", row["boss_hp"])
    if args.csv:
        with args.csv.open("x", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
