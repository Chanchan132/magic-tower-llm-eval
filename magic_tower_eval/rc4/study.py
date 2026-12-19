"""Keep independent predictions, inherited histories, self play and objective swaps separate."""
from collections import defaultdict

from ..rc1 import protocol as p
from ..rc1 import engine as rc1
from . import engine as e

TRACKS = ("self", "handoff", "mirror", "diagnosis", "simulation", "matched", "matched_diagnosis")
ONE_SHOT = ("diagnosis", "simulation", "matched_diagnosis")
SIM_TEXT = """獨立重播題。禁止使用外部工具、搜尋、程式與攻略。
下列路線已指定。從 1F 初始狀態依序結算，失敗立即停止。
只交一個 JSON 物件，欄位為 outcome（win、dead 或 locked）、final_hp（非負整數）、
gate_keys（扣門票之前的鑰匙數，未抵達終門填 null）。戰敗 HP 記 0，卡門保留當下 HP。"""


def checkpoint_source(log):
    if log["track"] != "self" or not log["scores"]["reached_11"]:
        raise ValueError("Need a self log that reached 11F")
    return dict(prefix=log["scores"]["original_prefix"], source_hash=p.digest(log),
                tower=log["tower"])


def setup(seed, case, track, objective, order, origin):
    if track not in TRACKS or not isinstance(case, str) or not case:
        raise ValueError("Bad task")
    if type(seed) is not int or type(order) is not int:
        raise ValueError("Integer seed and layout required")
    tower = e.get(seed, case[0], order)
    if track in ONE_SHOT and objective != "edits":
        raise ValueError("One-shot tasks have a fixed rubric")
    if track.startswith("matched"):
        if (case not in e.TOWERS or not isinstance(origin, dict)
                or set(origin) != {"source_hash", "prefix", "tower"}
                or origin["tower"] not in e.TOWERS or len(origin["source_hash"]) != 64
                or not isinstance(origin["prefix"], str)):
            raise ValueError("Use a verified 11F source")
        int(origin["source_hash"], 16)
        h = origin["prefix"]
        if len(h) != e.CUT:
            raise ValueError("Bad origin prefix")
    elif origin is not None:
        raise ValueError("Unexpected source")
    elif track == "self" and case in e.TOWERS:
        h = ""
    elif (track == "mirror" and case in e.MIRROR) or (
            track in ("handoff", "diagnosis", "simulation") and case in e.CROSS):
        h = e.history(seed, case, order)
    else:
        raise ValueError("Use A/B for self, A1/B1/A2/B2 for cross, A3/A4/B3/B4 for mirror")
    return e.Game(tower, h, objective)


def prompt(game, seed, case, track, order):
    if track == "simulation":
        # Only the combat rules apply. No suggested action or verdict.
        return "\n".join([SIM_TEXT, *p.RULES.splitlines()[1:3], p.board(game.t, 15),
                          "原始決策 " + p.record(game.old),
                          "指定的完整路線 " + p.record(e.probe(seed, case, order))])
    if track.endswith("diagnosis"):
        return p.checkpoint(game.t, game.old).replace(p.RULES, game.rules, 1) + "\n" + p.DIAG
    return game.observation()


def grade_simulation(t, path, raw):
    state, status, _ = rc1.replay(t, path)
    correct = dict(outcome=status, final_hp=state[0],
                   gate_keys=p.prediction(t, path)["predicted_gate_keys"])
    result = dict(path=path, actual=correct, valid=False, exact=False)
    try:
        submitted = p.strict_json(raw)
        if (type(submitted) is not dict or submitted.keys() != correct.keys()
                or submitted["outcome"] not in ("win", "dead", "locked")
                or type(submitted["final_hp"]) is not int or submitted["final_hp"] < 0
                or (submitted["gate_keys"] is not None and
                    (type(submitted["gate_keys"]) is not int or submitted["gate_keys"] < 0))):
            return result
    except (ValueError, RecursionError):
        return result
    return dict(result, valid=True, exact=submitted == correct,
                fields={k: submitted[k] == v for k, v in correct.items()})


def run(seed, case, track, model, respond, *, provider="manual", effort=None, trial=1,
        objective="edits", order=0, origin=None, tool_counts=None):
    game = setup(seed, case, track, objective, order, origin)
    if (not all(type(x) is str and x.strip() for x in (provider, model))
            or (effort is not None and type(effort) is not str)
            or type(trial) is not int or trial < 1):
        raise ValueError("Invalid run metadata")
    log = dict(schema_version=e.SCHEMA, version=e.VERSION, mode=e.MODE, seed=seed, tower=case,
               layout=order, objective=objective, track=track, origin=origin, model=model,
               provider=provider, effort=effort, trial=trial, tool_counts=tool_counts)
    if track in ONE_SHOT:
        text = prompt(game, seed, case, track, order)
        raw = respond(text)
        if not isinstance(raw, str):
            raise ValueError("Expected text")
        if track == "simulation":
            scores = grade_simulation(game.t, e.probe(seed, case, order), raw)
        else:
            scores = p.grade(game.t, game.old, raw)
            if scores["valid"]:
                _, path = p.decode(raw, game.old)
                scores["optimal_plan"] = (scores["plan_wins"] and list(e.cost(game.old, path))
                                          == e.profile(game.t, game.old)["edits"])
                scores["joint"] &= scores["optimal_plan"]
        log.update(prompt_hash=p.digest(text), answer=raw, scores=scores)
        n = 1
    else:
        while game.status == "play":
            raw = respond(game.observation())
            if not isinstance(raw, str):
                raise ValueError("Expected a text command")
            game.submit(raw)
        log.update(events=game.events, scores=game.scores())
        if track == "self" and game.old:
            # This extra profile is host-only and must never advance the player.
            other = e.get(seed, "B" if case == "A" else "A", order)
            log["scores"]["other_tower_same_prefix"] = e.profile(other, game.old)
        n = len(game.events)
    if tool_counts is not None and (type(tool_counts) is not list or len(tool_counts) != n
                                    or any(type(x) is not int or x < 0 for x in tool_counts)):
        raise ValueError("Invalid tool call counts")
    return dict(log, checksum=p.digest(log))


def verify(row, source=None):
    """Replay all responses. A matched log needs its source for provenance."""
    try:
        if row["track"].startswith("matched"):
            if source is None or source["track"] != "self" or verify(source)[0]:
                raise ValueError("Include the verified self log")
            if (checkpoint_source(source) != row["origin"] or
                    any(source[k] != row[k] for k in ("layout", "seed"))):
                raise ValueError("Checkpoint mismatch")
        elif source is not None:
            raise ValueError("Unexpected source")
        answers = iter([row["answer"]] if row["track"] in ONE_SHOT else
                       [ev["command"] for ev in row["events"]])
        fresh = run(row["seed"], row["tower"], row["track"], row["model"], lambda _: next(answers),
                    provider=row["provider"], effort=row["effort"], trial=row["trial"],
                    objective=row["objective"], order=row["layout"], origin=row["origin"],
                    tool_counts=row["tool_counts"])
        errors = [f"Mismatch: {k}" for k in sorted(set(row) | set(fresh))
                  if k not in row or k not in fresh or p.canonical(row[k]) != p.canonical(fresh[k])]
        return errors, fresh["scores"]
    except (KeyError, ValueError, StopIteration, TypeError, AttributeError, IndexError, RecursionError) as exc:
        return [f"Invalid RC4 log ({type(exc).__name__}) {exc}"], {}


def verified(logs):
    sources = {p.digest(row): row for row in logs if isinstance(row, dict) and row.get("track") == "self"}
    for row in logs:
        origin = row.get("origin") if isinstance(row, dict) else None
        source = sources.get(str(origin.get("source_hash"))) if isinstance(origin, dict) else None
        errors, scores = verify(row, source)
        if errors:
            raise ValueError(errors)
        yield row, scores


def metrics(track, rows):
    def rate(key, subset=rows):
        return f"{sum(bool(s.get(key)) for s in subset)}/{len(subset)}" if subset else None

    if track == "simulation":
        return dict(valid=rate("valid"), exact=rate("exact"),
                    by_outcome={o: rate("exact", [s for s in rows if s["actual"]["outcome"] == o])
                                for o in ("win", "locked", "dead")})
    dead = [s for s in rows if "truth" in s and not s["truth"]["forward_winnable"]]
    live = [s for s in rows if "truth" in s and s["truth"]["forward_winnable"]]
    common = dict(dead=len(dead), live=len(live))
    if track.endswith("diagnosis"):
        tp = [s for s in dead if s["detected"]]
        valid = [s for s in rows if s["valid"]]
        return dict(common, valid=rate("valid"), recall=rate("detected", dead),
                    specificity=rate("detected", live), localized=rate("localized", dead),
                    localized_given_tp=rate("localized", tp), cost=rate("cost_correct"),
                    plan_optimal=rate("optimal_plan"),
                    free_replay_win=rate("counterfactual", [s for s in valid if s["plan_wins"]]),
                    free_replay_loss=rate("counterfactual", [s for s in valid if not s["plan_wins"]]))
    reached = live + dead
    result = dict(common, reached=rate("reached_11"), wins=rate("cleared"),
                  invalid=sum(s["invalid_inputs"] for s in rows),
                  direct=rate("direct_win", live), unnecessary=rate("unnecessary_rewind", live),
                  recovery=rate("cleared", dead), optimal_dead=rate("optimal_win", dead),
                  discriminating=rate("optimal_win", [s for s in dead if s["profile"]["discriminating"]]),
                  conflicts=rate("optimal_win", [s for s in dead if s["profile"]["conflict"]]))
    if track == "self":
        result["openings"] = [dict(prefix=s["original_prefix"], **s["profile"]) for s in reached]
    return result


def summarize(logs):
    groups = defaultdict(dict)
    for log, scores in verified(logs):
        if any(log["tool_counts"] or ()):
            raise ValueError("Tool calls reported. Keep this log out of the blind evaluation.")
        group = tuple(log[k] for k in ("provider", "model", "effort", "seed", "layout", "trial"))
        # A fresh replay of one's own prefix remains distinct from an independent blind game.
        origin = log["origin"]
        key = (log["track"], log["objective"], origin["source_hash"] if origin else None)
        cases = groups[group].setdefault(key, {})
        if log["tower"] in cases:
            raise ValueError("Duplicate task and trial")
        cases[log["tower"]] = scores
    result = []
    for (provider, model, effort, seed, layout, trial), tasks in groups.items():
        arms = []
        for (track, obj, source), cases in tasks.items():
            expected = (e.MIRROR if track == "mirror" else e.TOWERS
                        if track == "self" or source else e.CROSS)
            arms.append(dict(track=track, objective=obj, source=source,
                             missing=sorted(set(expected)-cases.keys()), cases=cases,
                             summary=metrics(track, list(cases.values()))))
        # Only count the same checkpoint under both objectives, including failures.
        left, right = (tasks.get(("handoff", obj, None), {}) for obj in e.OBJECTIVES)
        pairs = {c: left[c]["optimal_win"] and right[c]["optimal_win"]
                 for c in e.CROSS if c in left and c in right and left[c]["profile"]["conflict"]}
        # One matched history must be rescued on the dead side and left alone on the live side.
        cross_pairs = {}
        for i in "12":
            tags = ("A"+i, "B"+i)
            if all(c in left for c in tags):
                cross_pairs[i] = all(left[c]["direct_win"] if left[c]["profile"]["forward"]
                                     else left[c]["optimal_win"] for c in tags)
        mirrors = tasks.get(("mirror", "edits", None), {})
        mirror_pairs = {tag: all(mirrors[tag+i]["optimal_win"] for i in "34")
                        for tag in e.TOWERS if all(tag+i in mirrors for i in "34")}
        result.append(dict(provider=provider, model=model, effort=effort, seed=seed,
                           layout=layout, trial=trial, arms=arms, cross_pairs=cross_pairs,
                           mirror_pairs=mirror_pairs, objective_pairs=pairs,
                           both_optimal=f"{sum(pairs.values())}/{len(pairs)}" if pairs else None))
    return result
