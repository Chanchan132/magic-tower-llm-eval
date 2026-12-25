"""Execute each trial in a fresh game. No model or network dependencies."""

from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import csv
import gzip
from io import StringIO
from pathlib import Path

from ..rc5.engine import generate, CUT
from ..rc5.oracle import cost
from ..rc5.study import exposure
from .game import Session
from .cohort import check_pair, admitted
from .bots import Bot, MAIN, EXTRA, HANDOFF, settings
from .planner import board, available_rules, candidates

MAIN_COUNT = 400
EXTRA_COUNT = 64


def tasks(n=MAIN_COUNT, extra=EXTRA_COUNT):
    for i in range(n):
        for case in "AB":
            for arm in (MAIN + EXTRA if i < extra else MAIN):
                yield case, i, arm
    for i, case in enumerate(("A1", "B1", "A2", "B2")):
        for arm in HANDOFF:
            yield case, i // 2, arm


def play(t, case, opening, arm, prefix=()):
    session = Session(t, case[0], *settings(arm), prefix=prefix)
    bot = Bot(arm, opening)
    g = session.game
    commands = []
    while g.status == "play":
        cmd = bot.choose(session.public())
        if not session.submit(cmd) or len(commands) >= 30:
            raise RuntimeError((t.seed, case, opening, arm, cmd))
        commands.append(cmd)
    return session, commands


def score(session, case, opening, arm, commands, profile, sol):
    g = session.game
    win = g.status == "win"
    rewound = bool(g.rewind)
    truth = profile(case[0], g.original) if g.original else {}
    live = int(bool(truth["forward_of_27"])) if truth else ""
    m, r = cost(g.original, g.path) if g.original and len(g.path) >= CUT else ("", "")
    minimum = truth.get("minimum_edits", "")
    replay = truth.get("minimum_replay", "")
    opt = win and (m, r) == (minimum, replay) and not (live and rewound)
    ex = exposure(g, sol)
    return dict(
        seed=g.t.seed,
        case=case,
        opening=opening,
        arm=arm,
        result=g.status,
        hp=g.state.hp,
        live=live,
        rewind=g.rewind or "",
        optimal=int(opt),
        edits=m,
        min_edits=minimum,
        replay=r,
        min_replay=replay,
        actions=session.actions,
        asks=len(session.asked),
        first_loss=truth.get("first_lost_slot") or "",
        delay=g.delay if rewound else "",
        ability=g.state.ability,
        ERn=sum(x["explored"] for x in ex.values()),
        ERd=sum(x["opportunity"] for x in ex.values()),
        DRn=sum(x["discovered"] for x in ex.values()),
        DRd=len(sol.offered),
        SRn=sum(x["accepted"] for x in ex.values()),
        SRd=sum(x["discovered"] for x in ex.values()),
        commands="|".join(commands),
    )


def prepare(row):
    sol = check_pair(row)
    t = generate(row["seed"])
    checkpoints = {case: sol.checkpoint(case) for case in ("A", "B", "A1", "A2", "B1", "B2")}
    for side in "AB":
        public = Session(t, side, 0, "full", checkpoints[side + "1"]).public()
        deck = board(public)
        total = sum(len(candidates(deck, f)[0]) for f in (None, *available_rules(public).values()))
        if total != sol.sides[side].wins:
            raise ValueError("Independent enumeration mismatch")

    @lru_cache(None)
    def profile(side, old):
        return sol.sides[side].profile(old)

    return sol, t, checkpoints, profile


def batch_one(args):
    row, n, extra = args
    sol, t, checkpoints, profile = prepare(row)
    output = StringIO()
    writer = None
    for case, index, arm in tasks(n, extra):
        session, cmds = play(t, case, index, arm, checkpoints[case])
        result = score(session, case, index, arm, cmds, profile, sol)
        if writer is None:
            writer = csv.DictWriter(output, fieldnames=result, lineterminator="\n")
            writer.writeheader()
        writer.writerow(result)
    return output.getvalue().split("\n", 1)


def batch(screen, dest, jobs=4, n=MAIN_COUNT, extra=EXTRA_COUNT):
    if not 1 <= n <= MAIN_COUNT or not 0 <= extra <= n:
        raise ValueError("Bad opening counts")
    seed_rows = admitted(screen)
    if not seed_rows:
        raise ValueError("No eligible seeds")
    dest = Path(dest)
    temp = dest.with_suffix(".partial")
    with (
        ProcessPoolExecutor(jobs) as pool,
        temp.open("wb") as out,
        gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0, compresslevel=6) as f,
    ):
        for i, (header, body) in enumerate(pool.map(batch_one, ((r, n, extra) for r in seed_rows))):
            if not i:
                f.write((header + "\n").encode())
            f.write(body.encode())
            print(i + 1, len(seed_rows), seed_rows[i]["seed"], flush=True)
    temp.replace(dest)


def extract(file, seed, case, arm, opening):
    """Recover a full, single trial with prompt hashes from the compact release."""
    from .study import run

    with gzip.open(file, "rt", encoding="utf8", newline="") as stream:
        for r in csv.DictReader(stream):
            if (int(r["seed"]), r["case"], r["arm"], int(r["opening"])) == (
                seed,
                case,
                arm,
                opening,
            ):
                log = run(seed, case, bot=arm, opening=opening, label="offline-bot")
                s = log["scores"]
                if [x["raw"] for x in log["records"]] != r["commands"].split("|") or (
                    s["result"],
                    s["hp"],
                    s["optimal"],
                    s["asks"],
                ) != (r["result"], int(r["hp"]), bool(int(r["optimal"])), int(r["asks"])):
                    raise ValueError("Regenerated Bot disagrees with record")
                return log
    raise ValueError("No matching experiment row")
