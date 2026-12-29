"""Run private RC7 development trials with the audited RC5/6 CLI host."""
from collections import defaultdict
from math import sqrt
from secrets import choice

from .. import execution
from ..rc1.protocol import canonical, digest, strict_json
from . import VERSION
from .analysis import analyze, grade
from .cases import CASES, WORLDS
from .game import MODES, QUESTIONS, Session
from .study import verify

STAGES = ("question", "game")


def tower_interval(hits, n):
    """Descriptive 95% Wilson interval with one observation per complete tower."""
    z = 1.959963984540054
    p = hits / n
    center = p + z*z/(2*n)
    distance = z*sqrt((p*(1-p) + z*z/(4*n))/n)
    return [round((center + d) / (1 + z*z/n), 6) for d in (-distance, distance)]


def run(case, stage, mode, world, reply, bank=None):
    """One fresh conversation. Only the current public prompt goes to reply()."""
    book = bank.cases if bank else CASES
    if stage not in STAGES or mode not in MODES or case not in book:
        raise ValueError("Unknown RC7 case, stage or mode")
    if stage == "question" and (mode != "ask" or world is not None):
        raise ValueError("The first-reply pilot has no answer condition or hidden world")
    if stage == "game" and world not in WORLDS:
        raise ValueError("A full game needs a world")

    # All four initial prompts are identical. Do not draw or score a specific
    # hidden outcome for the single-reply experiment.
    h = book[case]
    session = Session(h, world or WORLDS[0], mode)
    records = []
    while session.game.status == "play":
        raw = reply(session.prompt())
        session.submit(raw)
        records.append(dict(session.events[-1], raw=raw))
        if stage == "question":
            break

    if stage == "question":
        if bank:
            values = bank.values[case]
            best = [q for q in QUESTIONS if values[q] == max(values.values())]
        else:
            _, values, best = analyze(h)
        q = session.query
        scores = dict(result="question" if q else "invalid", invalid=session.game.invalid,
                      query=q, optimal_question=q in best, coverage=values,
                      best_questions=list(best), query_gap=max(values.values()) - values[q] if q else None)
    else:
        scores = grade(session)
    log = dict(version=VERSION, stage=stage, case=case, mode=mode, world=world,
               records=records, scores=scores)
    if bank:
        log.update(version=bank.version, bank=bank.key)
    return dict(log, checksum=digest(log))


def verify_run(log, bank=None):
    """Regenerate commands, acceptance, prompt hashes and scores without any CLI."""
    meta = log["execution"]
    if meta["source"] != "host" or meta["provider"] not in execution.CONTROLS:
        raise ValueError("Expected a hosted RC7 model run")
    base = execution.native(log)
    replies = iter(base["records"])
    try:
        rebuilt = run(base["case"], base["stage"], base["mode"], base["world"],
                      lambda _: next(replies)["raw"], bank)
    except StopIteration as exc:
        raise ValueError("Incomplete RC7 run") from exc
    if canonical(base) != canonical(rebuilt):
        raise ValueError("RC7 model replay mismatch")
    return rebuilt["scores"]


def log_name(args, case):
    world = "-" + args.world if args.world else ""
    return f"{case}-{args.stage}-{args.mode}{world}-T{args.trial}.json"


def batch(args, bank=None):
    if args.stage == "question" and (args.mode != "ask" or args.world is not None):
        raise ValueError("Use --stage game to specify a world or change the information condition")
    book = bank.cases if bank else CASES
    if args.cases is None:
        if bank and args.stage == "game":
            raise ValueError("Select explicit --cases for private games")
        args.cases = list(book) if bank else ["H01", "H02"]
    if len(set(args.cases)) != len(args.cases) or not set(args.cases) <= book.keys():
        raise ValueError("Duplicate or unknown RC7 case")
    if bank and args.out.resolve() == args.bank.resolve():
        raise ValueError("Keep model logs separate from the private bank")

    def check(log):
        return verify(log, bank)

    pending = []
    for case in args.cases:
        path = args.out / log_name(args, case)
        if path.is_symlink():
            raise ValueError("Linked RC7 log")
        if not path.exists():
            pending.append(case)
            continue
        if not getattr(args, "resume", False):
            raise ValueError("Output exists. Use a new path or --resume")
        log = strict_json(path.read_text(encoding="utf8"))
        execution.report_score(log, check)
        if (execution.identity(log) != (args.model, args.provider, args.effort)
                or execution.trial_number(log) != args.trial or log["case"] != case
                or log["stage"] != args.stage or log["mode"] != args.mode
                or (args.world is not None and log["world"] != args.world)):
            raise ValueError("Mismatched saved RC7 log")
    if getattr(args, "dry_run", False):
        print(f"{bank.key if bank else VERSION} {args.stage} {args.mode} "
              f"pending={len(pending)} saved={len(args.cases)-len(pending)}")
        return 0
    args.cases = pending

    def run_one(case, reply, model):
        world = (args.world or choice(WORLDS)) if args.stage == "game" else None
        return run(case, args.stage, args.mode, world, reply, bank)

    return execution.play_cases(args, run_one, check, filename=lambda case: log_name(args, case))


def report(logs, bank=None):
    """Keep single replies apart from games. Pair only within a model and trial."""
    seen = set()
    book = bank.cases if bank else CASES
    groups = defaultdict(list)
    for log in logs:
        if not isinstance(log, dict) or "execution" not in log:
            raise ValueError("rc7 report accepts only model logs from rc7 run")
        score = execution.report_score(log, lambda item: verify(item, bank))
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
        if bank:
            row.update(version=bank.version, bank=bank.key)
        if stage == "question":
            pairs = defaultdict(list)
            for case, _, s in items:
                if max(s["coverage"].values()) > s["coverage"]["PASS"]:
                    pairs[book[case].seed].append(s["optimal_question"])
            complete = [pair for pair in pairs.values() if len(pair) == 2]
            if bank:
                row.update(expected_pairs=len(book)//4, switch_runs=sum(map(len, pairs.values())),
                           switch_correct=sum(map(sum, pairs.values())))
                if len(complete) == row["expected_pairs"] and complete:
                    row["both_correct_wilson95"] = tower_interval(sum(map(all, complete)), len(complete))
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
