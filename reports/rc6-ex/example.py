"""Exhaust every legal continuation after the 7F invitation, using the original scalar judge."""

from magic_tower_eval.rc5.engine import generate, apply, options, replay, SLOTS, finish
from audit import write
from pathlib import Path
import argparse


def verify():
    t = generate(6008)
    rows = []

    def visit(s, path):
        if s.hp <= 0:
            return
        if len(path) == len(SLOTS):
            final, status = finish(t, s, "B")
            if status == "win":
                wins.append((path, final.hp))
            return
        slot = SLOTS[len(path)]
        for move in options(s, slot) or ("",):
            visit(apply(t, s, slot, move) if move else s, path + (move,))

    for config, expected in [("P 1 5", [3, 0]), ("P 2 4", [0, 2])]:
        hist = ("C", "C", "BELL 3", config)
        before, status = replay(t, hist, "B")
        assert status == "play" and set(options(before, "7E")) == {"N", "Y"}
        for act, hp in zip("YN", expected):
            wins = []
            visit(apply(t, before, "7E", act), hist + (act,))
            assert [w[1] for w in wins] == ([hp] if hp else [])
            rows.append(
                dict(
                    seed=6008,
                    side="B",
                    allocation=config,
                    hp=before.hp,
                    atk=before.atk,
                    defense=before.defense,
                    keys=before.keys,
                    drug=act,
                    wins=len(wins),
                    end_hp=hp or "",
                    winning_route="|".join(wins[0][0]) if wins else "",
                )
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    a = p.parse_args()
    write(a.out / "example.csv", verify())
