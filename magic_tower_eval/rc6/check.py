"""Replay saved batch commands without running a bot or a search.

This checks actions, question prices, expiry, outcomes and realized cost.
Use verify-batch to recompute reference optima and the complete bot matrix.
"""

import csv
import gzip
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import StringIO
from itertools import groupby
import json
from pathlib import Path

from ..rc5.engine import generate, CUT
from ..rc5.oracle import cost
from .game import Session


def pieces(root):
    root = Path(root)
    pairs = list(map(json.loads, (root / "pairs.jsonl").read_text(encoding="utf8").splitlines()))
    with gzip.open(root / "games.csv.gz", "rb") as f:
        header = next(f)
        batches = groupby(f, lambda line: int(line.split(b",", 1)[0]))
        for pair in pairs:
            seed, lines = next(batches, (None, ()))
            if seed != pair["seed"]:
                raise ValueError("Missing/reordered seed")
            yield pair, header + b"".join(lines)
        if next(batches, None):
            raise ValueError("Unexpected rows")


def replay_chunk(chunk):
    from .bots import settings
    from .experiment import tasks

    pair, block = chunk
    t = generate(pair["seed"])
    counts = Counter()
    rows = csv.DictReader(StringIO(block.decode("utf8")))
    for case, i, arm in tasks():
        row = next(rows, None)
        if row is None or (int(row["seed"]), row["case"], int(row["opening"]), row["arm"]) != (
            t.seed,
            case,
            i,
            arm,
        ):
            raise ValueError(f"Wrong task {t.seed} {case} {i} {arm}")
        s = Session(t, case[0], *settings(arm), prefix=pair["checkpoints"].get(case, ()))
        g = s.game
        for cmd in row["commands"].split("|"):
            if not s.submit(cmd):
                raise ValueError("Invalid command " + cmd)
        realized = cost(g.original, g.path) if g.original and len(g.path) >= CUT else ("", "")
        m, r = realized
        optimal = (
            g.status == "win"
            and (str(m), str(r)) == (row["min_edits"], row["min_replay"])
            and not (row["live"] == "1" and g.rewind)
        )
        expected = dict(
            result=g.status,
            hp=g.state.hp,
            ability=g.state.ability,
            edits=m,
            replay=r,
            rewind=g.rewind or "",
            delay=g.delay if g.rewind else "",
            actions=s.actions,
            asks=len(s.questions),
            optimal=int(optimal),
        )
        if g.status == "play" or any(row[k] != str(v) for k, v in expected.items()):
            raise ValueError(f"Outcome mismatch {t.seed} {case} {i} {arm}")
        counts["runs"] += 1
        counts["actions"] += s.actions
        counts["queries"] += len(s.asked)
    if next(rows, None):
        raise ValueError("Extra trials")
    return dict(seed=t.seed, uncompressed_sha256=sha256(block).hexdigest(), **counts)


def check(root, jobs=4):
    totals = Counter()
    with ProcessPoolExecutor(jobs) as pool:
        for row in pool.map(replay_chunk, pieces(root)):
            totals.update({k: row[k] for k in ("runs", "actions", "queries")})
    if not totals:
        raise ValueError("Empty archive")
    print(dict(totals))
    return totals
