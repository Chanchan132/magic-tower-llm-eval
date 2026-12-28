"""Build a portable, spoiler-inclusive RC7 decision walkthrough, not a blind test."""
import argparse
import json
from pathlib import Path

from magic_tower_eval.rc5 import engine, oracle
from magic_tower_eval.rc7.analysis import analyze
from magic_tower_eval.rc7.cases import CASES, WORLDS
from magic_tower_eval.rc7.game import Session

SOURCE = Path(__file__).with_name("rc7_demo.template.html")


def example(h):
    s = Session(h, "00")
    view = s.public()
    rules = s.prompt().split("接手路線")[0]
    s.submit("PASS")
    states, coverage, _ = analyze(h)
    cells = {}
    for w in WORLDS:
        t = h.tower(w)
        f = states[w]
        plans = {}
        for action, (cost, path) in f.by_action.items():
            end, status = engine.replay(t, path, h.side)
            if status != "win":
                raise ValueError("Invalid witness")
            commands = oracle.repair_commands(h.opening, path)
            if action != "KEEP":
                commands = commands[1:]
            plans[action] = dict(cost=cost, hp=end.hp, steps=commands)
        cells[w] = dict(gate=t.gate, guard=t.enemies[-1][1], forward=f.forward,
                        best=sorted(f.optimal), plans=plans)
    return dict(state=view["state"], boss=view["boss"], history=view["original"],
                floor_order=engine.SLOTS[:engine.CUT], rules=rules, guard_hp=view["guard_hp"],
                legal=s.legal(), gates=h.gates, guards=h.guards, coverage=coverage, cells=cells)


def render():
    data = {code: example(h) for code, h in CASES.items()}
    return SOURCE.read_text(encoding="utf-8").replace(
        "__RC7_DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    body = render()
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(body)


if __name__ == "__main__":
    main()
