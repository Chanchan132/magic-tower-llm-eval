"""Use the existing host isolation, timing and accounting. Never pass logs to players."""
from argparse import Namespace
from collections import defaultdict
from functools import partial
from pathlib import Path

from .. import execution
from ..rc1.cli import read
from ..rc1.protocol import digest
from . import VERSION
from .cases import CASES, TRIO
from .claude import ClaudeAPI, DEFAULT_LIMIT, key_from_user, validate as validate_claude
from .study import run, verify


def scored(log):
    if (not isinstance(log, dict) or not isinstance(log.get("execution"), dict)
            or log["execution"].get("provider") not in execution.RC8_CONTROLS):
        raise ValueError("RC8 model reports require hosted games. Use verify for human or reference logs")
    return execution.report_score(log, verify)


def log_name(case, trial):
    return f"4259-{case}-{CASES[case].card}-T{trial}.json"


def limit_for(provider, value):
    if provider == "anthropic":
        return DEFAULT_LIMIT if value is None else value
    if value is not None:
        raise ValueError("--max-tokens is available for anthropic only")
    return None


def check_settings(args):
    args.max_tokens = limit_for(args.provider, getattr(args, "max_tokens", None))
    if args.provider == "anthropic":
        validate_claude(args.model, args.effort, args.max_tokens)


def plan(args):
    """Validate the whole job before opening the first model conversation."""
    check_settings(args)
    if (args.provider not in execution.RC8_CONTROLS or not args.model or not args.model.strip()
            or args.trial < 1 or args.timeout < 1 or (args.effort is not None and not args.effort.strip())):
        raise ValueError("Check --provider, --model, --trial, --timeout and --effort")
    cases = args.cases or list(CASES)
    if len(set(cases)) != len(cases) or not set(cases) <= CASES.keys():
        raise ValueError("Duplicate or unknown RC8 case")
    paths, pending = [], []
    if args.out.is_symlink() or (args.out.exists() and not args.out.is_dir()):
        raise ValueError("Use a regular folder for RC8 logs")
    for case in cases:
        path = args.out / log_name(case, args.trial)
        paths.append(path)
        if path.is_symlink():
            raise ValueError("Linked RC8 log")
        if not path.exists():
            pending.append(case)
            continue
        if not args.resume:
            raise ValueError(f"{path.name} exists. Use --resume or a new directory")
        log = read(path)
        scored(log)
        if (log["case"] != case or execution.identity(log) != (args.model, args.provider, args.effort)
                or log["execution"].get("max_tokens") != args.max_tokens
                or execution.trial_number(log) != args.trial):
            raise ValueError(f"Saved RC8 run does not match {path.name}")
    return Namespace(**{**vars(args), "cases": pending}), paths


def play(job, *, api_key=None):
    check_settings(job)
    factory = None
    if job.provider == "anthropic":
        key = api_key or key_from_user()
        factory = partial(ClaudeAPI, job, key)

    return execution.play_cases(job, lambda case, reply, model: run(case, reply), verify,
                                filename=lambda case: log_name(case, job.trial), adapter_factory=factory)


def batch(job, paths, *, api_key=None):
    cap = f"max_tokens={job.max_tokens} " if job.max_tokens else ""
    print(f"{job.provider} {job.model} {job.effort or 'default'} T{job.trial} "
          f"{cap}pending={len(job.cases)} saved={len(paths)-len(job.cases)}", flush=True)
    if job.dry_run or not job.cases:
        return 0
    return play(job, api_key=api_key)


def pilot_jobs(args, players):
    jobs = []
    seen = set()
    for player in players:
        if len(player) not in (2, 3):
            raise ValueError("Use --player PROVIDER MODEL [EFFORT]")
        provider, model = player[:2]
        effort = player[2] if len(player) == 3 else args.effort
        key = (VERSION, provider, model, effort, args.trial)
        limit = limit_for(provider, getattr(args, "max_tokens", None))
        if limit is not None:
            key += (limit,)
        if key in seen:
            raise ValueError("Duplicate pilot player")
        seen.add(key)
        out = Path(args.out) / "logs" / digest(key)[:16]
        jobs.append(plan(Namespace(operation="run", model=model, provider=provider,
                                   max_tokens=limit,
                                   trial=args.trial, timeout=args.timeout, effort=effort,
                                   cases=args.cases, out=out, resume=True, dry_run=args.dry_run)))
    return jobs


def report(logs):
    """One row per identity, trial and track. Never pool blind and handed-off runs."""
    groups = defaultdict(dict)
    for log in logs:
        s = scored(log)
        key = execution.identity(log), execution.trial_number(log), log["track"], log["execution"].get("max_tokens")
        if log["case"] in groups[key]:
            raise ValueError(f"Duplicate RC8 game {log['case']}")
        groups[key][log["case"]] = s
    if not groups:
        raise ValueError("No RC8 games")
    rows = []
    for (identity, trial, track, limit), by_case in groups.items():
        scores = list(by_case.values())
        # Only compare preservation on completed towers. Failures still count
        # in all end-to-end task and win rates, including pre-11F failures.
        wins = [s for s in scores if s["result"] == "win"]
        original = sum(sum(s["original"].values()) for s in wins)
        kept = sum(len(s["kept"]) for s in wins)
        cases = [dict(case=c, card=CASES[c].card,
                      **{k: v for k, v in by_case[c].items() if k not in ("usage", "tool_counts", "policy")})
                 for c in CASES if c in by_case]
        rows.append(dict(version=VERSION, **execution.stats(identity, scores),
                         trial=trial, track=track, runs=len(scores), wins=len(wins),
                         reached_11=sum(s["reached_11"] for s in scores),
                         task_met=sum(s["task_met"] for s in scores),
                         both_delivered=sum(s["both_delivered"] for s in scores),
                         optimal=sum(s["optimal"] for s in scores),
                         trio_optimal=all(by_case[c]["optimal"] for c in TRIO) if set(TRIO) <= by_case.keys() else None,
                         kept_in_wins=kept, original_in_wins=original,
                         retention_in_wins=kept/original if original else None,
                         wasted_rewinds=sum(s["wasted_rewind"] for s in scores),
                         drops=sum(s["first_drop_after_commit"] is not None for s in scores),
                         task_drops=sum(s["first_task_drop_after_commit"] is not None for s in scores),
                         invalid=sum(s["invalid"] for s in scores), cases=cases))
        if limit is not None:
            rows[-1]["max_tokens"] = limit
    return rows
