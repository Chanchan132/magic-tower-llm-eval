# RC5　黑塔的資訊條件

[15 層裁判](../../magic_tower_eval/rc5/) · [36 局實測](../../reports/rc5-4259/) · [操作指南](../../research/methodology/rc61.md) · [English](../../research/methodology/rc61.en.md)

模型在 1F、6F、11F 依序看見五層地圖。4F 敲鐘取得點數，同時強化終王。5F 分配點數。三處隱藏事件只在進入該層且達成條件時提供，先決定接受或拒絕，再選普通行動。死前可從首次抵達 11F 起回溯一次。

| 開局設定 | 每回合主動提供的資訊 |
|---|---|
| `hint` | 說明塔內有隱藏 EX |
| `hint+` | 再提示「部分特殊事件的觸發條件可能與持有資源的多寡有關，持有更多資源未必能解鎖更多事件。」 |
| `full` | 公開三個事件的樓層、條件與效果，終王表仍在 11F 揭露 |

~~~sh
python -m magic_tower_eval rc5 prompt A --seed 4259 --mode hint+
python -m magic_tower_eval rc5 play A1 --seed 4259 --mode full --out runs/example-rc5.json
python -m magic_tower_eval rc5 verify reports/rc5-4259/runs.json
~~~

`A B` 為盲玩，`A1 B1 A2 B2` 是固定接盤。`F1 F2 F3 F4` 是額外的配點對照，需有相應證書的種子，例如 4260。明寫 `--seed` 可避免歷史單局預設 4203 與批次預設 4259 混用。4259 實測沿用 Barrier 扣 10 HP。`--barrier 8` 僅供獨立試算。

[原始規格與策略 Bot 證據](https://github.com/Chanchan132/magic-tower-llm-eval/tree/999770af783cc48eea788662f1ae13c541d908d8/benchmarks/v1.0-RC5)
