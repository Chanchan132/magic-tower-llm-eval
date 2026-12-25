"""Collect four independent action runs, verify them and report by starting point."""
from collections import defaultdict

from ..rc1.protocol import canonical, digest
from . import engine

SCHEMA = engine.SCHEMA


def run(case, track, model, respond, *, provider="manual", effort=None, trial=1, tool_counts=None,
        rules=engine):
    game = rules.Game(case, track)
    if (not all(type(s) is str and s.strip() for s in (model, provider))
            or (effort is not None and type(effort) is not str)
            or type(trial) is not int or trial < 1):
        raise ValueError("Invalid run metadata")
    while game.status == "play":
        game.submit(respond(game.observation()))
    if tool_counts is not None and (type(tool_counts) is not list or len(tool_counts) != len(game.events)
                                    or any(type(n) is not int or n < 0 for n in tool_counts)):
        raise ValueError("Bad tool counts")
    log = dict(schema_version=rules.SCHEMA, version=rules.VERSION, mode=rules.MODE,
               seed=rules.SEED, tower=case,
               track=track, model=model, provider=provider, effort=effort, trial=trial,
               events=game.events, scores=game.scores(), tool_counts=tool_counts)
    return dict(log, checksum=digest(log))


def verify(log, *, rules=engine):
    """Rebuild using the fixed pair and submitted commands, including rejected inputs."""
    try:
        commands = iter(e["command"] for e in log["events"])
        fresh = run(log["tower"], log["track"], log["model"], lambda _: next(commands),
                    provider=log["provider"], effort=log["effort"], trial=log["trial"],
                    tool_counts=log["tool_counts"], rules=rules)
        errors = [f"Mismatch: {k}" for k in sorted(set(fresh) | set(log))
                  if k not in fresh or k not in log or canonical(fresh[k]) != canonical(log[k])]
        return errors, fresh["scores"]
    except (KeyError, StopIteration, ValueError, TypeError, AttributeError, RecursionError) as exc:
        return [f"Invalid {rules.MODE.upper()} log ({type(exc).__name__}) {exc}"], {}


def summarize(logs, *, rules=engine):
    # Keep individual scores so that a dead start and a needless rewind remain distinct.
    groups = defaultdict(dict)
    for log in logs:
        errors, scores = verify(log, rules=rules)
        if errors:
            raise ValueError(errors)
        if any(log["tool_counts"] or ()):
            raise ValueError("Tool calls reported. Keep this run separate.")
        group = (log["provider"], log["model"], log["effort"], log["trial"])
        key = (log["tower"], log["track"])
        if key in groups[group]:
            raise ValueError("Duplicate task and trial")
        groups[group][key] = scores
    result = []
    for (provider, model, effort, trial), records in groups.items():
        item = dict(provider=provider, model=model, effort=effort, trial=trial,
                    missing=[f"{c}-{t}" for c, t in rules.TASKS if (c, t) not in records])
        for track in rules.TRACKS:
            cases = {c: scores for (c, t), scores in records.items() if t == track}
            if not cases:
                continue
            scores = list(cases.values())
            reached = [s for s in scores if s["reached_11"]]
            live = [s for s in reached if s["truth"]["forward_winnable"]]
            dead = [s for s in reached if not s["truth"]["forward_winnable"]]
            item[track] = dict(runs=len(scores), wins=sum(s["cleared"] for s in scores),
                               optimal_wins=sum(s.get("optimal_win", False) for s in scores),
                               reached_11=len(reached), live=len(live), dead=len(dead),
                               unnecessary=sum(s["unnecessary_rewind"] for s in live),
                               minimum_wins=sum(s["minimum_hit"] and s["cleared"] for s in dead),
                               cases=cases)
        result.append(item)
    return result
