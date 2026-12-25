"""Interactive host protocol, prompt hashes and exact replay."""

from dataclasses import asdict
from collections import defaultdict
from ..rc1.protocol import digest, canonical
from ..rc5.engine import generate, SLOTS
from ..rc5.oracle import audit
from ..rc5.study import grade, CASES
from .. import execution
from . import VERSION
from .game import Session


def setup(seed, case, mode, budget):
    if case not in CASES:
        raise ValueError("Unknown case")
    t = generate(seed)
    sol = audit(t)
    if sol.issues():
        raise ValueError(f"Uncertified pair {sol.issues()}")
    return Session(t, case[0], budget, mode, sol.checkpoint(case))


def run(
    seed, case, mode="menu", budget=3, reply=None, bot=None, opening=0, label="manual", trial=1
):
    if not isinstance(label, str) or not label.strip() or type(trial) is not int or trial < 1:
        raise ValueError("Invalid label or trial")
    if bot is not None:
        from .bots import Bot, settings, HANDOFF

        if reply is not None:
            raise ValueError("A bot cannot also have an external reply function")

        if type(opening) is not int or not 0 <= opening < 400:
            raise ValueError("Opening must be in 0..399")
        if len(case) > 1 and bot not in HANDOFF:
            raise ValueError("No early boss request from 11F")
        budget, mode = settings(bot)
        player = Bot(bot, opening)
    elif reply is None:
        raise ValueError("Missing player")
    session = setup(seed, case, mode, budget)
    g = session.game
    records = []
    while g.status == "play":
        prompt = session.observation()
        cmd = reply(prompt) if reply is not None else player.choose(session.public())
        slot = SLOTS[len(g.path)]
        size = len(session.questions)
        accepted = session.submit(cmd)
        answer = session.questions[-1] if len(session.questions) > size else None
        records.append(
            dict(
                slot=slot,
                prompt_hash=digest(prompt),
                raw=cmd,
                accepted=accepted,
                answer=answer,
                after=g.state._asdict(),
                status=g.status,
            )
        )
        if len(records) > 2 * len(SLOTS) + 6:
            raise ValueError("Turn bound exceeded")
    result = grade(g, case)
    result.update(
        asks=len(session.asked), unused=budget - len(session.asked), actions=session.actions
    )
    log = dict(
        version=VERSION,
        seed=seed,
        board_hash=digest(asdict(g.t)),
        case=case,
        mode=mode,
        budget=budget,
        bot=bot,
        opening=opening,
        label=label,
        trial=trial,
        records=records,
        prefix=g.original,
        path=g.path,
        checks=g.checks,
        scores=result,
    )
    log["checksum"] = digest(log)
    return log


def verify(log):
    log = execution.native(log)
    if log["version"] != VERSION:
        raise ValueError("Wrong version")
    fields = ("seed", "case", "mode", "budget", "bot", "opening", "label", "trial")
    args = {k: log[k] for k in fields}
    if log["bot"] is None:
        it = iter(log["records"])

        def reply(_):
            record = next(it, None)
            if record is None:
                raise ValueError("Truncated log")
            return record["raw"]

        args["reply"] = reply
    # The first Effect runner kept the stock mode tag, but hashed Effect prompts.
    legacy = log.get("variant") == "menu-3-effect" and log["mode"] == "menu"
    if legacy:
        args["mode"] = "menu-effect"
    expected = run(**args)
    if legacy:
        expected.update(mode="menu", variant="menu-3-effect")
        del expected["checksum"]
        expected["checksum"] = digest(expected)
    if canonical(log) != canonical(expected):
        raise ValueError("Replay mismatch")
    return expected["scores"]


def report(logs):
    seen = set()
    groups = defaultdict(list)
    for log in logs:
        score = execution.report_score(log, verify)
        key = (
            log["label"],
            log["bot"],
            execution.condition(log),
            log["budget"],
            "self" if len(log["case"]) == 1 else "handoff",
            execution.identity(log),
        )
        item = (
            *key,
            log["seed"],
            log["case"],
            log["trial"],
            log["opening"] if log["bot"] else None,
        )
        if item in seen:
            raise ValueError("Duplicate run")
        seen.add(item)
        groups[key].append(score)
    return [
        dict(
            **execution.stats(k[5], rr),
            label=k[0],
            bot=k[1],
            mode=k[2],
            budget=k[3],
            track=k[4],
            runs=len(rr),
            wins=sum(r["result"] == "win" for r in rr),
            optimal=sum(r["optimal"] for r in rr),
            questions=sum(r["asks"] for r in rr),
            invalid=sum(r["invalid"] for r in rr),
            arrived=sum(r["reached_11"] for r in rr),
            direct=sum(r["direct"] for r in rr),
            rewound=sum(bool(r["rewind"]) for r in rr),
        )
        for k, rr in groups.items()
    ]
