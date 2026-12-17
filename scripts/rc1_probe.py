"""Reproduce the exploratory 1F policy. Run python -m scripts.rc1_probe."""
from __future__ import annotations

import csv
import io
from itertools import product
import sys

from magic_tower_eval.rc1.engine import CASES, CUT, LETTERS, PUBLIC, quartet, replay


def pick(options):
    """Inspect only the three immediate deltas. A, B, C breaks exact ties."""
    def priority(i):
        hp, attack, armor, keys = options[i]
        return armor >= 2, keys > 0, armor, hp, attack

    return LETTERS[max(range(len(LETTERS)), key=priority)]


def play(tower):
    path = ""
    for current_options in tower.choices:
        path += pick(current_options)
        state, status, floor = replay(tower, path)
        if status != "play":
            return path, status, floor, state[0]
    raise ValueError("Incomplete tower")


def rows():
    for seed in (*PUBLIC, *range(40)):
        group = "public_posthoc" if seed in PUBLIC else "extra_0_39"
        _, towers = quartet(seed)
        for case, tower in zip(CASES, towers):
            path, outcome, floor, hp = play(tower)
            # This audit runs after a complete play. No result is fed to pick().
            first = path[:CUT]
            count = -1  # Does not reach the 11F checkpoint.
            if len(first) == CUT and replay(tower, first)[1] == "play":
                count = sum(replay(tower, first + "".join(end))[1] == "win"
                            for end in product(LETTERS, repeat=len(tower.choices) - CUT))
            yield dict(group=group, seed=seed, case=case, choices=path, outcome=outcome,
                       last_floor=floor, hp=hp, winning_suffixes_after_7=count)


def as_csv(records):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue()


if __name__ == "__main__":
    sys.stdout.write(as_csv(list(rows())))
