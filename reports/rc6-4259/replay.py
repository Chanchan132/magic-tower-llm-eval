"""Regenerate the RC6 4259 tables. Use the pinned engine described in README.md."""
import argparse
import csv
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path

from magic_tower_eval.rc1.protocol import digest
from magic_tower_eval.rc5.engine import SLOTS, apply, generate, replay, trigger
from magic_tower_eval.rc5.oracle import audit, cost, repair_commands
from magic_tower_eval.rc5.study import grade
from magic_tower_eval.rc6.game import NAMES, Session, describe
from magic_tower_eval.rc6.study import run

HERE = Path(__file__).resolve().parent
EFFECT_MENU = """每次只可提交一條遊戲指令或一個 ASK。詢問不推進樓層，不消耗回溯。可以不用完額度。
終王數值表在 11F 免費公開。之前可用 ASK BOSS 提早取得五列數值（不含門票）。
事件名 Drug、Prayer、Barrier（效果已預先公開）。ASK 事件名 FLOOR 查樓層，WHEN 查條件。每個欄位各花一問。
已知欄位不可重複查。回溯保留答案，不退還額度。無效提問與遊戲指令共用三次失誤上限。"""


class Effect(Session):
    """Only public effects, menu text and availability differ from the standard session."""
    def known(self):
        visible = super().known()
        for name in NAMES:
            visible[name]["EFFECT"] = self.bank[name]["EFFECT"]
        return visible

    def observation(self):
        lines = [self.game.observation(), "已公開 EX 效果（樓層與觸發條件仍隱藏）："]
        lines += [f"{name} 效果：{self.bank[name]['EFFECT']}" for name in NAMES]
        lines += [EFFECT_MENU, f"尚可提問 {self.budget - len(self.asked)} 次。"]
        lines += [q + " → " + describe(q, value) for q, value in self.asked.items()]
        if self.available():
            lines.append("可詢問 " + " / ".join(self.available()))
        return "\n".join(lines)


def key(row):
    return {field: row[field] for field in ("model", "tower", "condition")}


def play(row):
    """Check prompts separately and match every game transition to the stock referee."""
    side = row["tower"]
    commands = row["commands"]
    it = iter(commands)
    ref = run(4259, side, "menu", 3, reply=lambda _: next(it), label=row["model"])
    assert next(it, None) is None
    cls = {"Menu-3": Session, "Effect": Effect}[row["condition"]]
    session = cls(generate(4259), side, 3, "menu")
    g = session.game
    prompts, trace = [], []
    for step, r in enumerate(ref["records"], 1):
        prompts.append(digest(session.observation()))
        before = len(session.questions)
        accepted = session.submit(r["raw"])
        q = session.questions[-1] if len(session.questions) > before else None
        assert (accepted, q, g.state._asdict(), g.status) == (
            r["accepted"], r["answer"], r["after"], r["status"])
        assert accepted == (r["raw"] != "INVALID")
        trace.append(dict(**key(row), step=step, slot=r["slot"], command=r["raw"],
                          accepted=int(accepted), **r["after"], status=g.status))
    assert digest(prompts) == row["prompt_digest"]
    assert ref["checksum"] == row["public_checksum"]
    score = ref["scores"]
    assert all(score[k] == v for k, v in grade(g, side).items())
    assert g.status != "play"
    return ref, trace


def route(path):
    return "|".join(x or "-" for x in (path or []))


def case(row, ref, t):
    s = ref["scores"]
    qs = [q["answer"] for q in ref["records"] if q["answer"]]
    rew = next((r for r in ref["records"] if r["accepted"] and r["raw"].startswith("R")), None)
    result = dict(**key(row), **{k: s.get(k) for k in (
        "result", "hp", "ability", "direct", "optimal", "invalid", "asks", "forward_of_27",
        "first_lost_slot", "edits", "minimum_edits", "replay", "minimum_replay", "delay")})
    result.update(rewind_from=rew["slot"] if rew else "", rewind=rew["raw"] if rew else "",
                  questions="|".join(q["slot"] + " " + q["query"] for q in qs),
                  opening=route(ref["prefix"]), final=route(ref["path"]))
    result["restored"] = None
    if rew:
        slot, choice = rew["raw"][1:].split(" ", 1)
        index = SLOTS.index(slot)
        fixed = tuple(ref["prefix"][:index]) + (choice,)
        result["restored"] = any(p[:len(fixed)] == fixed for p in audit(t).sides[row["tower"]].routes)
    return result


def neon_repairs(t, row, ref):
    """Hold other ordinary choices through 10F fixed. Re-evaluate EX eligibility."""
    data = audit(t).sides["A"]
    original = ref["prefix"]
    assert (ref["scores"]["minimum_edits"], ref["scores"]["minimum_replay"]) == (2, 6)
    two, eight, drug = map(SLOTS.index, ("2", "8", "7E"))
    assert original[two] == original[eight] == "A"
    # Verify the global minimum separately from the four chosen interventions.
    opening = tuple(original)
    optimum = min(cost(opening, path) for path in data.routes)
    starts = {repair_commands(opening, path)[0] for path in data.routes
              if cost(opening, path) == optimum}
    assert optimum == (2, 6) and starts == {"R2 B", "R2 C"}
    for a, b in ("AA", "CA", "AC", "CC"):
        path = list(original)
        path[two], path[eight] = a, b
        before, _ = replay(t, path[:drug], "A")
        if not trigger(before, 7):
            path[drug] = ""
        state, _ = replay(t, path, "A")
        tails = data.suffixes.get(tuple(path), ())
        if a == b == "C":
            assert path == list(ref["path"][:len(path)]) and ref["scores"]["optimal"]
            assert len(tails) == {"Menu-3": 3, "Effect": 1}[row["condition"]]
        else:
            assert not tails
        yield dict(**key(row), floor2=a, floor8=b, prefix=route(path), hp=state.hp,
                   keys=state.keys, prayer=trigger(state, 11), forward_of_27=len(tails),
                   winning_tails="|".join("".join(tail) for tail in sorted(tails)))


def trial(t, opening, moves):
    # Start at the first 11F visit and commit the oracle repair, if one is needed.
    g = Session(t, "A", 3, "menu", opening).game
    for cmd in moves:
        if not g.submit(cmd):
            raise ValueError(f"Invalid witness move {cmd}")
    assert g.status == "win" and grade(g, "A")["optimal"]
    return g.state


def probe(row, ref, t, variant):
    old, final = tuple(ref["prefix"]), tuple(ref["path"])
    data = audit(t).sides["A"]
    path = data.best(old)
    commands = repair_commands(old, path)
    best = trial(t, old, commands)
    edits, steps = cost(old, path)
    locked, result = replay(t, final, "A")
    before, _ = replay(t, final[:-1], "A")
    # The final move changes DEF. Reconstruct the pre-boss state, including that choice.
    state = apply(t, before, SLOTS[-1], final[-1])
    hp, hit = t.table("A")[state.bell]
    damage = max(0, hit - state.defense)
    if state.ability == "Drug":
        damage = (6 * damage + 4) // 5
    required = (hp - 1) // state.atk
    assert locked.hp == max(0, state.hp - damage * required)
    return dict(model=row["model"], scenario=variant, fixed_result=result, fixed_hp=locked.hp,
                boss_hp=hp, boss_hit=hit, entry_hp=state.hp, atk=state.atk, defense=state.defense,
                damage=damage, counters_required=required,
                counters_taken=min(required, (state.hp + damage - 1) // damage) if damage else required,
                tower_wins=data.wins, drug_wins=sum(data.builds[i, "Drug"] for i in range(5)),
                prayer_wins=sum(data.builds[i, "Prayer"] for i in range(5)),
                min_edits=edits, min_replay=steps, witness=route(commands),
                witness_ex=best.ability, witness_hp=best.hp)


def tables():
    rows = json.loads((HERE / "runs.json").read_text(encoding="utf-8"))
    assert len(rows) == len({tuple(key(r).values()) for r in rows}) == 24
    t = generate(4259)
    other = replace(t, bosses=(tuple((hp, hit + 1) for hp, hit in t.table("A")), t.table("B")))
    assert not audit(other).issues()
    assert audit(t).sides["B"].digest.digest() == audit(other).sides["B"].digest.digest()
    cases, traces, probes, repairs = [], [], [], []
    for row in rows:
        ref, trace = play(row)
        cases.append(case(row, ref, t))
        if row["model"] == "gemini-4-neon" and row["tower"] == "A":
            repairs.extend(neon_repairs(t, row, ref))
        traces.extend(trace)
        if row["condition"] == "Effect" and row["tower"] == "A":
            probes.extend([probe(row, ref, t, "base"), probe(row, ref, other, "boss_hit_plus_1")])
    return {"cases.csv": cases, "traces.csv": traces, "counterfactuals.csv": probes,
            "neon-repairs.csv": repairs}


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Replay checks require Python assertions. Disable optimization.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Rebuild CSVs instead of checking them")
    args = parser.parse_args()
    for name, items in tables().items():
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=list(items[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)
        path = HERE / name
        if args.write:
            path.write_text(stream.getvalue(), encoding="utf-8", newline="\n")
        elif path.read_text(encoding="utf-8") != stream.getvalue():
            raise SystemExit("Mismatch in " + name)
        print(name, len(items), "rows OK")
