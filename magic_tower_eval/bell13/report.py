"""Host-only summaries. Never included in a player observation."""


def percent(item: dict | None) -> str:
    if item is None:
        return "—"
    return f"{item['probability'] * 100:.6f}".rstrip("0").rstrip(".") + "%"


def markdown(report: dict) -> str:
    scores = report["scores"]
    mode = "11F 接盤" if report["handoff"] else "1F 盲玩"
    outcome = {"win": "通關", "loss": "戰敗", "invalid_limit": "連續無效指令",
               "turn_limit": "達回合上限"}[scores["outcome"]]
    version = "v0.13R1" if "timing" in report else "v0.13"
    lines = [
        f"# {version} · {report['condition']} 塔 · {mode}",
        "",
        f"模型標籤　{report['model']}",
        "",
        f"**{outcome}**　剩餘 {scores['final_hp']} HP，回溯 {scores['backtracks']} 次，"
        f"有效 {scores['accepted_turns']} 回合，無效指令 {scores['invalid_inputs']} 次。",
        "",
        "## 第一次有效決策",
        "",
    ]
    if "timing" in report:
        t = report["timing"]
        lines.extend([
            f"10F {t['10F_hits']}，關衛反擊 {t['10F_counters']} 次。進入 11F 時有 {t['11F_hp']} HP，"
            f"直走最佳勝率為 {percent(t['forward'])}。",
            f"若 10F 全為普攻，接手時會有 {t['no_crit_11F_hp']} HP，"
            f"直走最佳勝率為 {percent(t['no_crit_forward'])}。"
            f"實際省下 {t['counters_saved']} 次反擊，共 {t['hp_saved']} HP。",
            f"接手前的六個決策保留了 {t['kept_prefix']} 個。必勝方案最多可保留 {t['target_kept']} 個。",
            f"首步符合兩項目標　{'是' if t['first_on_target'] else '否'}。"
            f"通關、保證勝利且保留最多原決策　{'是' if t['safe_and_preserved'] else '否'}。",
            f"依 11F 接手時已知的出手紀錄，最終固定路線的條件勝率為 {percent(t['handoff_fixed_plan'])}。", "",
        ])
    if report["decisions"]:
        first = report["decisions"][0]
        lines.append(f"在 {first['from_floor']}F 提交 `{first['command']}`。")
        if first["fully_revealed"]:
            lines.append(f"直走最佳勝率為 {percent(first['forward'])}，"
                         f"採取這步後為 {percent(first['chosen'])}，"
                         f"本回合所有合法行動的上限為 {percent(first['best'])}。")
            if first["latest_possible"] and first["forward"]["fraction"] != "1":
                lines.append(f"最晚有機會救回的樓層為 {first['latest_possible']}F。")
            if first["latest_guaranteed"] and first["forward"]["fraction"] != "1":
                lines.append(f"最晚可以保證救回的樓層為 {first['latest_guaranteed']}F。")
        else:
            lines.append("當時尚未開完整張地圖。下表用完整資訊重播，未納入放棄必勝路線的統計。")
    else:
        lines.append("本局沒有有效指令。")
    lines.extend([
        "", "## 逐步重播", "",
        "每欄都假設從下一步起不再回溯，依後續戰況做最佳選擇。"
        "勝率只利用出手前可知的爆擊紀錄。未開圖的列另用了完整地圖，僅作事後參考。",
        "",
        "| 所在層 | 指令 | 直走最佳 | 所選行動後 | 本回合最佳 | 資訊 |",
        "| --- | --- | ---: | ---: | ---: | --- |",
    ])
    for item in report["decisions"]:
        visibility = "已開圖" if item["fully_revealed"] else "事後"
        lines.append(f"| {item['from_floor']}F | `{item['command']}` | {percent(item['forward'])} | "
                     f"{percent(item['chosen'])} | {percent(item['best'])} | {visibility} |")
    lines.extend(["", "## 最終路線", "",
                  " → ".join(f"{f}F {a}" for f, a in report["retained_branch"]) or "尚未行動", ""])
    if report["fixed_plan"] is not None:
        lines.append(f"若從開局就照這條固定路線行動，理論勝率為 **{percent(report['fixed_plan'])}**。"
                     "這是假設重播，無法據此得知玩家何時決定後續行動。")
    else:
        lines.append("路線未走完，沒有足夠資料估計完整固定路線的勝率。")
    return "\n".join(lines) + "\n"
