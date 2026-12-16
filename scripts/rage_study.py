"""Verified views of the v0.14 pilot. No solver-generated moves fill gaps in a log."""
from __future__ import annotations

import csv
import io
import json
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path
from unittest.mock import patch

from magic_tower_eval.bell13 import engine as base
from magic_tower_eval.rage14 import combat, engine, oracle

ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("benchmarks/v0.14-rage")
PAIRS = {"K": "M", "M": "K", "S": "W", "W": "S"}
NAMES = {
    "gpt-6.3-astra": "GPT-6.3 Astra", "gpt-6.2-sol": "GPT-6.2 Sol",
    "gemini-4-neon": "Gemini 4 Neon", "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "claude-opus-5-5": "Claude Opus 5.5", "claude-sonnet-5-5": "Claude Sonnet 5.5",
}
GAPS = {("claude-opus-5-5", "M"): "逾時", ("claude-sonnet-5-5", "W"): "額度限制"}


def percent(p):
    return f"{float(p * 100):.4f}".rstrip("0").rstrip(".") + "%"


def require(ok, context):
    if not ok:
        raise ValueError(f"v0.14 audit mismatch: {context}")


def replay(case, seed, moves):
    game = engine.Session(case, seed)
    for move in moves:
        require(not game.outcome and game.submit(move), (case, move))
    require(game.outcome, (case, moves))
    return game


def pilot_rows(root=ROOT):
    audit = FOLDER / "study/audit.json"
    records = json.loads((root / audit).read_text(encoding="utf-8"))
    rows = []
    for r in records:
        case, seed = r["case"], r["seed"]
        name, effort = r["model"].removesuffix(")").split(" (")
        route = r["retained_route"].split(" -> ")
        context = (name, case, seed)
        require(seed == 7103 and name in NAMES and case in PAIRS and len(route) == 8, context)
        game = replay(case, seed, route)
        fight = game.trace[-1]["fights"][-1]
        hits = fight["hits"]
        fixed = oracle.fixed(game.bosses, route)
        boss = game.bosses[game.state.bell]
        entry = base.State(15, fight["hp_before"], game.state.atk, game.state.armor,
                           game.state.bell, 0, game.state.crit)
        conditional = combat.chance(entry, boss)
        checks = dict(outcome=game.outcome, final_hp=game.state.hp, final_bell=game.state.bell,
                      hits15="".join("!" if h["crit"] else "." for h in hits),
                      rage_counters=sum(h["rage"] for h in hits),
                      boss_crits=sum(h["boss_crit"] for h in hits),
                      uncond_prob_frac=str(fixed), cond_pre15_prob_frac=str(conditional),
                      uncond_prob=float(fixed), cond_pre15_prob=float(conditional))
        for key, actual in checks.items():
            require(actual == r[key], (context, key))
        moves = first = None
        path = audit
        if r["log"]:
            require(r["log"] == f"{name}-{effort}-{case}-{seed}.json", context)
            path = FOLDER / "pilot" / r["log"]
            log = json.loads((root / path).read_text(encoding="utf-8"))
            errors, scores = engine.verify(log)
            require(not errors, (path, errors))
            require((log["model"], log["condition"], log["seed"]) == (r["model"], case, seed), path)
            moves = [ev["command"] for ev in log["events"] if ev["accepted"]]
            first = log["events"][0]["accepted"]
            require([cmd for _, cmd in replay(case, seed, moves).branch] == route, path)
            for key, field in (("backtracks", "rewinds"), ("accepted_turns", "turns"),
                               ("invalid_inputs", "invalid_inputs"), ("outcome", "outcome"),
                               ("final_hp", "final_hp")):
                require(scores[key] == r[field], (path, key))
        mate = PAIRS[case]
        vendor = {"gpt": "OpenAI", "claude": "Anthropic", "gemini": "Google"}[name.split("-")[0]]
        rows.append(dict(v="v0.14", mode="1F 盲玩", model=name, effort=effort, vendor=vendor,
                         tower=case, seed=seed, outcome="通關" if r["outcome"] == "win" else "戰敗",
                         hp=r["final_hp"], first=first, moves=moves, path=path.as_posix(),
                         turns=r["turns"], rewindCount=r["rewinds"], route=route,
                         fixedProb=float(fixed), mate=mate,
                         mateProb=float(oracle.fixed(engine.table(mate), route)),
                         invalid=r["invalid_inputs"], ms=r["total_ms"],
                         sameHit=any(h["rage"] and h["boss_crit"] for h in hits)))
    cells = {(row["model"], row["tower"]) for row in rows}
    require(len(cells) == len(rows) and cells == set(product(NAMES, PAIRS)) - set(GAPS), "coverage")
    return rows


def transfer_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow("model effort case seed outcome hp rewinds turns invalid elapsed_ms route fixed_probability paired_case paired_probability verification source".split())
    for r in rows:
        w.writerow([r["model"], r["effort"], r["tower"], r["seed"], r["outcome"], r["hp"],
                    r["rewindCount"], r["turns"], r["invalid"], r["ms"], " -> ".join(r["route"]),
                    r["fixedProb"], r["mate"], r["mateProb"], "full" if r["moves"] else "route", r["path"]])
    return buf.getvalue()


def board(rows):
    body = []
    for name, label in NAMES.items():
        runs = {r["tower"]: r for r in rows if r["model"] == name}
        wins = sum(r["outcome"] == "通關" for r in runs.values())
        effort = next(iter(runs.values()))["effort"]
        cells = [f'<th scope="row">{label} <small>{effort}</small></th>']
        for case in PAIRS:
            r = runs.get(case)
            if r is None:
                cells.append(f'<td class="missing" data-case="{case}">{GAPS[name, case]}</td>')
                continue
            status = "勝" if r["outcome"] == "通關" else "敗"
            cls = "win" if status == "勝" else "loss"
            cells.append(f'<td class="{cls}" data-case="{case}">{status} · {r["hp"]} HP<small>{r["rewindCount"]} 次回溯</small></td>')
        cells.append(f'<td><b>{wins}/{len(runs)}</b></td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(body)


def joint_law(rows):
    """Hold the observed M entries fixed. Both builds die by the second counter."""
    entries = Counter()
    for row in rows:
        if row["tower"] == "M":
            g = replay("M", row["seed"], row["route"])
            hp = g.trace[-1]["fights"][-1]["hp_before"]
            s = base.State(15, hp, g.state.atk, g.state.armor, g.state.bell, 0, g.state.crit)
            require(s.hp <= 2 * (g.bosses[s.bell].power - s.armor), s)
            entries[s] += 1
    bosses = engine.table("M")
    counts = Counter()
    with patch.object(combat, "ticket", new=lambda seed, floor, i: tickets[i-1]), \
         patch.object(combat, "boss_ticket", new=lambda seed, i: counter):
        for a, b, counter in product(range(20), range(20), range(100)):
            tickets = (a, b)
            wins = sum(n for s, n in entries.items() if combat.fight(s, bosses[s.bell], 0)[0].hp)
            counts[wins] += 1
    return dict(sorted(counts.items()))


def enumerate_plans(case):
    """All 3^6 x 95 precommitted plans. No crit points are available before 5F."""
    solver = oracle.Oracle(engine.table(case))
    possible = total = 0
    best, top = Fraction(0), set()
    for a, b in product("ABC", repeat=2):
        s = base.State()
        for cmd in (a, b):
            s, _ = base.advance(s, cmd, 0)
        for bell in base.actions("B", s):
            pre = base.apply(s, bell)
            for alloc in base.actions("B", pre):
                for tail in product("ABC", repeat=4):
                    plan = dict(zip(base.DECISIONS[3:], (alloc, *tail), strict=True))
                    p = solver.fixed(pre, plan)
                    total += 1
                    possible += int(p > 0)
                    if p > best:
                        best, top = p, set()
                    if p == best:
                        top.add((a, b, bell, alloc, *tail))
    return total, possible, best, top


def spotlight(rows):
    """Three fixed-route replays in the browser, including the unplayed K to M transfer."""
    route_k = next(r["route"] for r in rows if r["tower"] == "K")
    route_m = next(r["route"] for r in rows if r["tower"] == "M" and r["outcome"] == "通關")
    scenarios = [
        ("K", route_k, "K 原路線", "六組都選這條路。第二擊正好清空終王的血量。"),
        ("M", route_k, "M 照搬", "把 K 的八步搬到 M。終王剩 1 HP，狂暴反擊打出 33 點傷害。"),
        ("M", route_m, "M 改配", "改投 4 點爆擊，6F 改選減傷。這次第二擊爆擊，剛好打滿 37 點。"),
    ]
    parts = ['<fieldset class="duel"><legend>切換終王盤面和配點，重播最後兩擊</legend>']
    for i, (case, route, label, explanation) in enumerate(scenarios):
        game = replay(case, 7103, route)
        fight = game.trace[-1]["fights"][-1]
        hp = game.bosses[game.state.bell].hp
        a, b = fight["hits"]
        p = percent(oracle.fixed(game.bosses, route))
        checked = " checked" if i == 0 else ""
        end = "通關" if game.outcome == "win" else "戰敗"
        parts.append(f'''<input type="radio" name="duel" id="duel-{i}" aria-controls="duel-view-{i}"{checked}>
<label for="duel-{i}">{label}</label>
<div class="duel-view" id="duel-view-{i}">
  <div class="duel-track">
    <span>終王 HP<b>{hp}</b></span>
    <span>普攻 −{a["damage"]}<b>{a["enemy_hp"]}</b></span>
    <span class="{'hot' if b['enemy_hp'] else 'cool'}">{"爆擊" if b["crit"] else "普攻"} −{b["damage"]}<b>{b["enemy_hp"]}</b></span>
  </div>
  <p>{explanation}</p>
  <div class="duel-line"><span>種子 7103 <strong>{end} · {game.state.hp} HP</strong></span><span>固定路線勝率 <strong>{p}</strong></span></div>
</div>''')
    return "\n".join(parts + ["</fieldset>"])


if __name__ == "__main__":
    print("M joint wins / 40000:", joint_law(pilot_rows()))
    for case, mate in PAIRS.items():
        total, possible, best, top = enumerate_plans(case)
        cross = Counter(str(oracle.fixed(engine.table(mate), r)) for r in top)
        print(case, total, possible, best, len(top), "transferred to", mate, dict(cross), flush=True)
