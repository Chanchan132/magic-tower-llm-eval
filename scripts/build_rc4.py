"""Regenerate public RC4 starting prompts separately from host-only evidence."""
import json
from pathlib import Path

from magic_tower_eval.rc4 import cli, controls, engine, study

ROOT = Path(__file__).resolve().parents[1] / "benchmarks/v1.0-RC4"


def openings(seed, order=0):
    for case, track, obj in cli.tasks("all"):
        game = study.setup(seed, case, track, obj, order, None)
        yield f"{case}-{track}-{obj}.txt", study.prompt(game, seed, case, track, order) + "\n"


def main():
    player = ROOT / "player"
    player.mkdir(exist_ok=True)
    for name, body in openings(engine.DEFAULT_SEED):
        (player / name).write_text(body, encoding="utf-8")
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    for name, rows in (("checks", [engine.certificate(s) for s in engine.PAIRS]),
                       ("bots", controls.audit(tuple(engine.PAIRS))),
                       ("structural-5303", controls.audit((5303,)))):
        (evidence / f"{name}.json").write_text(
            json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
