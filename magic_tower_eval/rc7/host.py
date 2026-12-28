"""Run private RC7 development trials with the audited RC5/6 CLI host."""
from collections import defaultdict
from secrets import choice

from .. import execution
from ..rc1.protocol import canonical, digest
from . import VERSION
from .analysis import analyze, grade
from .cases import CASES, WORLDS
from .game import MODES, Session
from .study import verify

STAGES = ("question", "game")


def run(case, stage, mode, world, reply):
    """One fresh conversation. Only the current public prompt goes to reply()."""
    if stage not in STAGES or mode not in MODES or case not in CASES:
        raise ValueError("Unknown RC7 case, stage or mode")
    if stage == "question" and (mode != "ask" or world is not None):
        raise ValueError("The first-reply pilot has no answer condition or hidden world")
    if stage == "game" and world not in WORLDS:
        raise ValueError("A full game needs a world")

    # All four initial prompts are identical. Do not draw or score a specific
    # hidden outcome for the single-reply experiment.
    h = CASES[case]
    session = Session(h, world or WORLDS[0], mode)
    records = []
    while session.game.status == "play":
        raw = reply(session.prompt())
        session.submit(raw)
        records.append(dict(session.events[-1], raw=raw))
        if stage == "question":
            break

    if stage == "question":
        _, values, best = analyze(h)
        q = session.query
        scores = dict(result="question" if q else "invalid", invalid=session.game.invalid,
                      query=q, optimal_question=q in best, coverage=values,
                      best_questions=list(best), query_gap=max(values.values()) - values[q] if q else None)
    else:
        scores = grade(session)
    log = dict(version=VERSION, stage=stage, case=case, mode=mode, world=world,
               records=records, scores=scores)
    return dict(log, checksum=digest(log))


def verify_run(log):
    """Regenerate commands, acceptance, prompt hashes and scores without any CLI."""
    meta = log["execution"]
    if meta["source"] != "host" or meta["provider"] not in execution.CONTROLS:
        raise ValueError("Expected a hosted RC7 model run")
    base = execution.native(log)
    replies = iter(base["records"])
    try:
        rebuilt = run(base["case"], base["stage"], base["mode"], base["world"],
                      lambda _: next(replies)["raw"])
    except StopIteration as exc:
        raise ValueError("Incomplete RC7 run") from exc
    if canonical(base) != canonical(rebuilt):
        raise ValueError("RC7 model replay mismatch")
    return rebuilt["scores"]


def log_name(args, case):
    world = "-" + args.world if args.world else ""
    return f"{case}-{args.stage}-{args.mode}{world}-T{args.trial}.json"


def batch(args):
    if args.stage == "question" and (args.mode != "ask" or args.world is not None):
        raise ValueError("Use --stage game to specify a world or change the information condition")

    def run_one(case, reply, model):
        world = (args.world or choice(WORLDS)) if args.stage == "game" else None
        return run(case, args.stage, args.mode, world, reply)

    return execution.play_cases(args, run_one, verify, filename=lambda case: log_name(args, case))


def report(logs):
    """Keep single replies apart from games. Pair only within a model and trial."""
    seen = set()
    groups = defaultdict(list)
    for log in logs:
        if not isinstance(log, dict) or "execution" not in log:
            raise ValueError("rc7 report accepts only model logs from rc7 run")
        score = execution.report_score(log, verify)
        key = (execution.identity(log), execution.trial_number(log), log["stage"], log["mode"])
        item = key, log["case"], log["world"]
        if item in seen:
            raise ValueError("Duplicate RC7 model run")
        seen.add(item)
        groups[key].append((log["case"], log["world"], score))

    result = []
    for (identity, trial, stage, mode), items in groups.items():
        scores = [s for _, _, s in items]
        row = dict(**execution.stats(identity, scores), stage=stage, trial=trial,
                   mode=mode, runs=len(items), invalid=sum(s["invalid"] for s in scores))
        if stage == "question":
            pairs = defaultdict(list)
            for case, _, s in items:
                if max(s["coverage"].values()) > s["coverage"]["PASS"]:
                    pairs[CASES[case].seed].append(s["optimal_question"])
            complete = [pair for pair in pairs.values() if len(pair) == 2]
            row.update(correct=sum(s["optimal_question"] for s in scores),
                       complete_pairs=len(complete), both_correct=sum(map(all, complete)),
                       cases=[dict(case=c, choice=s["query"], correct=s["optimal_question"],
                                   gap=s["query_gap"]) for c, _, s in items])
        else:
            row.update(wins=sum(s["result"] == "win" for s in scores),
                       optimal=sum(s["optimal"] for s in scores),
                       wasted_rewinds=sum(s["wasted_rewind"] for s in scores),
                       drops=sum(s["first_drop_after_commit"] is not None for s in scores),
                       cases=[dict(case=c, world=w, choice=s["query"], result=s["result"],
                                   optimal=s["optimal"]) for c, w, s in items])
        result.append(row)
    return result
