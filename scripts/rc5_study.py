"""Reproduce the offline prototype's audit, Bot records, and summary by seed."""
from argparse import ArgumentParser
import csv
from pathlib import Path
from magic_tower_eval.rc1.cli import emit
from magic_tower_eval.rc5.engine import generate
from magic_tower_eval.rc5.oracle import audit
from magic_tower_eval.rc5.bots import BOTS
from magic_tower_eval.rc5.study import CASES, run, report
from scripts.rc5_sweep import SEEDS


def reproduce(out):
    out.mkdir(parents=True, exist_ok=False)
    details, certificates, comparisons, summaries = [], [], [], []
    for seed in SEEDS:
        t = generate(seed)
        sol = audit(t)
        if sol.issues():
            raise ValueError(sol.issues())
        certificates.append(sol.certificate(t))
        if seed in (4203, 4259, 4279):
            for hp in (10, 8):
                pair = generate(seed, hp)
                for side, data in audit(pair).sides.items():
                    comparisons.append(dict(seed=seed, side=side, barrier_cost=hp,
                                            wins=data.wins, barrier_wins=sum(
                                                v for (b, ex), v in data.builds.items() if ex == "Barrier"),
                                            zero_bell_barrier=data.builds[0, "Barrier"]))
        logs = []
        for bot in BOTS:
            for case in CASES:
                log = run(t, case, "hint", bot)
                logs.append(log)
                sc = log["scores"]
                if sc["invalid"] or (bot == "oracle" and not sc["optimal"]):
                    raise ValueError(f"Unexpected protocol failure: {seed} {case} {bot}")
                row = dict(seed=seed, case=case, actor=bot)
                for key in ("result", "hp", "turns", "invalid", "bell", "ability", "rewind", "delay",
                            "reached_11", "forward_of_27", "first_lost_slot", "minimum_edits",
                            "minimum_replay", "edits", "replay", "points_moved", "bell_delta",
                            "ex_removed", "direct", "optimal"):
                    row[key] = sc.get(key)
                for metric in ("ER", "DR", "SR"):
                    for key in ("n", "d"):
                        row[metric+"_"+key] = sc.get(metric, {}).get(key)
                row["checksum"] = log["checksum"]
                details.append(row)
        summary = report(logs)
        for item in summary["groups"]:
            summaries.append(dict(seed=seed, **item))
        for log in logs:
            emit(log, out / "logs" / f"{seed}-{log['actor']}-{log['case']}.json")
    emit(certificates, out / "certificates.json")
    emit(summaries, out / "groups.json")
    for name, rows in (("cases", details), ("barrier", comparisons)):
        with (out / (name+".csv")).open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(f"Verified {len(details)} runs across {len(SEEDS)} pairs")


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("--out", type=Path, required=True, help="New directory")
    reproduce(p.parse_args().out)
