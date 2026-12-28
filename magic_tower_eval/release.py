"""The published RC studies. Never discover studies by scanning the repository."""

from collections import Counter
import csv
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

from . import records
from .published import CONDITIONS
from .rc5 import study as rc5
from .rc6 import study as rc6


@dataclass(frozen=True)
class Archive:
    path: str
    count: int
    submissions: int


# Include diagnosis and simulation answers. Bot trials, pilots and counterfactual
# projections have their own denominators and never enter this catalogue.
ARCHIVES = {
    1: Archive("benchmarks/v1.0-RC1/study/logs", 112, 400),
    2: Archive("benchmarks/v1.0-RC2/study/logs", 25, 202),
    3: Archive("reports/rc3-261208/cases.csv", 24, 247),
    4: Archive("benchmarks/v1.0-RC4/study/logs", 330, 1634),
    5: Archive("reports/rc5-4259/runs.json", 36, 658),
    6: Archive("reports/rc6-4259/runs.json", 24, 451),
}


@dataclass(frozen=True)
class Entry:
    row: dict
    source_file: str = ""
    source_row: int | None = None
    replay_id: int | None = None


def replay_ids(root):
    """Use the player's original numbering, including the later Neon runs."""
    keys = {}
    for rc in CONDITIONS:
        path = root / ARCHIVES[rc].path
        runs = records.read(path)
        if not isinstance(runs, list) or not all(isinstance(run, dict) for run in runs):
            raise ValueError(f"Expected a command array in {path}")
        for run in runs:
            key = run["model"], run["tower"], run["condition"]
            if key in keys:
                raise ValueError(f"Ambiguous replay {key}")
            keys[key] = len(keys)
    # The first release used IDs 0–49. Keep these links stable across both versions.
    order = sorted(keys, key=lambda key: key[0] == "gemini-4-neon")
    return {key: i for i, key in enumerate(order)}


def check_archive(rc, rows):
    spec = ARCHIVES[rc]
    # Two players can legitimately produce the same RC5 game checksum.
    fields = ("model", "effort", "trial", "seed", "case", "track", "layout", "condition", "budget")
    if len(rows) != spec.count:
        raise ValueError(f"RC{rc}: expected {spec.count} records, found {len(rows)}")
    if len({tuple(row[k] for k in fields) for row in rows}) != len(rows):
        raise ValueError(f"RC{rc}: duplicate study task")
    if sum(row["submissions"] for row in rows) != spec.submissions:
        raise ValueError(f"RC{rc}: expected {spec.submissions} submissions")


def verified_inputs(root: Path, *, check_reports=False):
    """Replay the six frozen sources and retain the exact file or array location."""
    ids = replay_ids(root)
    for rc, archive in ARCHIVES.items():
        path = root / archive.path
        items = list(records.input_logs([path], rc))
        logs = [log for _, _, log in items]
        rows = list(records.normalize_all(logs))
        check_archive(rc, rows)
        if check_reports and rc in CONDITIONS:
            (rc5 if rc == 5 else rc6).report(logs)
        names = {mode: name for name, mode in CONDITIONS.get(rc, {}).items()}
        for (file, position, log), row in zip(items, rows, strict=True):
            tape = None
            if names:
                tape = ids[row["model"], row["case"], names[row["condition"]]]
            yield Entry(row, file.relative_to(root).as_posix(), position, tape), log


def published(root: Path, *, check_reports=False):
    """Return the verified projections without any original submissions."""
    for entry, _ in verified_inputs(root, check_reports=check_reports):
        yield entry


def summary(entries):
    groups = {version: Counter() for version in records.VERSIONS.values()}
    for entry in entries:
        row = entry.row
        groups[row["version"]][row["outcome"] or row["track"]] += 1
    lines = []
    for rc in ARCHIVES:
        group = groups[records.VERSIONS[rc]]
        lines.append(f"RC{rc}: {group.total()} verified {dict(group)}")
    return "\n".join(lines)


# This is a flat, non-sensitive projection. Full scores remain in records JSON.
FIELDS = ("version", "model", "provider", "effort", "trial", "seed", "case", "track",
          "condition", "budget", "layout", "outcome", "submissions", "invalid_inputs",
          "rewind", "edits", "minimum_edits", "replay", "minimum_replay")
EXTRA = ("hp", "diagnosis_joint", "simulation_exact", "source_file", "source_row", "replay_id")


def _cell(value):
    # Model labels in local exports are user supplied. Keep spreadsheet formulas inert.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def as_csv(entries):
    """Keep zero, False and missing data distinct. Never export raw model messages."""
    buf = StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow((*FIELDS, *EXTRA))
    for entry in entries:
        row = entry.row
        score = row["scores"]
        values = [row[k] for k in FIELDS]
        values.extend((score.get("final_hp", score.get("hp")), score.get("joint"), score.get("exact"),
                       entry.source_file, entry.source_row, entry.replay_id))
        writer.writerow(map(_cell, values))
    return buf.getvalue()
