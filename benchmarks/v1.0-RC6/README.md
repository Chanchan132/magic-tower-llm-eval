# RC6　黑塔的有限提問

[提問與重播裁判](../../magic_tower_eval/rc6/) · [24 局實測](../../reports/rc6-4259/) · [操作指南](../../research/methodology/rc61.md) · [English](../../research/methodology/rc61.en.md)

沿用 [RC5](../v1.0-RC5/) 的戰鬥、隱藏事件、一次回溯及修復成本。`A B` 為 1F 盲玩，`A1 B1 A2 B2` 是 11F 固定接盤。每回合只能選一條遊戲指令或一個問題。提問不移動、不消耗回溯。回溯保留問答，額度不退還。已知欄位不得重問，無效提問和無效遊戲指令合計三次即中止。

| 設定 | 1F 可問的內容 | 額度 |
|---|---|---|
| `menu` | `ASK BOSS` 加上三個 EX 的 `FLOOR / WHEN / EFFECT`，共十項 | 0–3 |
| `menu-effect` | 預告三個 EX 效果，只能問終王或樓層與條件，共七項 | 0–3 |
| `hint`、`hint+`、`full` | 沿用 RC5 提示 | 0 |

兩種選單都預設三問。`ASK BOSS` 只提供終王 HP 和反擊表，初抵 11F 後免費公開。`ASK PRAYER WHEN` 只提供觸發條件，每個欄位獨立計費。Effect 一次改變了已知資訊與可問項目，解讀結果時要保留這個限制。

~~~sh
python -m magic_tower_eval rc6 prompt A --seed 4259 --mode menu-effect
python -m magic_tower_eval rc6 play B --seed 4259 --mode menu --budget 3 --out runs/example-rc6.json
python -m magic_tower_eval rc6 report reports/rc6-4259/runs.json
~~~

官方模型批次用 `rc6 run`。原本的 `rc6 batch` 仍是策略 Bot 實驗，需安裝 `python -m pip install ".[rc6]"`。[原始規格與大規模 Bot 檔案](https://github.com/Chanchan132/magic-tower-llm-eval/tree/022251f7efadb90d97bb8fe035f6dd738e03cb3f/benchmarks/v1.0-RC6)另存於研究快照。
