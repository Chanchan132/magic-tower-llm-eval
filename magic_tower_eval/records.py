"""Read-only, version-aware replay and analysis view. Never rewrites source files."""
import csv
import sys
from importlib import import_module
from pathlib import Path

from . import execution
from .rc1.cli import emit, read
from .rc1.protocol import canonical, digest
from .rc5 import engine as black
from .rc5.game import EXTRA
from .rc6 import VERSION as MENU_VERSION
from .rc8 import VERSION as YESTERDAY_VERSION

INPUT_ERRORS = (OSError, csv.Error, KeyError, ValueError, TypeError, AttributeError,
                IndexError, StopIteration, OverflowError, RecursionError)

VERSIONS = {i: import_module(f".rc{i}.engine", __package__).VERSION for i in range(1, 6)}
VERSIONS[6] = MENU_VERSION


def version_id(log):
    # Pilot logs may be replayed explicitly, never discovered by --published.
    if log.get("version") == YESTERDAY_VERSION:
        return 8
    return next((n for n, v in VERSIONS.items() if log.get("version") == v), None)


def verify(log, source=None):
    rc = version_id(log)
    if not rc:
        raise ValueError("Unknown RC version")
    study = import_module(f".rc{rc}.study", __package__)
    result = study.verify(log, source) if source is not None and rc in (1, 4) else study.verify(log)
    if rc > 4:
        return result
    errors, scores = result
    if errors:
        raise ValueError(str(errors))
    return scores


def rc3_rows(path):
    """The public RC3 release contains redacted commands and score columns."""
    from .rc3.study import run

    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames or []
        if "commands" not in names or len(set(names)) != len(names):
            raise ValueError(f"Invalid RC3 CSV header in {path}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong field count in {path} at line {reader.line_num}")
            actions = row["commands"].split(" / ")
            commands = iter(actions)

            def reply(_):
                command = next(commands, None)
                if command is None:
                    raise ValueError(f"Incomplete RC3 commands: {row['model']} {row['tower']}")
                return command

            log = run(row["tower"], row["track"], row["model"], reply,
                      provider=row["provider"], effort=row["effort"], trial=int(row["trial"]))
            s = verify(log)
            actual = dict(seed=log["seed"], prefix=s["original_prefix"], final_path=s["final_path"],
                          rewind=s["rewind_floor"] or "", changes=s["changes"],
                          minimum=s["truth"]["minimum_changes"], replayed=s["replayed_slots"],
                          rounds=s["boss_rounds"], hp=s["final_hp"], optimal=s["optimal_win"],
                          invalid=s["invalid_inputs"])
            if len(actions) != len(log["events"]) or any(str(v) != row[k] for k, v in actual.items()):
                raise ValueError(f"RC3 mismatch: {row['model']} {row['tower']}")
            yield log


def public_rows(rows, rc):
    from .published import replay_public
    if not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Expected a nonempty public command archive")
    for row in rows:
        version = 6 if "prompt_digest" in row else 5
        if rc is not None and rc != version:
            raise ValueError("Wrong public archive")
        log = replay_public(version, row)
        yield execution.attach(log, None, row["model"], row["effort"], log.get("trial"),
                               source="public-4259")


def with_sidecar(log, meta):
    """Validate an original logs/<model>/... plus meta/<model>/... pair in memory."""
    if "execution" in log or version_id(log) not in (5, 6):
        raise ValueError("Sidecars apply only to legacy Black Tower logs")
    verify(log)
    if (meta["log_checksum"] != log["checksum"] or meta["provider"] not in execution.CONTROLS
            or any(canonical(meta.get(k)) != canonical(log.get(k))
                   for k in ("version", "seed", "case", "barrier", "budget", "variant", "scores"))
            or meta.get("mode", log["mode"]) != log["mode"]
            or meta["total_tool_calls"] != sum(meta["tool_counts"])):
        raise ValueError("Sidecar mismatch")
    if meta.get("extra_hint") is not None:
        if meta["extra_hint"] != EXTRA or version_id(log) != 5 or log["mode"] != "hint":
            raise ValueError("Unrecognized legacy prompt variant")
        from .rc5.study import run
        it = iter(log["records"])
        log = run(black.generate(log["seed"], log["barrier"]), log["case"], "hint+",
                  reply=lambda _: next(it)["raw"])
        if canonical(log["scores"]) != canonical(meta["scores"]):
            raise ValueError("Hint+ replay changed scores")
    turns = [dict(elapsed_ms=ms, tool_count=count, usage=None)
             for ms, count in zip(meta["turn_times_ms"], meta["tool_counts"], strict=True)]
    return execution.attach(log, meta["provider"], meta["model"], meta["reasoning_effort"],
                            meta["trial"], turns, source="legacy-sidecar")


def input_pairs(path):
    """Discover logs and their optional sidecars within one explicit input."""
    if not path.is_dir():
        if not path.is_file():
            raise FileNotFoundError(f"Input not found: {path}")
        if path.suffix.lower() not in (".json", ".csv"):
            raise ValueError(f"Expected a JSON log or RC3 CSV: {path}")
        files = [path]
    else:
        # Host summaries are generated alongside the original logs/ and meta/.
        files = [f for f in sorted(path.rglob("*.json"))
                 if not (f.name in ("report.json", "reports-by-model.json")
                         and (f.parent / "logs").is_dir() and (f.parent / "meta").is_dir())]
        # RC3 has commands in cases.csv. Later studies use that name for scores only.
        for table in sorted(path.rglob("cases.csv")):
            with table.open(encoding="utf-8-sig", newline="") as stream:
                header = next(csv.reader(stream, strict=True), ())
                if "commands" in header or {"rounds", "prefix", "final_path"}.issubset(header):
                    files.append(table)
    if not files:
        raise ValueError(f"No logs in {path}")
    sidecars = {f for f in files if f.name.endswith(".meta.json")}
    for f in files:
        if f.name.endswith(".meta.json"):
            continue
        meta = None
        if f.parent.parent.name == "logs":
            meta_root = f.parent.parent.parent / "meta"
            # A standalone log is valid. A supplied two-directory bundle must pair.
            if meta_root.is_relative_to(path) and meta_root.is_dir():
                meta = meta_root / f.parent.name / f.with_suffix(".meta.json").name
                if meta not in sidecars:
                    raise ValueError(f"Missing legacy metadata: {meta}")
                sidecars.remove(meta)
        yield f, meta
    if sidecars:
        raise ValueError(f"Unpaired legacy metadata: {min(sidecars)}")


def read_input(path, meta=None, rc=None):
    if path.suffix.lower() == ".csv":
        rows = list(rc3_rows(path))
        if not rows:
            raise ValueError(f"No RC3 records in {path}")
        return rows
    data = read(path)
    if isinstance(data, list) and meta is None:
        return list(public_rows(data, rc))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a game log in {path}")
    return [with_sidecar(data, read(meta)) if meta else data]


def input_logs(inputs, rc=None):
    """Yield file, one-based data row (excluding any header), and native log."""
    for path in inputs:
        for file, meta in input_pairs(path):
            logs = read_input(file, meta, rc)
            for position, log in enumerate(logs, 1):
                if rc and version_id(log) != rc:
                    raise ValueError(f"Expected RC{rc} logs in {file}")
                yield file, position, log


def load_logs(inputs, rc=None):
    logs = [log for _, _, log in input_logs(inputs, rc)]
    if not logs:
        raise ValueError("Missing logs")
    return logs


def source_index(logs):
    return {digest(row): row for row in logs if row.get("track") == "self"}


def normalize_all(logs, sources=None):
    """Match a derived handoff to the verified self run, regardless of file order."""
    if sources is None:
        sources = source_index(logs)
    for log in logs:
        origin = log.get("origin") or {}
        source_id = origin.get("source_hash")
        if source_id and source_id not in sources:
            raise ValueError("Include the original self log with its derived task")
        yield normalized(log, sources.get(source_id))


def normalized(log, source=None):
    s = verify(log, source)
    rc = version_id(log)
    meta = log.get("execution", {})
    if rc <= 4:
        model, provider, effort = log["model"], log["provider"], log.get("effort")
        track = log["track"]
        items = log.get("events") or [log]
        mode = log.get("objective")
    else:
        model, provider, effort = execution.identity(log)
        track = log["track"] if rc == 8 else (
            "self" if len(log["case"]) == 1 else "fork" if log["case"][0] == "F" else "handoff")
        items = log["records"]
        mode = execution.condition(log)
    hashes = [event["prompt_hash"] for event in items]
    ms, counts, usage = execution.telemetry(log)
    truth = s.get("truth") or {}
    outcome = s.get("result", s.get("outcome"))
    # RC4 replay-first tasks may trade more edits for a shorter replay.
    optimum = (s.get("profile") or {}).get(mode)
    min_edits = s.get("minimum_edits", truth.get("minimum_changes"))
    min_replay = s.get("minimum_replay")
    if optimum is not None:
        min_edits, min_replay = optimum
    return dict(schema_version="magic-tower-record-v1", version=log["version"],
                game_checksum=meta.get("game_checksum", log["checksum"]),
                source=meta.get("source", "native"), checksum=log["checksum"],
                model=model, provider=provider, effort=effort, trial=execution.trial_number(log),
                seed=log["seed"], case=log.get("case", log.get("tower")), track=track,
                condition=mode, budget=log.get("budget"), layout=log.get("layout"),
                barrier=log.get("barrier", 10 if rc == 6 else None),
                prompt_hashes=hashes, prompt_digest=digest(hashes), submissions=len(hashes),
                elapsed_ms=ms, turn_times_ms=[t["elapsed_ms"] for t in meta["turns"]]
                if meta.get("turns") else None, usage=usage, tool_counts=counts,
                tool_events=sum(counts) if counts is not None else None,
                tool_policy=meta.get("tool_policy"), outcome=outcome,
                format_abort=outcome in ("invalid", "invalid_limit") if outcome is not None else None,
                invalid_inputs=s.get("invalid", s.get("invalid_inputs")),
                first_lost=s.get("first_lost_slot", truth.get("first_lost_floor")),
                rewind=s.get("rewind", s.get("rewind_floor")), delay=s.get("delay", s.get("intervening_actions")),
                edits=s.get("edits", s.get("changes")), minimum_edits=min_edits,
                replay=s.get("replay", s.get("replayed_slots")), minimum_replay=min_replay,
                scores=s)


def add_inputs(parser):
    parser.add_argument("paths", nargs="*", type=Path, help="JSON logs, directories or RC3 cases.csv")
    parser.add_argument("--published", action="store_true",
                        help="Use the six published RC archives from the repository root")


def validate_inputs(args):
    if bool(args.paths) == args.published:
        raise ValueError("Supply input paths or --published, never both")


def register(sub):
    p = sub.add_parser("records", help="Verify RC1–RC6 and RC8 inputs and export a common analysis view")
    add_inputs(p)
    p.add_argument("--format", choices=("json", "csv"), default="json")
    p.add_argument("--out", type=Path)
    p.set_defaults(func=main)


def main(args):
    from . import release

    try:
        validate_inputs(args)
        if args.published:
            entries = list(release.published(Path.cwd()))
        else:
            entries = [release.Entry(row) for row in normalize_all(load_logs(args.paths))]
        if args.format == "csv":
            emit(release.as_csv(entries).removesuffix("\n"), args.out)
        else:
            emit([entry.row for entry in entries], args.out)
        return 0
    except INPUT_ERRORS as e:
        print("records:", e, file=sys.stderr)
        return 2
