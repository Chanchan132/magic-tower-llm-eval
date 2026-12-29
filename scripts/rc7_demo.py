"""Build a portable, spoiler-inclusive RC7 decision walkthrough, not a blind test."""
import argparse
import json
from pathlib import Path

from magic_tower_eval.rc5 import engine, oracle
from magic_tower_eval.rc7.analysis import analyze
from magic_tower_eval.rc7.cases import CASES, WORLDS
from magic_tower_eval.rc7.game import Session

SOURCE = Path(__file__).with_name("rc7_demo.template.html")
DOCS = SOURCE.parents[1] / "docs"


def english_rules(view, barrier):
    lines = [
        "You take over at 11F. Use only the board. Submit one legal command per turn. Three invalid entries end a game.",
        "Win first, then minimize edits, then minimize the replay distance. Remaining HP does not count.",
        "The gate cost and guard counter each have two equally likely values. They are independent. Try to stay optimal in as many of the four worlds as possible.",
        "Ask about one value or pass. In masked trials the answer is hidden. KEEP commits to the original opening. R followed by a slot and a new choice rewinds once, undoing later moves and resources. Both values are then revealed. Only forward moves remain.",
        "Choose Y or N at EX events (E) before the ordinary action. Ring the bell 0–4 times on 4F. On 5F spend two points per ring on ATK and DEF, in that order.",
        "Enemies show HP and counter. You attack first for ATK. A surviving enemy deals max(0, counter − DEF) before EX modifiers. At zero HP you lose. Pay keys before fighting the final boss or lose.",
        "Edits count changed choices through 10F. Moving points between ATK and DEF costs one edit. A vanished EX or declining a newly available EX costs none. Replay counts ordinary slots from the earliest edit through 10F.",
        f"Starting HP, ATK, DEF, keys {view['start']}",
    ]
    for floor in map(str, range(1, 16)):
        if floor in view["rooms"]:
            entries = []
            for cmd, change in view["rooms"][floor].items():
                stats = ", ".join(f"{k}{v:+}" for k, v in zip(("HP", "ATK", "DEF", "keys"), change) if v)
                entries.append(f"{cmd} {stats}")
            text = " / ".join(entries)
        elif floor in view["fights"]:
            text = f"Enemy {view['fights'][floor]}"
        elif floor == "4":
            text = "BELL rings"
        elif floor == "5":
            text = "P attack points, defense points"
        elif floor == "13":
            text = f"Guard HP {view['guard_hp']}, counters {view['guard_options']}"
        else:
            text = f"Gate costs {view['gate_options']}. Boss by rings 0–4 {view['boss']}"
        lines.append(f"{floor}F {text}")
    lines.extend(["7F Drug if HP > 15 and keys ≥ 2. ATK +8. Multiply damage after DEF by 1.2 and round up.",
                  "11F Prayer if HP > 18 and keys = 0. DEF +4, ATK −4, HP −15.",
                  f"14F Barrier if neither EX was taken. ATK +9, DEF −4 (minimum 0), HP −{barrier}."])
    return "\n".join(lines)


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
                rules_en=english_rules(view, s.game.t.barrier),
                floor_order=engine.SLOTS[:engine.CUT], rules=rules, guard_hp=view["guard_hp"],
                legal=s.legal(), gates=h.gates, guards=h.guards, coverage=coverage, cells=cells)


def boards():
    data = {code: example(h) for code, h in CASES.items()}
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return "window.rc7Boards = " + body + ";\n"


def render(*, data=None):
    page = (DOCS / "playground/rc7/index.html").read_text(encoding="utf-8")
    board = page.split("<!-- board:start -->")[1].split("<!-- board:end -->")[0]
    return (SOURCE.read_text(encoding="utf-8").replace("__BOARD__", board)
            .replace("__STYLE__", (DOCS / "rc7/play.css").read_text(encoding="utf-8"))
            .replace("__RC7_DATA__", data or boards())
            .replace("__PLAY__", (DOCS / "rc7/play.js").read_text(encoding="utf-8")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    body = render()
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(body)


if __name__ == "__main__":
    main()
