"""Registry loader for declarative JSON benchmark suites."""

from __future__ import annotations

import json
import sysconfig
from dataclasses import replace
from pathlib import Path

from .schema import SuiteSpec, TowerSpec


class SuiteRegistry:
    def __init__(self, specs_dir: Path) -> None:
        self.specs_dir = specs_dir
        self._suites: dict[str, SuiteSpec] = {}
        self._by_version: dict[str, SuiteSpec] = {}
        self._towers: dict[str, tuple[SuiteSpec, TowerSpec]] = {}
        self._groups: dict[str, list[str]] = {}
        self._load_all()

    def _load_all(self) -> None:
        if not self.specs_dir.exists():
            raise FileNotFoundError(f"Specs directory not found: {self.specs_dir}")
        for path in sorted(self.specs_dir.glob("*.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            suite = SuiteSpec.from_dict(raw)
            if raw.get("compare_status_prompts"):
                group = self._groups[suite.suite_id.lower()] = []
                for condition in ("free", "status"):
                    variant = replace(
                        suite,
                        suite_id=f"{suite.suite_id}-{condition}",
                        version=f"{suite.version}-{condition}",
                        prompt_condition=condition,
                        require_status_line=condition == "status",
                        towers=tuple(replace(t, id=f"{t.id}_{condition}") for t in suite.towers),
                    )
                    self._register(variant)
                    group.append(variant.suite_id)
            else:
                self._register(suite)

    def _register(self, suite: SuiteSpec) -> None:
        self._suites[suite.suite_id.lower()] = suite
        self._by_version[suite.version.lower()] = suite
        for tower in suite.towers:
            self._towers[tower.id.lower()] = (suite, tower)

    @property
    def suites(self) -> list[SuiteSpec]:
        return list(self._suites.values())

    def get_suite(self, suite_or_version: str) -> SuiteSpec:
        key = suite_or_version.strip().lower()
        if key in self._suites:
            return self._suites[key]
        if key in self._by_version:
            return self._by_version[key]
        raise KeyError(
            f"Unknown suite '{suite_or_version}'. Available: {', '.join(self._suites)}"
        )

    def get_tower(self, tower_id: str) -> tuple[SuiteSpec, TowerSpec]:
        key = tower_id.strip().lower()
        if key in self._towers:
            return self._towers[key]
        raise KeyError(f"Unknown tower id '{tower_id}'.")

    def resolve_from_log(self, log_data: dict) -> tuple[SuiteSpec, TowerSpec]:
        """Match a saved JSON run log to its canonical `(SuiteSpec, TowerSpec)`."""
        if log_data.get("tower_id"):
            return self.get_tower(str(log_data["tower_id"]))
        version = str(log_data["version"])
        tower_name = str(log_data["tower"])
        suite = self.get_suite(version)
        for tower in suite.towers:
            if tower.name == tower_name:
                return suite, tower
        raise KeyError(f"Tower '{tower_name}' not found in suite version '{version}'")

    def select_targets(self, selector: str | None = None) -> list[tuple[SuiteSpec, TowerSpec]]:
        """Select `(suite, tower)` pairs by suite id, tower id, comma list, or 'all'."""
        if not selector or selector.strip().lower() == "all":
            return [(s, t) for s in self.suites for t in s.towers]
        selected: list[tuple[SuiteSpec, TowerSpec]] = []
        seen: set[str] = set()
        parts = []
        for token in selector.split(","):
            parts.extend(self._groups.get(token.strip().lower(), [token]))
        for raw_part in parts:
            part = raw_part.strip()
            if not part:
                continue
            low = part.lower()
            if low in self._suites or low in self._by_version:
                suite = self.get_suite(part)
                for tower in suite.towers:
                    if tower.id not in seen:
                        selected.append((suite, tower))
                        seen.add(tower.id)
            elif low in self._towers:
                suite, tower = self._towers[low]
                if tower.id not in seen:
                    selected.append((suite, tower))
                    seen.add(tower.id)
            else:
                raise KeyError(f"Unknown suite or tower selector: '{part}'")
        return selected


def default_registry(specs_dir: str | Path | None = None) -> SuiteRegistry:
    if specs_dir is not None:
        return SuiteRegistry(Path(specs_dir))
    repo_root = Path(__file__).resolve().parent.parent
    source_specs = repo_root / "specs"
    if source_specs.is_dir() and any(source_specs.glob("*.json")):
        return SuiteRegistry(source_specs)
    # Wheels install data-files under the environment prefix (or the pip --target root).
    shared = Path("share/magic-tower-llm-eval/specs")
    target_specs = repo_root / shared
    if target_specs.is_dir():
        return SuiteRegistry(target_specs)
    return SuiteRegistry(Path(sysconfig.get_path("data")) / shared)

