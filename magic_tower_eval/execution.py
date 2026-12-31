"""Model host for RC5–RC8. No host fields enter the player observation."""
from collections import Counter
from math import isfinite
from pathlib import Path

from .rc1.protocol import digest

SCHEMA = "magic-tower-execution-v1"
CONTROLS = {
    "codex_cli": "read-only+disable-features+ignore-config-and-rules+event-audit",
    "agy_cli": "permissions-deny+event-audit;search_web-not-blocked",
    "claude_code_cli": "empty-tool-list+isolated-settings+event-audit",
}
# Only RC8 opts into direct API runs. Keep legacy providers and envelopes stable.
RC8_CONTROLS = {**CONTROLS, "anthropic": "messages-api+no-tools+event-audit"}
# Only numeric usage metrics. Never copy tool arguments, paths or session IDs.
USAGE_KEYS = {
    "input_tokens", "output_tokens", "reasoning_tokens", "reasoning_output_tokens",
    "thinking_tokens", "cached_input_tokens", "cache_read_input_tokens",
    "cache_creation_input_tokens", "total_tokens", "total_cost_usd",
    "prompt_tokens", "completion_tokens", "thoughts_token_count",
    "inputTokens", "outputTokens", "thinkingTokens", "totalTokens",
}


def number(x):
    return type(x) is int and x >= 0


def usage_metrics(raw):
    return {key: value for key, value in raw.items() if key in USAGE_KEYS and
            (number(value) or (key == "total_cost_usd" and type(value) is float
                               and isfinite(value) and value >= 0))} or None


def player_options(parser, *, controls=CONTROLS):
    parser.add_argument("--provider", choices=tuple(controls))
    parser.add_argument("--model", "--label")
    parser.add_argument("--effort", "--reasoning-effort")
    parser.add_argument("--trial", type=int, default=1)
    parser.add_argument("--timeout", type=int, default=1800, help="Timeout per reply, seconds")


def add_run(commands, main, cases, modes, default, rc):
    p = commands.add_parser("run", help="Run a fresh provider conversation per case")
    p.set_defaults(func=main)
    p.add_argument("--cases", nargs="+", choices=cases, default=["A", "B"])
    p.add_argument("--mode", choices=modes, default=default)
    p.add_argument("--seed", type=int, default=4259)
    p.add_argument("--out", type=Path, required=True, help="New log files in this directory")
    if rc == 5:
        p.add_argument("--barrier", type=int, choices=(8, 10), default=10)
    else:
        p.add_argument("--budget", type=int, choices=range(4))
    player_options(p)


def attach(log, provider, model, effort, trial, turns=None, timeout=None, source="host", *, max_tokens=None):
    meta = dict(schema_version=SCHEMA, source=source, provider=provider, model=model, effort=effort,
                trial=trial, timeout_s=timeout, tool_policy=RC8_CONTROLS.get(provider) if source == "host" else None,
                turns=turns, game_checksum=log["checksum"])
    if provider == "anthropic":
        meta["max_tokens"] = max_tokens
    result = dict(log, execution=meta)
    del result["checksum"]
    return dict(result, checksum=digest(result))


def native(log, *, controls=CONTROLS):
    """Validate the optional envelope before checking the unmodified native checksum."""
    if "execution" not in log:
        return log
    meta = log["execution"]
    source = meta["source"]
    provider, model, trial = meta["provider"], meta["model"], meta["trial"]
    effort, turns, timeout = meta["effort"], meta["turns"], meta["timeout_s"]
    base = {k: v for k, v in log.items() if k != "execution"}
    base["checksum"] = meta["game_checksum"]
    valid_trial = number(trial) and trial > 0
    if (source not in ("host", "legacy-sidecar", "public-4259")
            or (provider is None) != (source == "public-4259")
            or not isinstance(model, str) or not model.strip()
            or (effort is not None and (not isinstance(effort, str) or not effort.strip()))
            or provider not in (*controls, "manual", None)
            or not (valid_trial or (provider is None and trial is None))
            or log.get("actor", "manual") != "manual" or log.get("bot") is not None
            or log.get("label", model) != model or log.get("trial", trial) != trial):
        raise ValueError("Bad player identity")
    if provider in controls:
        valid_timeout = timeout is None if source == "legacy-sidecar" else number(timeout) and timeout > 0
        if not valid_timeout or not isinstance(turns, list) or len(turns) != len(log["records"]):
            raise ValueError("Incomplete execution metadata")
        for turn in turns:
            if (set(turn) != {"elapsed_ms", "tool_count", "usage"}
                    or not number(turn["elapsed_ms"]) or not number(turn["tool_count"])
                    or (turn["usage"] is not None and (not isinstance(turn["usage"], dict)
                        or usage_metrics(turn["usage"]) != turn["usage"]))):
                raise ValueError("Invalid turn telemetry")
    elif turns is not None or timeout is not None:
        raise ValueError("Unexpected provider telemetry")
    expected = attach(base, provider, model, effort, trial, turns, timeout, source,
                      max_tokens=meta.get("max_tokens"))
    if log["checksum"] != expected["checksum"] or digest(meta) != digest(expected["execution"]):
        raise ValueError("Execution digest or fields mismatch")
    return base


def identity(log):
    info = log.get("execution", {})
    return (info.get("model", log.get("label", log.get("actor"))),
            info.get("provider"), info.get("effort"))


def trial_number(log):
    return log.get("execution", {}).get("trial", log.get("trial"))


def condition(log):
    return "menu-effect" if log.get("variant") == "menu-3-effect" else log["mode"]


def telemetry(log):
    turns = log.get("execution", {}).get("turns")
    if turns is None:
        return None, log.get("tool_counts"), None
    return (sum(t["elapsed_ms"] for t in turns), [t["tool_count"] for t in turns],
            [t["usage"] for t in turns])


def report_score(log, verify):
    score = verify(log)
    ms, counts, usage = telemetry(log)
    if counts and any(counts):
        raise ValueError("Tool events detected. Log retained for audit, excluded from scoring")
    return dict(score, policy=log.get("execution", {}).get("tool_policy"), elapsed_ms=ms, tool_counts=counts, usage=usage)


def conversation_usage(provider, turns):
    """Read the stored counters without rewriting the original checksummed logs.

    Codex exec resume reports cumulative counters for one thread. The agy
    adapter already differences its stream, and Claude reports each call.
    Omit metrics with missing samples or an ambiguous Codex counter reset.
    """
    if not turns or not all(turns):
        return {}
    keys = set.intersection(*(set(turn) for turn in turns))
    totals = {}
    for field in sorted(keys):
        samples = [turn[field] for turn in turns]
        if provider == "codex_cli":
            if all(a <= b for a, b in zip(samples, samples[1:])):
                totals[field] = samples[-1]
        else:
            totals[field] = sum(samples)
    return totals


def stats(key, rows):
    model, provider, effort = key
    outcomes = Counter(x["result"] for x in rows)
    timed = [x["elapsed_ms"] for x in rows if x["elapsed_ms"] is not None]
    audited = [x["tool_counts"] for x in rows if x["tool_counts"] is not None]
    usage = [conversation_usage(provider, row["usage"]) for row in rows]
    # Only total a metric if the adapter reported it on every turn of every run.
    complete = len(timed) == len(rows)
    common = set.intersection(*(set(t) for t in usage)) if usage and complete else set()
    return dict(model=model, provider=provider, effort=effort,
                tool_policy=rows[0]["policy"] if all(r["policy"] == rows[0]["policy"] for r in rows) else None,
                dead=outcomes["dead"], locked=outcomes["locked"], invalid_end=outcomes["invalid"],
                tool_audited_runs=len(audited), tool_calls=sum(map(sum, audited)) if audited else None,
                timed_runs=len(timed), elapsed_ms=sum(timed) if complete else None,
                usage={k: sum(t[k] for t in usage) for k in sorted(common)} or None)


def play_cases(args, run_one, verify, *, filename=None, adapter_factory=None):
    """One adapter per case. Validate the complete output plan before any calls."""
    from .adapters import build_adapter
    from .rc1.cli import emit

    multi = args.operation == "run"
    if multi and not args.provider:
        raise ValueError("run requires --provider and --model. Use play for interactive input")
    model = args.model or "manual"
    if (args.trial < 1 or args.timeout < 1 or not model.strip()
            or (args.provider and not args.model)
            or (args.effort is not None and not args.effort.strip())):
        raise ValueError("Check --model, --trial, --timeout and --effort")
    cases = args.cases if multi else [args.case]
    if filename is None:
        def filename(case):
            return f"{args.seed}-{case}-{args.mode}-T{args.trial}.json"
    paths = [args.out / filename(c) if multi else args.out for c in cases]
    if len(set(paths)) != len(paths) or any(p.exists() or p.is_symlink() for p in paths):
        raise ValueError("Output exists or duplicate case. Use a new path per model and condition")
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
    for case, path in zip(cases, paths):
        turns = []
        adapter = None
        if adapter_factory is not None:
            print(f"[host] {case}", flush=True)
            adapter = adapter_factory()
        elif args.provider:
            adapter = build_adapter(args.provider, model, reasoning_effort=args.effort,
                                    timeout=args.timeout)

        def reply(prompt):
            if adapter is None:
                print(prompt, flush=True)
                return input()
            response = adapter.reply(prompt, None)
            turns.append(dict(elapsed_ms=response.elapsed_ms, tool_count=len(response.tool_calls),
                              usage=usage_metrics(response.usage)))
            return response.text

        try:
            if adapter is not None:
                adapter.start_conversation(None, None)
            game = run_one(case, reply, model)
        finally:
            if adapter is not None:
                adapter.close()
        log = attach(game, args.provider or "manual", model, args.effort, args.trial,
                     turns if args.provider else None, args.timeout if args.provider else None,
                     max_tokens=getattr(args, "max_tokens", None))
        scores = verify(log)
        emit(log, path)
        if any(t["tool_count"] for t in turns):
            raise ValueError("Tool events detected. Audit log saved, batch stopped")
        if "bank" in log:
            print(f"[host] {case} saved", flush=True)
            continue
        detail = (f"HP {scores['hp']}" if "hp" in scores else
                  f"choice={scores['query']} optimal={scores['optimal_question']}")
        print(f"[host] {case} {scores['result']} {detail} invalid={scores['invalid']}", flush=True)
    return 0
