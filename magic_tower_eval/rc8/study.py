"""Full games, tamper-evident replay and an offline check of the public design."""
from dataclasses import asdict

from .. import execution
from ..rc1.protocol import canonical, digest
from ..rc5 import engine, oracle
from . import VERSION
from .analysis import frontier, grade, solutions
from .cases import CASES, ORIGINAL, SIDE, TOWER
from .claude import validate as validate_claude
from .game import Session, receipts


def run(case, reply, *, actor="manual", bank=None):
    session = Session(case, bank)
    g = session.game
    records = []
    while g.status == "play":
        prompt = session.prompt()
        phase = session.phase
        slot = "11" if phase == "commit" else engine.SLOTS[len(g.path)]
        n = len(session.questions)
        raw = reply(prompt)
        ok = session.submit(raw)
        records.append(dict(slot=slot, phase=phase, prompt_hash=digest(prompt), raw=raw,
                            accepted=ok, answer=session.questions[-1] if len(session.questions) > n else None,
                            after=g.state._asdict(), receipts=receipts(g.path, session.rules), status=g.status))
    log = dict(version=bank.version if bank else VERSION, stage="game", seed=TOWER.seed,
               side=session.rules.side, barrier=TOWER.barrier,
               board_hash=digest(asdict(TOWER)), case=case, mode=session.task.card,
               track=session.task.track, budget=session.budget, actor=actor,
               records=records, prefix=g.original, path=g.path, scores=grade(session))
    if bank:
        log["bank"] = bank.fingerprint
    return dict(log, checksum=digest(log))


def reference(case, bank=None):
    """Privileged scripted control. Never a player run, even for a 1F opening."""
    task = (bank.cases if bank else CASES)[case]
    old = task.opening or ORIGINAL
    moves = []
    if not task.opening:
        moves.extend(("ASK DRUG WHEN", "ASK WATER FLOOR", "ASK MEDICINE WHEN"))
        moves.extend(filter(None, old))
    f = frontier(old, task.card, task.rules)
    prefix = min(f.optimal)
    path = solutions(task.rules).routes[prefix]
    if old == prefix:
        moves.append("KEEP")
    moves.extend(oracle.repair_commands(old, path))
    commands = iter(moves)
    return run(case, lambda _: next(commands), actor="reference", bank=bank)


def verify(log, bank=None):
    if not isinstance(log, dict) or log.get("version") != (bank.version if bank else VERSION):
        raise ValueError("Wrong RC8 version. Check the selected bank")
    if bank and log.get("bank") != bank.fingerprint:
        raise ValueError("Wrong RC8 bank")
    try:
        if "execution" in log:
            meta = log["execution"]
            if meta["source"] != "host" or meta["provider"] not in (*execution.RC8_CONTROLS, "manual"):
                raise ValueError("Unsupported RC8 host")
            if meta["provider"] == "anthropic":
                validate_claude(meta["model"], meta["effort"], meta["max_tokens"])
        base = execution.native(log, controls=execution.RC8_CONTROLS)
        if base["actor"] == "reference":
            rebuilt = reference(base["case"], bank)
        elif base["actor"] == "manual":
            it = iter(base["records"])
            rebuilt = run(base["case"], lambda _: next(it)["raw"], bank=bank)
        else:
            raise ValueError("Unknown RC8 actor")
    except (TypeError, KeyError, StopIteration, AttributeError, IndexError) as exc:
        raise ValueError("Malformed or incomplete RC8 game") from exc
    if canonical(base) != canonical(rebuilt):
        raise ValueError("RC8 replay mismatch")
    return rebuilt["scores"]


def certificate():
    """Audit each starting history and replay all optimal prefixes through the UI."""
    sol = solutions()
    cases = {}
    for case, task in CASES.items():
        old = task.opening or ORIGINAL
        f = frontier(old, task.card)
        log = reference(case)
        score = verify(log)
        if score["invalid"] or not score["optimal"]:
            raise ValueError(f"Unplayable reference for {case}")
        for prefix in f.optimal:
            path = sol.routes[prefix]
            player = Session(case)
            if not task.opening:
                for m in filter(None, old):
                    player.submit(m)
            if old == prefix:
                player.submit("KEEP")
            for m in oracle.repair_commands(old, path):
                if not player.submit(m):
                    raise ValueError(f"Illegal witness in {case}")
            if not grade(player)["optimal"]:
                raise ValueError(f"Suboptimal witness in {case}")
        cases[case] = dict(track=task.track, card=task.card,
                           prompt_hash=log["records"][0]["prompt_hash"],
                           original=score["original"], target_prefixes=len(f.target),
                           optimal_prefixes=len(f.optimal), first=score["best_commitments"],
                           edits=score["minimum_edits"], replay=score["minimum_replay"],
                           final=score["final"], hp=score["hp"], checksum=log["checksum"])
    return dict(version=VERSION, board_hash=digest(asdict(TOWER)), seed=TOWER.seed, side=SIDE,
                wins=sol.wins, winning_prefixes=len(sol.routes),
                leaves=oracle.audit(TOWER).terminals, cases=cases)
