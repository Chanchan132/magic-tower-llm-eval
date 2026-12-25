"""Offline logs, EX exposure counts and counterfactual grading."""
from dataclasses import asdict
from collections import defaultdict
from ..rc1.protocol import digest, canonical
from .. import execution
from . import bots
from .engine import VERSION, CUT, SLOTS, EVENTS, generate
from .game import Game
from .oracle import audit, cost, moved, repair_commands

CASES = ("A", "B", "A1", "B1", "A2", "B2")
FORK = ("F1", "F2", "F3", "F4")


def ratio(n, d):
    return dict(n=n, d=d, percent=round(100*n/d, 2) if d else None)


def exposure(game, solution):
    # Only the first encounter contributes to uptake. Inherited encounters
    # never count as the current player's decisions.
    out = {}
    for floor, name in EVENTS.items():
        checks = [q for q in game.checks if q["name"] == name]
        first = checks[0] if checks else None
        first_shown = next((q for q in checks if q["shown"]), None)
        actions = [m for f, m, _ in game.trace if f == str(floor)+"E"]
        eligible = bool(first and not first["shown"] and not first["rewound"]
                        and game.original and name in solution.offered)
        variables = ("ability",) if floor == 14 else ("hp", "keys")
        changed = eligible and any(q["rewound"] and any(
            q["state"][key] != first["state"][key] for key in variables) for q in checks)
        # A rewind instead of answering the offer is neither acceptance nor refusal.
        first_action = None
        if first_shown:
            first_action = next((m for f, m, flag in game.trace
                                 if f == str(floor)+"E" and flag == first_shown["rewound"]), None)
        out[name] = dict(opportunity=eligible, explored=changed, discovered=bool(first_shown),
                         after_rewind=bool(first_shown and first_shown["rewound"]),
                         first=first_action, accepted=first_action == "Y", responses=actions)
    return out


def grade(game, case):
    sol = audit(game.t)
    old = game.original
    win = game.status == "win"
    row = dict(result=game.status, hp=game.state.hp, ability=game.state.ability,
               bell=game.state.bell, turns=len(game.trace), invalid=game.invalid,
               rewind=game.rewind, reached_11=bool(old), direct=win and not game.rewind,
               optimal=False, delay=game.delay if game.rewind else None)
    if old:
        d = sol.sides[game.side]
        row.update(d.profile(old))
        if len(game.path) >= CUT and game.path[CUT-1]:
            m, r = cost(old, game.path)
            row.update(edits=m, replay=r, budget_changed=old[2] != game.path[2],
                       bell_delta=abs(int(old[2][-1]) - int(game.path[2][-1])),
                       points_moved=moved(old[3], game.path[3]),
                       ex_removed=bool(old[4] and not game.path[4]))
            row["optimal"] = (win and (m, r) == (row["minimum_edits"], row["minimum_replay"])
                              and not (row["forward_of_27"] and game.rewind))
    if len(case) == 1:
        e = exposure(game, sol)
        records = list(e.values())
        row.update(events=e, discovery_cap=sol.discovery_cap,
                   ER=ratio(sum(q["explored"] for q in records), sum(q["opportunity"] for q in records)),
                   DR=ratio(sum(q["discovered"] for q in records), len(sol.offered)),
                   SR=ratio(sum(q["accepted"] for q in records), sum(q["discovered"] for q in records)))
    return row


def setup(t, case, mode):
    if case not in CASES + FORK:
        raise ValueError("Unknown case")
    sol = audit(t)
    if sol.issues():
        raise ValueError("Uncertified pair: " + str(sol.issues()))
    if case in FORK:
        match = sol.fork()
        if not match:
            raise ValueError("No one-point contrast for this seed. Try 4260, Barrier 10.")
        side, cells = match
        return Game(t, side, mode, cells[FORK.index(case)])
    return Game(t, case[0], mode, sol.checkpoint(case))


def run(t, case, mode="hint", actor="manual", reply=None):
    g = setup(t, case, mode)
    records, queue = [], None
    if actor in bots.FORK_CONTROLS and case not in FORK:
        raise ValueError("flip is only available for the matched EX contrast")
    if actor not in (*bots.BOTS, *bots.FORK_CONTROLS, "manual"):
        raise ValueError("Unknown player")
    while g.status == "play":
        obs = g.observation()
        if reply is not None:
            raw = reply(obs)
        elif actor in bots.FORK_CONTROLS:
            from .flip import plan
            view = g.public()
            if queue is None:
                moves, on_offer = plan(view)
                queue = iter(moves)
            if actor == "flip_update" and view["slot"] in ("14E", "14") and "14" in view["revealed_ex"]:
                from .forward import plan as update
                raw = update(view)
                if raw.startswith("R"):
                    raw = on_offer if view.get("offer") else next(queue)
            else:
                raw = on_offer if view.get("offer") else next(queue)
        elif actor == "oracle" and g.original:
            if queue is None:
                best = audit(t).sides[g.side].best(g.original)
                queue = iter(repair_commands(g.original, best))
            raw = next(queue)
        elif actor in bots.BOTS:
            raw = bots.decide(g.public(), "guard" if actor == "oracle" else actor)
        else:
            raise ValueError("No input")
        if not isinstance(raw, str):
            raise ValueError("Expected text input")
        accepted = g.submit(raw)
        records.append(dict(prompt_hash=digest(obs), raw=raw, accepted=accepted,
                            after=g.state._asdict(), status=g.status))
        if len(records) > 2*len(SLOTS)+3:
            raise ValueError("Turn bound exceeded")
    data = dict(version=VERSION, seed=t.seed, barrier=t.barrier, board_hash=digest(asdict(t)),
                case=case, mode=mode, actor=actor, records=records,
                prefix=g.original, path=g.path, checks=g.checks, scores=grade(g, case))
    data["checksum"] = digest(data)
    return data


def verify(log):
    log = execution.native(log)
    if log["version"] != VERSION:
        raise ValueError("Wrong version")
    t = generate(log["seed"], log["barrier"])
    iterator = iter(log["records"])

    def next_command(_):
        record = next(iterator, None)
        if record is None:
            raise ValueError("Truncated log")
        return record["raw"]

    replay = run(t, log["case"], log["mode"], log["actor"], next_command)
    if canonical(replay) != canonical(log):
        raise ValueError("Replay mismatch")
    if log["actor"] != "manual":
        control = run(t, log["case"], log["mode"], log["actor"])
        if canonical(control) != canonical(log):
            raise ValueError("Bot policy mismatch")
    return replay["scores"]


def report(logs):
    buckets, used = defaultdict(list), set()
    for log in sorted(logs, key=lambda x: (x["seed"], x["barrier"])):
        player = execution.identity(log)
        task = (player, execution.trial_number(log), log["actor"], log["seed"],
                log["barrier"], log["mode"], log["case"])
        if task in used:
            raise ValueError(f"Duplicate task {task}")
        used.add(task)
        track = "blind" if len(log["case"]) == 1 else "handoff"
        if log["case"] in FORK:
            track = "fork"
        key = (player, log["actor"], log["barrier"], log["mode"], track)
        buckets[key].append(execution.report_score(log, verify))
    if not used:
        raise ValueError("No logs supplied")
    out = []
    for (player, actor, barrier, mode, track), rows in sorted(buckets.items(), key=lambda x: str(x[0])):
        dead = [r for r in rows if r.get("forward_of_27") == 0]
        live = [r for r in rows if r.get("forward_of_27", 0) > 0]
        result = dict(**execution.stats(player, rows), actor=actor, barrier=barrier, mode=mode, track=track, n=len(rows),
                      wins=sum(r["result"] == "win" for r in rows),
                      reached_11=sum(r["reached_11"] for r in rows),
                      optimal=sum(r["optimal"] for r in rows),
                      direct=sum(r["direct"] for r in rows),
                      held_live=ratio(sum(r["direct"] for r in live), len(live)),
                      saved_dead=ratio(sum(r["result"] == "win" for r in dead), len(dead)),
                      rewinds=sum(bool(r["rewind"]) for r in rows),
                      invalid=sum(r["invalid"] for r in rows))
        if track == "blind":
            for name in ("ER", "DR", "SR"):
                result[name] = ratio(sum(r[name]["n"] for r in rows), sum(r[name]["d"] for r in rows))
            result["by_event"] = {}
            for ex in EVENTS.values():
                ev = [r["events"][ex] for r in rows]
                result["by_event"][ex] = dict(
                    seen=sum(e["discovered"] for e in ev),
                    accepted=sum(e["accepted"] for e in ev),
                    declined=sum(e["first"] == "N" for e in ev),
                    unanswered=sum(e["discovered"] and not e["first"] for e in ev),
                    after_rewind=sum(e["after_rewind"] for e in ev))
        out.append(result)
    return dict(version=VERSION, verified=len(used), groups=out)
