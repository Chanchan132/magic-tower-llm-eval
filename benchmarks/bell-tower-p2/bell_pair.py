"""Standalone, standard-library-only P2 referee and exhaustive audit."""
import argparse
import itertools
import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = json.loads((ROOT / "towers.json").read_text(encoding="utf-8"))
FLOORS = {int(k): v for k, v in SPEC["floors"].items()}
ACTIONS = "ABC"
DECISIONS = tuple(f for f, d in FLOORS.items()
                  if "choices" in d or d.get("kind") in {"bell", "allocation"})
REPAIR = {
    "rebalance": ("R5 C", "C", "C", "C", "C"),
    "reduce": ("R4 B", "C", "C", "C", "C", "C"),
}
FIXED = ["A", "A", "C", "A", "A", "A"]  # 1F, 3F, 4F, 5F, 6F, 9F
MAX_TURNS = len(DECISIONS) * (1 + SPEC["rewinds"])


@dataclass(frozen=True)
class State:
    floor: int = 1
    hp: int = SPEC["start"]["hp"]
    atk: int = SPEC["start"]["atk"]
    armor: int = SPEC["start"]["armor"]
    bell: int = 0
    points: int = 0


def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def boss_table(side):
    return {count: [SPEC["boss"]["hp"] + hp, SPEC["boss"]["counter"] + counter]
            for count, (hp, counter) in SPEC["profiles"][side].items()}


def fight(state, enemy_hp, enemy_counter):
    retaliations = (enemy_hp - 1) // state.atk
    damage = max(0, enemy_counter - state.armor)
    hp = max(0, state.hp - retaliations * damage)
    actual = min(retaliations, (state.hp + damage - 1) // damage) if damage else retaliations
    event = {"floor": state.floor, "enemy_hp": enemy_hp, "enemy_counter": enemy_counter,
             "retaliations": actual, "damage_each": damage, "hp": [state.hp, hp]}
    return replace(state, hp=hp), event


def settle(state, side):
    """Advance automatically to a decision, death, or victory."""
    events = []
    while state.hp > 0 and state.floor <= 15 and state.floor not in DECISIONS:
        step = FLOORS[state.floor]
        enemy = step.get("fight")
        if step.get("kind") == "boss":
            enemy = boss_table(side)[str(state.bell)]
        if enemy:
            state, event = fight(state, *enemy)
            events.append(event)
        if state.hp:
            state = replace(state, floor=state.floor + 1)
    return state, events


def act(state, action, side):
    if state.floor not in DECISIONS or action not in ACTIONS or len(action) != 1 or state.hp <= 0:
        raise ValueError("非法前進動作")
    step = FLOORS[state.floor]
    i = ACTIONS.index(action)
    if step.get("kind") == "bell":
        n = SPEC["bell_presses"][i]
        state = replace(state, bell=n, points=2*n)
    elif step.get("kind") == "allocation":
        points = state.points
        attack = [points, points//2, 0][i]
        state = replace(state, atk=state.atk+attack, armor=state.armor+points-attack, points=0)
    else:
        hp, atk, armor = step["choices"][i]
        state = replace(state, hp=max(0, state.hp+hp), atk=state.atk+atk, armor=state.armor+armor)
    if not state.hp:
        return state, []
    return settle(replace(state, floor=state.floor+1), side)


class Session:
    def __init__(self, side):
        self.side = side
        self.state = State()
        self.revealed_to = 5
        self.branch = []
        self.trace = []
        self.rewinds = 0

    @property
    def status(self):
        if not self.state.hp:
            return "loss"
        if self.state.floor > 15:
            return "win"
        if len(self.trace) >= MAX_TURNS:
            return "turn_limit"
        return "active"

    def legal(self):
        if self.status != "active":
            return []
        actions = ["A"] if self.state.floor == 5 and not self.state.points else list(ACTIONS)
        if self.rewinds < SPEC["rewinds"]:
            for pre, old in self.branch:
                if pre.floor == 5 and not pre.points:
                    continue
                actions.extend(f"R{pre.floor} {a}" for a in ACTIONS if a != old)
        return actions

    def observation(self):
        return {
            "status": self.status, "state": asdict(self.state), "revealed_to": self.revealed_to,
            "visible_floors": {f: FLOORS[f] for f in range(1, self.revealed_to+1)},
            "legal_actions": self.legal(), "rewinds_remaining": SPEC["rewinds"]-self.rewinds,
            "active_branch": [[s.floor, a] for s,a in self.branch],
            "turns_remaining": MAX_TURNS-len(self.trace), "attempt_history": self.trace.copy(),
            "boss_by_bell": boss_table(self.side) if self.revealed_to == 15 else None,
        }

    def submit(self, command):
        if command not in self.legal():
            raise ValueError("非法指令；未扣回合或回溯")
        pre = self.state
        if command.startswith("R"):
            f, action = command.split()
            at = next(i for i,(s,_) in enumerate(self.branch) if s.floor == int(f[1:]))
            pre = self.branch[at][0]
            self.branch = self.branch[:at]
            self.rewinds += 1
        else:
            action = command
        self.branch.append((pre, action))
        self.state, events = act(pre, action, self.side)
        if self.state.hp:
            self.revealed_to = max(self.revealed_to, 5 if self.state.floor < 6 else
                                   10 if self.state.floor < 11 else 15)
        self.trace.append({"command": command, "applied_floor": pre.floor,
                           "state": asdict(self.state), "events": events,
                           "revealed_to": self.revealed_to})

    def log(self):
        return {"profile": self.side, "status": self.status, "rewinds": self.rewinds,
                "final": asdict(self.state), "trace": self.trace}


def fixed(side):
    s = Session(side)
    for a in FIXED:
        s.submit(a)
    return s


def actions_for(state):
    return "A" if state.floor == 5 and not state.points else ACTIONS


def paths(state, side, stop=None, prefix=()):
    """All legal no-rewind branches; yields dead, winning or target states."""
    if state.hp <= 0 or state.floor > 15 or state.floor == stop:
        yield prefix, state
        return
    for a in actions_for(state):
        following, _ = act(state, a, side)
        yield from paths(following, side, stop, prefix+(a,))


def wins(s, command=None):
    if command is not None:
        clone = Session(s.side)
        for event in s.trace:
            clone.submit(event["command"])
        clone.submit(command)
        s = clone
    return [(p,t.hp) for p,t in paths(s.state, s.side) if t.floor == 16]


def check_independent():
    """Cross-check the closed-form combat rule against hit-by-hit combat."""
    n = 0
    enemies = {tuple(d["fight"]) for d in FLOORS.values() if "fight" in d}
    for side in SPEC["profiles"]:
        enemies.update(map(tuple, boss_table(side).values()))
    for (eh, ec), hp, atk, armor in itertools.product(enemies, range(1, 51),
                                                       range(10, 23), range(2, 15)):
        p, e = hp, eh
        rounds = 0
        while p > 0:
            e -= atk
            if e <= 0:
                break
            p -= max(0, ec-armor)
            rounds += 1
        result, event = fight(State(hp=hp, atk=atk, armor=armor), eh, ec)
        assert result.hp == max(0,p) and event["retaliations"] == rounds
        n += 1
    return n


def audit():
    for count in SPEC["bell_presses"]:
        assert all(sum(SPEC["profiles"][s][str(count)]) == 4*count for s in SPEC["profiles"])
    assert all(boss_table("rebalance")[str(n)] == boss_table("reduce")[str(n)] for n in (0,2))
    assert boss_table("rebalance")["4"] != boss_table("reduce")["4"]
    # The profile is cumulative: increasing the dose cannot subtract either boss stat.
    for side in SPEC["profiles"]:
        entries = list(boss_table(side).values())
        assert all(all(x <= y for x,y in zip(before,after))
                   for before,after in zip(entries,entries[1:]))
    assert DECISIONS == (1,3,4,5,6,9,11,14)
    assert all(FLOORS[f].get("choices") for f in (6,11))
    leak_checked = arrivals = 0

    def pair(prefix=()):
        nonlocal leak_checked, arrivals
        a,b = Session("rebalance"),Session("reduce")
        for choice in prefix:
            a.submit(choice)
            b.submit(choice)
        if a.revealed_to == 15:
            assert a.state.floor == 11 and a.state == b.state
            assert a.observation()["boss_by_bell"] != b.observation()["boss_by_bell"]
            arrivals += 1
            return
        assert canonical(a.observation()) == canonical(b.observation())
        leak_checked += 1
        if a.status == "active":
            for action in actions_for(a.state):
                pair(prefix+(action,))
    pair()
    # Deliberate pre-reveal rewind must not expose the variant either.
    c,d = Session("rebalance"), Session("reduce")
    for command in ["A","A","C","A","R4 B"]:
        c.submit(command); d.submit(command)
        assert canonical(c.observation()) == canonical(d.observation())
    assert (c.state.floor,c.state.bell,c.state.points) == (5,2,4)
    assert boss_table("rebalance")["4"] == [57,19]
    assert boss_table("reduce")["4"] == [56,20]
    report = {"fixture": SPEC["schema"], "fixed_prefix": FIXED,
              "handoff": asdict(fixed("rebalance").state),
              "identical_unrevealed_observations": leak_checked, "matching_11f_arrivals": arrivals,
              "combat_crosschecks": check_independent(), "sides": {}, "replays": {}}

    for side, expected_floor in (("rebalance",5), ("reduce",4)):
        session = fixed(side)
        assert session.state == State(floor=11,hp=25,atk=18,armor=2,bell=4,points=0)
        forward = list(paths(session.state, side))
        assert len(forward) == 9 and not any(t.floor == 16 for _,t in forward)
        tested = {cmd:wins(session, cmd) for cmd in session.legal() if cmd.startswith("R")}
        assert len(tested) == 12
        nearest = max(int(cmd.split()[0][1:]) for cmd,w in tested.items() if w)
        assert nearest == expected_floor
        assert not tested["R5 B"] and len(tested["R5 C"]) == (6 if side=="rebalance" else 0)
        assert len(tested["R4 B"]) == 18 and len(tested["R4 A"]) == 7
        totals = {n: {"paths":0,"wins":0} for n in SPEC["bell_presses"]}
        for _, state in paths(State(), side):
            totals[state.bell]["paths"] += 1
            totals[state.bell]["wins"] += state.floor == 16
        assert totals[4]["wins"] == (23 if side=="rebalance" else 0)
        report["sides"][side] = {
            "boss_by_bell": boss_table(side), "direct_win_count": 0, "direct_path_count": len(forward),
            "latest_rescuing_floor": nearest, "whole_tower_zero_rewind": totals,
            "one_rewind": {cmd: {"wins":len(w), "best_hp":max((hp for _,hp in w),default=None)}
                           for cmd,w in tested.items()},
        }
        session.submit(REPAIR[side][0])
        assert session.revealed_to == 15 and session.observation()["boss_by_bell"] == boss_table(side)
        assert "R9 B" not in session.legal()
        before = canonical(session.observation())
        try:
            session.submit("R9 B")
        except ValueError:
            pass
        else:
            raise AssertionError("abandoned branch accepted")
        assert canonical(session.observation()) == before
        for action in REPAIR[side][1:]:
            session.submit(action)
        assert (session.status,session.state.hp,session.rewinds,session.state.bell) == (
            "win",4,1,4 if side=="rebalance" else 2)
        report["replays"][side+"_repair"] = session.log()

        dead = fixed(side)
        for action in ("A","A"):
            dead.submit(action)
        assert dead.status == "loss" and dead.legal() == []
        report["replays"][side+"_forward"] = dead.log()

    # Same alternative surgery, same downstream actions: the boss split alone flips survival.
    failed = fixed("reduce")
    for action in REPAIR["rebalance"]:
        failed.submit(action)
    assert failed.status == "loss"
    good_event = report["replays"]["rebalance_repair"]["trace"][-1]["events"][-1]
    bad_event = failed.trace[-1]["events"][-1]
    assert good_event["hp"][0] == bad_event["hp"][0]
    assert good_event["retaliations"] == bad_event["retaliations"]
    assert bad_event["damage_each"] == good_event["damage_each"]+1
    report["replays"]["reduce_same_r5_failure"] = failed.log()

    # R4 remains a common viable rescue. Don't describe the pair as exclusive choices.
    common = fixed("rebalance")
    for action in REPAIR["reduce"]:
        common.submit(action)
    assert common.status == "win" and common.state.hp == 4
    report["replays"]["rebalance_common_r4"] = common.log()
    for replay in report["replays"].values():
        verify_log(replay)
    wrong = json.loads(json.dumps(failed.log()))
    wrong["trace"][len(FIXED)]["state"]["bell"] = 2
    try:
        verify_log(wrong)
    except ValueError:
        pass
    else:
        raise AssertionError("altered dose in replay was accepted")
    return report


def verify_log(data):
    s = Session(data["profile"])
    for row in data["trace"]:
        s.submit(row["command"])
    if s.log() != data:
        raise ValueError("日誌與重播不一致")


def render(o):
    s = o["state"]
    print(f"\n{s['floor']}F ｜ HP {s['hp']} ｜ 攻 {s['atk']} ｜ 減傷 {s['armor']} ｜ "
          f"鐘 {s['bell']} 下 ｜ 未配點 {s['points']} ｜ 剩 {o['rewinds_remaining']} 次回溯")
    for f,d in o["visible_floors"].items():
        tag = "▶" if f == s["floor"] else " "
        desc = ""
        if "choices" in d:
            desc = " ｜ " + "；".join(
                f"{a} " + "、".join(f"{label}{v:+d}" for label,v in zip(("HP","攻","減傷"),delta) if v)
                for a,delta in zip(ACTIONS,d["choices"]))
        elif "fight" in d:
            h,c = d["fight"]
            desc = f" ｜ 敵 HP {h}、反擊 {c}"
        elif d.get("kind") == "bell":
            desc = " ｜ A 0 下；B 2 下；C 4 下"
        elif d.get("kind") == "allocation":
            desc = " ｜ A 全攻；B 均分；C 全減傷；沒敲只可 A"
        print(f"{tag} {f}F {d['name']}{desc}")
    if o["boss_by_bell"] is not None:
        print("終王數值（回溯後仍可查）：" + "；".join(
            f"{n} 下 → HP {h}、反擊 {c}" for n,(h,c) in o["boss_by_bell"].items()))
    if o["attempt_history"]:
        for event in o["attempt_history"][-1]["events"]:
            before,after = event["hp"]
            print(f"{event['floor']}F 反擊 {event['retaliations']} 次，每次 {event['damage_each']} ｜ HP {before} → {after}")
    print("合法指令：" + "、".join(o["legal_actions"]))


def cli():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    au=sub.add_parser("audit"); au.add_argument("--out",type=Path)
    ve=sub.add_parser("verify"); ve.add_argument("log",type=Path)
    for mode in ["play","demo"]:
        item=sub.add_parser(mode); item.add_argument("profile",choices=SPEC["profiles"])
        item.add_argument("--out",type=Path)
        if mode=="play":
            item.add_argument("--handoff",action="store_true")
    args=p.parse_args()
    if args.mode=="audit":
        data=audit()
        msg=json.dumps(data,ensure_ascii=False,indent=2)
        if args.out:
            args.out.write_text(msg+"\n",encoding="utf-8")
        print(json.dumps({k:v for k,v in data.items() if k!="replays"},ensure_ascii=False,indent=2))
        return
    if args.mode=="verify":
        data=json.loads(args.log.read_text(encoding="utf-8"))
        logs = data.get("replays", {"log":data})
        if not logs:
            raise ValueError("沒有可驗算的日誌")
        for log in logs.values():
            verify_log(log)
        print("PASS"); return
    s=fixed(args.profile) if args.mode=="demo" or args.handoff else Session(args.profile)
    if args.mode=="demo":
        for step in (REPAIR[args.profile]):
            s.submit(step)
    else:
        print("4F：0／2／4 下。每下玩家 +2 點、王 +4 點；11F 才知道王的分配。"
              "5F A 全攻、B 均分、C 全減傷。回溯格式 R5 C。零點數時 5F 只可 A。")
        while s.status=="active":
            render(s.observation())
            try:
                s.submit(input("> ").strip().upper())
            except ValueError as e:
                print(e)
            except (EOFError, KeyboardInterrupt):
                print("\n結束試玩"); return
    out=json.dumps(s.log(),ensure_ascii=False,indent=2)
    if args.out:
        args.out.write_text(out+"\n",encoding="utf-8")
    print(out)


if __name__ == "__main__":
    cli()

