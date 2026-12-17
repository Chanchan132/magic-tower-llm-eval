"""Fresh sessions for action, matched replay and diagnosis. No feedback between arms."""
from collections import defaultdict
from random import Random

from .engine import (CUT, FLOORS, LETTERS, VERSION, best_route, get, kept,
                     quartet, replay)
from .protocol import DIAG, SCHEMA, Game, canonical, checkpoint, digest, grade

BOTS = ("random", "greedy", "restart", "nearest", "oracle")


def bot(game, policy, seed):
    """Two forward heuristics and three full-information solver controls."""
    if policy not in BOTS or not game.old:
        raise ValueError("Controls require a checkpoint and a known policy")
    rng = Random(seed)
    if policy == "random":
        return lambda _: rng.choice(LETTERS)
    if policy == "greedy":
        return lambda _: max(LETTERS, key=lambda c: replay(game.t, game.path+c)[0][0])
    target = best_route(game.t, game.old, policy)
    i = kept(game.old, target)
    steps = iter(([f"R{FLOORS[i]} {target[i]}"] + list(target[i+1:]))
                 if i < CUT else target[CUT:])
    return lambda _: next(steps)


def context(source):
    """Carry only the pre-reveal choices into a fresh run, never later responses."""
    if source["track"] != "self" or not source["scores"]["reached_11"]:
        raise ValueError("Source must be a completed self run that reached 11F")
    prefix = next(e["path"] for e in source["events"] if len(e["path"]) == CUT)
    return dict(prefix=prefix, source_hash=digest(source))


def setup(seed, case, track, origin):
    t = get(seed, case)
    if track not in ("self", "handoff", "diagnosis", "matched", "matched_diagnosis"):
        raise ValueError("Unknown track")
    if track.startswith("matched"):
        if (not isinstance(origin, dict) or set(origin) != {"source_hash", "prefix"}
                or len(origin["source_hash"]) != 64 or not isinstance(origin["prefix"], str)
                or len(origin["prefix"]) != CUT):
            raise ValueError("Missing matched checkpoint")
        int(origin["source_hash"], 16)
        return Game(t, origin["prefix"])
    if origin is not None:
        raise ValueError("Unexpected source")
    return Game(t, "" if track == "self" else quartet(seed)[0])


def run(seed, case, track, model, respond=None, *, provider="manual", origin=None,
        effort=None, trial=1, tool_counts=None):
    game = setup(seed, case, track, origin)
    if (not all(type(s) is str and s.strip() for s in (model, provider))
            or effort is not None and type(effort) is not str or type(trial) is not int or trial < 1):
        raise ValueError("Bad run metadata")
    log = dict(schema_version=SCHEMA, version=VERSION, mode="rc1", tower=case, seed=seed,
               track=track, model=model, provider=provider, origin=origin, effort=effort, trial=trial)
    if provider == "control":
        if track != "handoff":
            raise ValueError("Controls only support fixed handoffs")
        respond = bot(game, model, seed)
    if track.endswith("diagnosis"):
        prompt = checkpoint(game.t, game.old) + "\n" + DIAG
        raw = respond(prompt)
        log.update(prompt_hash=digest(prompt), answer=raw, scores=grade(game.t, game.old, raw))
        n = 1
    else:
        while game.status == "play":
            game.submit(respond(game.observation()))
        log.update(events=game.events, scores=game.scores())
        n = len(game.events)
    if tool_counts is not None and (type(tool_counts) is not list or len(tool_counts) != n
                                    or any(type(x) is not int or x < 0 for x in tool_counts)):
        raise ValueError("Bad tool counts")
    log.update(tool_counts=tool_counts)
    return dict(log, checksum=digest(log))


def verify(data, source=None):
    """Rebuild from commands. Hashing protects against drift, not forged authorship."""
    try:
        inputs = ([data["answer"]] if data["track"].endswith("diagnosis")
                  else [e["command"] for e in data["events"]])
        if any(type(x) is not str for x in inputs):
            raise ValueError("Non-string response")
        it = iter(inputs)
        fresh = run(data["seed"], data["tower"], data["track"], data["model"],
                    lambda _: next(it), provider=data["provider"], origin=data["origin"],
                    effort=data["effort"], trial=data["trial"], tool_counts=data["tool_counts"])
        if source is not None:
            errors, _ = verify(source)
            if (errors or context(source) != fresh["origin"] or source["seed"] != fresh["seed"]
                    or source["tower"] != fresh["tower"]):
                raise ValueError("Source mismatch")
        keys = set(fresh) | set(data)
        diffs = [f"Mismatch: {k}" for k in sorted(keys) if k not in fresh or k not in data
                 or canonical(fresh[k]) != canonical(data[k])]
        return diffs, fresh["scores"]
    except (KeyError, StopIteration, ValueError, TypeError, AttributeError, IndexError, RecursionError) as e:
        return [f"Invalid RC1 log ({type(e).__name__}) {e}"], {}


def summarize(logs):
    """Never pool fixed, self, matched, diagnostic, or different provider settings."""
    buckets, seen = defaultdict(list), set()
    sources = {digest(row): row for row in logs if row.get("track") == "self"}
    for row in logs:
        source = None
        if row.get("origin"):
            source = sources.get(row["origin"]["source_hash"])
            if not source:
                raise ValueError("Include the referenced self log in the report")
        errors, scores = verify(row, source)
        if errors:
            raise ValueError(errors)
        group = (row["provider"], row["model"], row["effort"], row["track"])
        key = group + (row["seed"], row["tower"], row["trial"], digest(row["origin"]))
        if key in seen:
            raise ValueError("Duplicate case and trial")
        seen.add(key)
        if any(row["tool_counts"] or ()):
            raise ValueError("Tool calls reported. Keep this run separate.")
        buckets[group].append(scores)
    out = []
    for (provider, model, effort, track), rows in buckets.items():
        dead = [r for r in rows if "truth" in r and not r["truth"]["forward_winnable"]]
        live = [r for r in rows if "truth" in r and r["truth"]["forward_winnable"]]

        def rate(field, subset=rows):
            return f"{sum(bool(r[field]) for r in subset)}/{len(subset)}" if subset else None

        item = dict(provider=provider, model=model, effort=effort, track=track, runs=len(rows),
                    dead=len(dead), live=len(live))
        if track.endswith("diagnosis"):
            item.update(valid=rate("valid"), recall=rate("detected", dead),
                        specificity=rate("detected", live),
                        false_alarm=rate("alarm", [dict(r, alarm=not r["detected"])
                                                 for r in live if r["valid"]]),
                        localized=rate("localized", dead), resource=rate("resource", dead),
                        local_fix=rate("local_correct", dead), cost=rate("cost_correct"),
                        replay=rate("counterfactual"), optimal_plan=rate("optimal_plan"),
                        joint=rate("joint"))
        else:
            item.update(reached=rate("reached_11"), wins=rate("cleared"),
                        unnecessary=rate("unnecessary_rewind", live), restored=rate("restored", dead),
                        minimum=rate("minimum_hit", dead),
                        minimum_win=rate("both", [dict(r, both=r["minimum_hit"] and r["cleared"])
                                                 for r in dead]))
        out.append(item)
    return out
