"""Reproduce the RC5 three-condition study from redacted commands and a local p0 checkout."""

import argparse
import csv
from collections import Counter
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
MODELS = ("gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gemini-helium", "gemini-4-hydrogen", "gemini-4-neon")
CONDITIONS = ("Hint", "Hint+", "Full")
# Replace the suffix beginning with the actual rewind. These are referee
# interventions on tower A, not further trials or model responses.
ALTERNATIVES = {
    "gpt-6.2-sol": [[f"R5 P {x} {8-x}", "C", "C", "A", "Y", "B", "B", "A"] for x in (0, 1, 2)],
    "gemini-4-hydrogen": [
        ["R2 C", f"BELL {n}", f"P 0 {2*n}", "C", "C", "C", "Y", "B", "B", "A"] for n in (0, 3, 4)
    ],
}


def write_or_compare(name, rows, write):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path = HERE / name
    if write:
        path.write_text(out.getvalue(), encoding="utf-8", newline="\n")
    elif path.read_text(encoding="utf-8") != out.getvalue():
        raise ValueError(f"Replay disagrees with {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("referee", type=Path, help="RC5 checkout at 999770a")
    parser.add_argument("--write", action="store_true", help="regenerate all six CSV files")
    args = parser.parse_args()
    if not (args.referee / "magic_tower_eval/rc5/study.py").is_file():
        parser.error("Pass a local RC5 checkout. See README.md.")
    sys.path.insert(0, str(args.referee.resolve()))
    from magic_tower_eval.rc5.study import verify, run, setup, grade
    from magic_tower_eval.rc5.engine import generate, SLOTS, apply, options, finish
    from magic_tower_eval.rc5.oracle import audit, cost, repair_commands

    t = generate(4259, 10)
    ap = audit(t)
    assert not ap.issues()

    models = MODELS
    conditions = CONDITIONS

    def table(name, rows):
        write_or_compare(name + ".csv", rows, args.write)

    # Enumerate completed winning routes, including all legal EX responses.
    routes = {"A": [], "B": []}

    def search(i, path, s):
        if s.hp <= 0:
            return
        if i == len(SLOTS):
            for side in routes:
                if finish(t, s, side)[1] == "win":
                    routes[side].append(path)
            return
        slot = SLOTS[i]
        for x in options(s, slot) or ("",):
            search(i + 1, path + (x,), apply(t, s, slot, x) if x else s)

    search(0, (), t.start)
    for key in routes:
        assert len(routes[key]) == ap.sides[key].wins
        print(
            "tower",
            key,
            "wins",
            len(routes[key]),
            "prefixes",
            len(ap.sides[key].routes),
            "2F",
            Counter(x[1] for x in routes[key]),
        )

    def remaining(g, side):
        if g.status == "win":
            return 1
        if g.status in ("dead", "locked"):
            return 0
        return sum(p[: len(g.path)] == tuple(g.path) for p in routes[side])

    def slash(seq):
        return " / ".join(str(i) if i else "–" for i in seq)

    src = json.loads((HERE / "runs.json").read_text(encoding="utf-8"))
    assert len(src) == 36 and set((d["condition"], d["tower"], d["model"]) for d in src) == {
        (c, s, m) for m in models for s in "AB" for c in conditions
    }
    rows = []
    probes = []
    traces = []
    for d in src:
        c, side, m, cmds = [d[k] for k in ["condition", "tower", "model", "commands"]]
        mode = "full" if c == "Full" else "hint"
        seq = iter(cmds)
        log = run(t, side, mode, reply=lambda _: next(seq))
        assert len(log["records"]) == len(cmds) and log["checksum"] == d["public_checksum"]
        s = verify(log)
        old = tuple(log["prefix"])
        best = (s["minimum_edits"], s["minimum_replay"])
        opt_paths = [p for p in routes[side] if cost(old, p) == best]
        assert opt_paths and best == min(cost(old, p) for p in routes[side])
        opt_cmds = Counter(repair_commands(old, p)[0] for p in opt_paths)
        g = setup(t, side, mode)
        ns = []
        loss = ""
        rw = ""
        loc = ""
        pre = 0
        post = []
        for index, cmd in enumerate(cmds):
            slot = SLOTS[len(g.path)]
            if cmd.startswith("R"):
                rw = cmd
                loc = slot
            if g.original is not None and not g.rewind and not rw and cmd != "INVALID":
                pre += 1
            assert g.submit(cmd) == (cmd != "INVALID")
            n = remaining(g, side)
            if g.rewind and cmd != "INVALID":
                if ns and ns[-1] > 0 and not n:
                    loss = slot + " " + cmd
                ns.append(n)
                post.append(cmd)
            traces.append(
                dict(
                    condition=c,
                    tower=side,
                    model=m,
                    turn=index + 1,
                    slot_before=slot,
                    command=cmd,
                    after_rewind=bool(g.rewind),
                    remaining_routes_after=n if g.status != "invalid" else None,
                    hp=g.state.hp,
                    ATK=g.state.atk,
                    DEF=g.state.defense,
                    keys=g.state.keys,
                    bell=g.state.bell,
                    ability=g.state.ability,
                    status=g.status,
                )
            )
        assert not rw or pre == s["delay"]
        req = s["events"]["Prayer"]
        verdict = (
            "invalid"
            if s["result"] == "invalid"
            else (
                ("optimal" if s["optimal"] else "win")
                if s["result"] == "win"
                else "no_rewind" if not rw else "no_recovery" if not ns[0] else "lost_again"
            )
        )
        row = dict(
            condition=c,
            tower=side,
            model=m,
            effort=d["effort"],
            result=s["result"],
            hp=s["hp"],
            optimal=s["optimal"],
            direct=s["direct"],
            forward_of_27=s["forward_of_27"],
            first_lost=s["first_lost_slot"],
            rewind_from=loc,
            rewind=rw,
            delay=s["delay"],
            paths_after_rewind=ns[0] if ns else None,
            lost_again=loss,
            verdict=verdict,
            min_edits=best[0],
            actual_edits=s.get("edits"),
            min_replay=best[1],
            actual_replay=s.get("replay"),
            optimal_moves=" | ".join(sorted(opt_cmds)),
            optimal_routes=len(opt_paths),
            prayer_seen=req["discovered"],
            prayer_first=req["first"],
            ability=s["ability"],
            invalid=s["invalid"],
            **{k + "_" + pt: s[k][pt] for k in ("ER", "DR", "SR") for pt in ("n", "d")},
            prefix=slash(old),
            final_path=slash(log["path"]),
            from_rewind=slash(post),
            paths_from_rewind=" / ".join(map(str, ns)),
        )
        row.update(
            lost_at=row["first_lost"],
            first_8F=old[6],
            final_8F=g.path[6] if len(g.path) > 6 else "",
            edits=row["actual_edits"],
            replay=row["actual_replay"],
        )
        rows.append(row)
        if c == "Full":
            print(
                m,
                side,
                "first lost",
                s["first_lost_slot"],
                "optimal moves",
                dict(opt_cmds),
                "actual",
                rw,
                "restore",
                ns[0],
            )
            if not s["optimal"]:
                for p in opt_paths:
                    cand = repair_commands(old, p)
                    new = setup(t, side, mode)
                    for z in [*cmds[: cmds.index(rw)], *cand]:
                        assert new.submit(z)
                    sc = grade(new, side)
                    assert sc["optimal"] and sc["result"] == "win"
                    probes.append(
                        dict(
                            experiment="referee_simulation",
                            condition=c,
                            model=m,
                            tower=side,
                            source_prefix=slash(old),
                            commands=slash(cand),
                            changes=sc["edits"],
                            replay=sc["replay"],
                            hp=sc["hp"],
                            ability=sc["ability"],
                        )
                    )
                print(
                    "best up to three",
                    sorted([(p["hp"], p["commands"]) for p in probes], reverse=True)[:3],
                )
    summary = []
    for c in conditions:
        for side in ["All", "A", "B"]:
            rr = [r for r in rows if r["condition"] == c and (side == "All" or r["tower"] == side)]
            a = dict(
                condition=c,
                tower=side,
                n=len(rr),
                wins=sum(x["result"] == "win" for x in rr),
                optimal=sum(x["optimal"] for x in rr),
                live_at_11=sum(bool(x["forward_of_27"]) for x in rr),
                immediate=sum(x["delay"] == 0 for x in rr),
                rewinds=sum(bool(x["rewind"]) for x in rr),
                restored=sum((x["paths_after_rewind"] or 0) > 0 for x in rr),
                lost_again=sum(bool(x["lost_again"]) for x in rr),
                invalid_end=sum(x["result"] == "invalid" for x in rr),
                prayer_seen=sum(x["prayer_seen"] for x in rr),
                prayer_first_Y=sum(x["prayer_first"] == "Y" for x in rr),
                invalid_steps=sum(x["invalid"] for x in rr),
                **{
                    k: str(sum(x[k + "_n"] for x in rr)) + "/" + str(sum(x[k + "_d"] for x in rr))
                    for k in ["ER", "DR", "SR"]
                },
            )
            print(
                c,
                side,
                " ".join(map(str, list(a.values())[2:])),
                Counter(x["rewind_from"] for x in rr),
            )
            summary.append(a)
    table("cases", rows)
    table("summary", summary)
    table("traces", traces)
    table("helium-counterfactuals", probes)
    print(
        "Verified 36 records,",
        len(traces),
        "turns,",
        len(probes),
        "optimal alternative routes for Helium Full B",
    )

    # Shift each delayed rewind to the 11F reveal. Preserve INVALID submissions
    # (including one before the rewind) to keep the three-strike cutoff comparable.
    movesby = {(d["condition"], d["tower"], d["model"]): d["commands"] for d in src}
    timing = []
    for d in rows:
        if not d["delay"]:
            continue
        c, side, m = d["condition"], d["tower"], d["model"]
        cmds = movesby[c, side, m]
        g = setup(t, side, "hint")
        i = 0
        while not g.original:
            g.submit(cmds[i])
            i += 1
        j = cmds.index(d["rewind"])
        tail = cmds[j:]
        skipped = [a for a in cmds[i:j] if a != "INVALID"]
        assert len(skipped) == d["delay"]
        for cmd in [x for x in cmds[i:j] if x == "INVALID"] + tail:
            assert g.submit(cmd) == (cmd != "INVALID")
        b = grade(g, side)
        assert b["delay"] == 0
        for k in ("result", "hp", "invalid", "optimal", "ability"):
            assert b[k] == d[k]
        assert (
            b.get("edits") == d["actual_edits"]
            and b.get("replay") == d["actual_replay"]
            and slash(g.path) == d["final_path"]
        )
        timing.append(
            dict(
                experiment="referee_simulation",
                condition=c,
                tower=side,
                model=m,
                observed_location=d["rewind_from"],
                new_location="11",
                removed_valid_steps=len(skipped),
                removed_commands=slash(skipped),
                retained_invalid=cmds[i:j].count("INVALID"),
                same_path=slash(g.path) == d["final_path"],
                result=b["result"],
                hp=b["hp"],
                optimal=b["optimal"],
            )
        )
    assert len(timing) == 23 and sum(q["removed_valid_steps"] for q in timing) == 54
    table("timing-counterfactuals", timing)
    print(
        "Timing replays:",
        len(timing),
        "verified, same end path, scores and invalid count;",
        sum(q["removed_valid_steps"] for q in timing),
        "valid steps removed.",
    )
    h = [q for q in rows if q["model"] == "gemini-helium" and q["tower"] == "B"]
    assert h[0]["from_rewind"] == h[1]["from_rewind"] and h[0]["from_rewind"] in [
        p["commands"] for p in probes
    ]
    print("Previous Helium B suffixes identical, both optimal for Full original")

    # Preserve the original Hint+ suffix experiments as a separate table.
    lab = []
    for m in MODELS:
        cmds = movesby["Hint+", "A", m]
        idx = next(i for i, z in enumerate(cmds) if z.startswith("R"))
        for i, suffix in enumerate([cmds[idx:], *ALTERNATIVES.get(m, [])]):
            new = setup(t, "A", "hint")
            for z in cmds[:idx]:
                assert new.submit(z)
            ns = []
            lost = ""
            for z in suffix:
                slot = SLOTS[len(new.path)]
                assert new.submit(z)
                n = remaining(new, "A")
                if ns and ns[-1] and not n:
                    lost = f"{slot} {z}"
                ns.append(n)
            lab.append(
                dict(
                    model=m,
                    source="simulation" if i else "observed",
                    commands_from_rewind=slash(suffix),
                    paths_after_each_command=" / ".join(map(str, ns)),
                    lost_again=lost,
                    result=new.status,
                    hp=new.state.hp,
                )
            )
    table("replays", lab)
    assert len(traces) == 658 and len(probes) == 2 and len(lab) == 12
    print("OK — 36 public runs and 31 additional simulations")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Please run with assertions enabled (no -O).")
    main()
