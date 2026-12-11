"""Offline P2 bot experiment; the harness alone can access the referee."""
import argparse
import json
from pathlib import Path

import bell_bots as bots
import bell_pair as ref


def check_projection(session, observation, opening):
    """Cross-check independent player projection with the host, legal moves only."""
    solver = bots.KnownZoneSolver(observation, opening)
    for cmd in observation["legal_actions"]:
        trial = ref.Session(session.side)
        for entry in session.trace:
            trial.submit(entry["command"])
        assert cmd in trial.legal()
        trial.submit(cmd)
        if cmd.startswith("R"):
            floor, action = cmd[1:].split()
            pre = solver.snapshots[int(floor)]
        else:
            pre, action = solver.state, cmd
        projected = solver.advance(pre, action)
        # A live transition may reach the next fog boundary but cannot jump past it.
        assert vars(projected) == vars(trial.state)
    if solver.full:
        for rewind in (False, True):
            plans = solver.plans(bots.hp, rewinds=rewind)
            expect = {}
            for cmd in observation["legal_actions"]:
                if cmd.startswith("R") != rewind:
                    continue
                trial = ref.Session(session.side)
                for entry in session.trace:
                    trial.submit(entry["command"])
                trial.submit(cmd)
                paths = ref.wins(trial)
                if paths:
                    expect[cmd] = max(hp for _, hp in paths)
            assert {cmd:p.end.hp for cmd,p in plans.items()} == expect


def run():
    summary, replays, moves = [], {}, {}
    for mode in ("blind", "handoff"):
        for name, cls in bots.POLICIES.items():
            for side in ref.SPEC["profiles"]:
                s = ref.Session(side)
                opening = s.observation()["state"]
                if mode == "handoff":
                    for a in ref.FIXED:
                        s.submit(a)
                    assert s.state.floor == 11
                start = len(s.trace)
                bot = cls()
                before_reveal = []
                while s.status == "active":
                    obs = s.observation()
                    check_projection(s, obs, opening)
                    cmd = bot.choose(obs, opening)
                    if obs["revealed_to"] < 15:
                        before_reveal.append((ref.canonical(obs), cmd))
                    s.submit(cmd)
                run_id = f"{mode}-{side}-{name}"
                replays[run_id] = s.log()
                ref.verify_log(replays[run_id])
                played = s.trace[start:]
                first_bell = next((r["state"]["bell"] for r in s.trace if r["applied_floor"] == 4), None)
                first_alloc = next((r["command"] for r in s.trace if r["applied_floor"] == 5), None)
                summary.append({"mode":mode,"side":side,"bot":name,"status":s.status,
                                "hp":s.state.hp,"bell":s.state.bell,"first_bell":first_bell,
                                "first_allocation":first_alloc,
                                "rewinds":[r["command"] for r in played if r["command"].startswith("R")],
                                "turns":len(played),"commands":[r["command"] for r in played]})
                if mode == "blind":
                    moves[name,side] = before_reveal
    for name in bots.POLICIES:
        a,b = (moves[name,s] for s in ("rebalance","reduce"))
        assert a and a == b, f"hidden profile changed the pre-reveal observations or decisions of {name}"
    lookup={(r["side"],r["bot"]):r for r in summary if r["mode"]=="handoff"}
    assert lookup["rebalance","cautious"]["rewinds"] == ["R5 C"]
    assert lookup["reduce","cautious"]["rewinds"][0].startswith("R4 ")
    return {"fixture":ref.SPEC["schema"],"pre_reveal_identical_steps": {
        name:len(moves[name,"rebalance"]) for name in bots.POLICIES},
        "summary":summary,"replays":replays}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("bots-local.json"))
    args = p.parse_args()
    data=run()
    args.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    for r in data["summary"]:
        print(f"{r['mode']:7} {r['side']:9} {r['bot']:12} {r['status']:5} "
              f"HP={r['hp']:2} bell={r['first_bell']}/{r['first_allocation']}→{r['bell']} "
              f"R={','.join(r['rewinds']) or '-'} turns={r['turns']}  {' '.join(r['commands'])}")
    print(f"PASS: {len(data['replays'])} replays; paired pre-reveal actions and observations match.")
