"""Magic Tower LLM Eval — deterministic replay engine, solver, and evaluation runner."""

from .engine import (
    Session,
    enumerate_outcomes,
    find_winning_paths,
    first_lost_floor,
    min_winning_changes,
    parse_command,
    parse_status_claim,
    replay,
    solvable,
)
from .registry import SuiteRegistry, default_registry
from .schema import InitialState, ReplayState, SuiteSpec, TowerSpec, TowerStep

__all__ = [
    "InitialState",
    "ReplayState",
    "Session",
    "SuiteRegistry",
    "SuiteSpec",
    "TowerSpec",
    "TowerStep",
    "default_registry",
    "enumerate_outcomes",
    "find_winning_paths",
    "first_lost_floor",
    "min_winning_changes",
    "parse_command",
    "parse_status_claim",
    "replay",
    "solvable",
]
