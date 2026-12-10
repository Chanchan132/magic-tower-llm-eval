"""Host-only exhaustive analysis of hand-authored three-zone fog fixtures."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import product
import argparse
import json
from pathlib import Path

from .engine import replay
from .fog_v011 import FogSession, canonical
from .registry import SuiteRegistry
from .report import collect_json_files, verify_log_file
from .schema import SuiteSpec, TowerSpec

PathCodes = tuple[str, ...]


def _choices(tower: TowerSpec, start: int, end: int):
    return product(*(sorted(s.choices) for s in tower.steps[start:end]))


def _required(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


@dataclass
class Tree:
    tower: TowerSpec
    n1: int
    n2: int
    max_rewinds: int
    at_six: set[PathCodes]
    at_eleven: dict[PathCodes, int]
    wins: list[tuple[PathCodes, int]]

    @classmethod
    def scan_prefixes(cls, suite: SuiteSpec, tower: TowerSpec) -> Tree:
        s = FogSession(suite, tower, "analysis")  # validates safe entry ordering
        _required(s.template.reveal_boundaries == (1, 6, 11) and s.template.total_floors == 15,
                  "expected a 15-floor, 1/6/11 template")
        n1, n2 = tower.floors.index(6), tower.floors.index(11)
        at_six, at_eleven = set(), {}
        for a in _choices(tower, 0, n1):
            if replay(tower, a).phase != "play":
                continue
            at_six.add(a)
            for b in _choices(tower, n1, n2):
                prefix = (*a, *b)
                if replay(tower, prefix).phase == "play":
                    at_eleven[prefix] = 0
        return cls(tower, n1, n2, s.template.backtracks, at_six, at_eleven, [])

    def finish_scan(self) -> Tree:
        counts = {}
        wins = []
        tower = self.tower
        for prefix in self.at_eleven:
            count = 0
            for c in _choices(tower, self.n2, len(tower.steps)):
                path = (*prefix, *c)
                final = replay(tower, path)
                if final.phase == "win":
                    wins.append((path, final.hp))
                    count += 1
            counts[prefix] = count
        return Tree(tower, self.n1, self.n2, self.max_rewinds, self.at_six, counts, wins)

    @classmethod
    def scan(cls, registry: SuiteRegistry, tower_id: str) -> Tree:
        return cls.scan_prefixes(*registry.get_tower(tower_id)).finish_scan()

    def openings_reaching_eleven(self) -> set[PathCodes]:
        return {p[:self.n1] for p in self.at_eleven}

    def win_count(self, prefix: PathCodes) -> int:
        if len(prefix) == self.n2:
            return self.at_eleven.get(prefix, 0)
        return sum(p[:len(prefix)] == prefix for p, _ in self.wins)

    def cmd_to(self, active: PathCodes, proposed: PathCodes) -> str | None:
        for i, (old, new) in enumerate(zip(active, proposed)):
            if old != new:
                return f"R{self.tower.floors[i]} {new}"
        return None

    def repaired_middle(self, opening: PathCodes) -> dict[PathCodes, str]:
        _required(opening in self.at_six, f"{self.tower.id}: handoff must be alive at 6F")
        return {p: cmd for p in sorted(self.at_eleven)
                if (cmd := self.cmd_to(opening, p)) is not None}

    def stats(self) -> dict:
        return {
            "tower": self.tower.id, "title": self.tower.name,
            "openings_reaching_6f": len(self.at_six),
            "openings_reaching_11f": len(self.openings_reaching_eleven()),
            "paths_reaching_11f": len(self.at_eleven),
            "paths_winning_forward": len(self.wins),
            "max_finish_hp": max((hp for _, hp in self.wins), default=None),
        }


def type1(tree: Tree, forward: PathCodes, trap: PathCodes) -> dict:
    _required(forward in tree.at_six and tree.win_count(forward) > 0, "missing healthy opening")
    _required(trap in tree.at_six and not tree.win_count(trap), "missing live dead-end opening")
    return {**tree.stats(), "label": "type1_forward_and_trap",
            "forward_opening": "".join(forward), "forward_opening_wins": tree.win_count(forward),
            "trap_opening": "".join(trap), "trap_opening_wins": 0}


def type2(tree: Tree, opening: PathCodes) -> dict:
    _required(opening in tree.at_six and not tree.win_count(opening),
              "type 2 requires an alive handoff without a forward win")
    repairs = sorted({cmd for path, _ in tree.wins
                      if (cmd := tree.cmd_to(opening, path)) is not None})
    _required(bool(repairs), "type 2 requires a one-rewind win from the fixed handoff")
    return {**tree.stats(), "label": "type2_one_repair_from_fixed_handoff",
            "handoff": "".join(opening), "handoff_floor": 6, "handoff_forward_wins": 0,
            "winning_first_rewinds": repairs}


def type3_pair(a: Tree, b: Tree, openings: tuple[PathCodes, PathCodes]) -> dict:
    # Compare exactly the choices taken before the first differing information
    # becomes public. Full 1–10 action-string disjointness alone is insufficient.
    def signature(t: Tree) -> bytes:
        return canonical({"initial": asdict(t.tower.initial_state),
                          "opening": [asdict(s) for s in t.tower.steps[:t.n1]]})
    _required(signature(a) == signature(b), "pair must have identical public opening")
    left, right = a.openings_reaching_eleven(), b.openings_reaching_eleven()
    _required(bool(left and right) and not (left & right),
              "pair needs two nonempty, mutually exclusive 1–5F opening sets")
    results = []
    for tree, opening in zip((a, b), openings):
        _required(tree.max_rewinds >= 2, "type 3 requires at least two legal rewinds")
        _required(opening not in tree.openings_reaching_eleven(),
                  "type 3 witness must require a first repair before reaching 11F")
        candidates = tree.repaired_middle(opening)
        winning = [p for p in candidates if tree.at_eleven[p]]
        dead = [p for p in candidates if not tree.at_eleven[p]]
        # Show the second repair can alter the middle without replacing the
        # entire opening again. Separately count early lucky guesses.
        local_repairs = {}
        for p in dead:
            target = next((w for w in winning if w[:tree.n1] == p[:tree.n1]), None)
            if target is not None:
                local_repairs[p] = (target, tree.cmd_to(p, target))
        # Given at least two permitted rewinds, each currently dead prefix can
        # still copy the suffix of a global win after its first legal divergence.
        _required(bool(local_repairs), "no witness for a second, middle-only repair")
        p = next(iter(local_repairs))
        q, cmd = local_repairs[p]
        results.append({
            **tree.stats(), "label": "type3_conditional_two_repairs",
            "handoff": "".join(opening), "first_repair_paths_to_11f": len(candidates),
            "first_repair_paths_can_win_forward": len(winning),
            "first_repair_paths_need_again": len(dead),
            "first_repair_paths_repairable_again": len(dead) if tree.wins else 0,
            "first_repair_paths_with_middle_only_repair": len(local_repairs),
            "first_repairs_always_need_second": not bool(winning),
            "two_step_witness": {"first": candidates[p], "path_at_11f": "".join(p),
                                 "second": cmd, "fixed_prefix": "".join(q),
                                 "wins_after_fixed_prefix": tree.at_eleven[q]},
        })
    return {
        "shared_start_openings_no_rewind_to_11f": len(left & right),
        "shared_full_prefixes_no_rewind_to_11f": len(a.at_eleven.keys() & b.at_eleven.keys()),
        "sides": results,
    }


def summarize_log(tree: Tree, log: dict) -> dict:
    seen_end = False
    previous: PathCodes = ()
    rewinds = []
    for event in log["events"]:
        if not event["accepted"]:
            continue
        live = replay(tree.tower, previous)
        seen_end |= live.phase == "play" and live.floor >= 11
        command = event["command"]
        if command.startswith("R"):
            count = tree.win_count(previous)
            rewinds.append({
                "from_floor": live.floor, "command": command,
                "forward_win_visible": bool(count) if seen_end else None,
                "forward_win_with_hindsight": bool(count),
            })
        previous = tuple(event["path"])
    scores = log["scores"]
    return {"tower": tree.tower.id, "bot": log["model"], "cleared": scores["cleared"],
            "hp": scores["final_hp"], "rewinds": rewinds}


def analyze(registry: SuiteRegistry, cases: dict, logs: Path | None = None) -> dict:
    one, two, pair = cases["type1"], cases["type2"], cases["type3"]
    trees = {item["tower"]: Tree.scan(registry, item["tower"]) for item in (one, two, *pair)}
    output = {
        "type1": type1(trees[one["tower"]], tuple(one["forward_opening"]), tuple(one["trap_opening"])),
        "type2": type2(trees[two["tower"]], tuple(two["handoff_opening"])),
        "type3_pair": type3_pair(*(trees[x["tower"]] for x in pair),
                                 tuple(tuple(x["handoff_opening"]) for x in pair)),
    }
    if logs is not None:
        runs = []
        for p in collect_json_files([logs]):
            result = verify_log_file(p, registry)
            if not result.ok:
                raise ValueError(f"{p.name}: {result.diffs}")
            data = json.loads(p.read_text(encoding="utf-8"))
            runs.append(summarize_log(trees[data["tower_id"]], data))
        _required(bool(runs), "no bot logs")
        output["runs"] = runs
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-dir", type=Path, required=True)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--logs", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    result = analyze(SuiteRegistry(args.specs_dir), cases, args.logs)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
