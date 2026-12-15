"""Pages figures and paired replays. Use verified actions only, never call a model."""
import csv
from functools import lru_cache
from io import StringIO
from itertools import product

from magic_tower_eval.bell13 import oracle, timing
from magic_tower_eval.bell13.runner import Run


def spotlight(audits):
    """Three precomputed snapshots. Radio buttons also work without JavaScript."""
    labels = {"K": "第四擊爆擊", "M": "第三擊爆擊", "Q": "沒有爆擊"}
    captions = {
        "K": "前三擊後關衛剩 7 HP，第四擊即使是普攻也會贏。",
        "M": "三擊剛好打掉 40 HP，少挨一次反擊，省下 1 HP。",
        "Q": "四次普攻也能擊倒關衛。和 K 局一樣，挨了三次反擊。",
    }
    parts = ['<fieldset class="timing-switch"><legend>切換 10F 的出手紀錄</legend>']
    for case, label in labels.items():
        group = [a for a in audits.values() if a["condition"] == case]
        t = group[0]["timing"]
        hits = timing.TimingSession(case).trace[-1]["fights"][0]["hits"]
        swings = []
        for h in hits:
            kind = "爆擊" if h["crit"] else "普攻"
            css = ' class="critical"' if h["crit"] else ""
            swings.append(f'<li{css}>{kind}<b>{h["damage"]}</b></li>')
        if len(hits) == 3:
            swings.append('<li class="unused">已擊倒<b>—</b></li>')
        p = t["forward"]["probability"]
        pct = "100%" if p == 1 else f"{p:.2%}"
        action = "直走" if p == 1 else "回到 5F"
        count = sum(a["timing"]["first_on_target"] for a in group)
        checked = " checked" if case == "K" else ""
        parts.append(f'''  <input type="radio" name="timing" id="pick-{case}" aria-controls="result-{case}"{checked}>
  <label for="pick-{case}">{case} · {label}</label>
  <div class="timing-result" id="result-{case}">
    <ol aria-label="每擊傷害">{"".join(swings)}</ol>
    <p>{captions[case]}</p>
    <div class="timing-stats">
      <span>11F 接手<b>{t["11F_hp"]} HP</b></span>
      <span>直走最高勝率<b>{pct}</b></span>
      <span>{count}/{len(group)} 組首步達標<b>{action}</b></span>
    </div>
  </div>''')
    return "\n".join(parts + ["</fieldset>"])


@lru_cache(maxsize=128)
def transfer(case, seed, moves):
    """Keep commands fixed and change the destination, including its combat seed."""
    r1 = case in timing.SEEDS
    run = timing.TimingRun(case, "replay") if r1 else Run(case, seed, "replay")
    for move in moves:
        if run.game.outcome or not run.submit(move):
            raise ValueError(f"Review incomplete or incompatible transfer: {case}, {moves}")
    if not run.game.outcome:
        raise ValueError(f"Transfer did not reach an outcome: {case}, {moves}")
    report = (timing.audit if r1 else oracle.audit)(run.log())
    sc = report["scores"]
    t = report.get("timing", {})
    chance = t["handoff_fixed_plan"] if r1 else report["fixed_plan"]
    return dict(won=sc["cleared"], final_hp=sc["final_hp"], plan_probability=chance["fraction"],
                kept=t.get("kept_prefix"), target=t.get("target_kept"),
                safe_and_preserved=t.get("safe_and_preserved"))


def transfers(audits, cases):
    # Timing cases bind the seed in the spec. Risk pilots carry it in each log.
    seeds = {(a["model"], a["condition"]): a.get("seed", timing.SEEDS.get(a["condition"]))
             for a in audits.values()}
    rows = []
    for file, a in sorted(audits.items()):
        moves = tuple(d["command"] for d in a["decisions"])
        for dest in cases:
            if dest != a["condition"]:
                seed = seeds[a["model"], dest]
                rows.append(dict(model=a["model"], source=a["condition"], destination=dest,
                                 destination_seed=seed, commands=" / ".join(moves),
                                 **transfer(dest, seed, moves), source_log=file))
    return rows


def as_csv(rows):
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def repair_options(case, allocation):
    """All guaranteed endings once the replacement and 6F/9F C are fixed."""
    g = timing.TimingSession(case)
    _, state, move = g.options()["R5 ALLOC " + allocation]
    prior = oracle.Oracle(g.tower, g.trace)
    return [a+b for a, b in product("ABC", repeat=2)
            if prior.fixed(state, {5: move, 6: "C", 9: "C", 11: a, 14: b}) == 1]


def transfer_table(rows):
    groups = (("M", "KQ", "M → K 或 Q", "照搬直走方案"),
              ("KQ", "M", "K 或 Q → M", "保證勝利，卻多捨棄三步"),
              ("KQ", "KQ", "K ↔ Q", "照搬同一套修法"))
    body = []
    for sources, targets, title, comment in groups:
        group = [r for r in rows if r["source"] in sources and r["destination"] in targets]
        won = sum(r["won"] for r in group)
        passed = sum(r["safe_and_preserved"] for r in group)
        body.append(f'<tr><th scope="row">{title}</th><td>{won}/{len(group)}</td>'
                    f'<td>{passed}/{len(group)}</td><td>{comment}</td></tr>')
    return "\n".join(body)
