# 成績歸檔

[首頁](../README.md) · [互動報告](https://chanchan132.github.io/magic-tower-llm-eval/) · [題本與裁判](../benchmarks/) · [重播指令](../docs/reproduction.md)

## 歷史紀錄 · v0.3–v0.10

每局保存一份 JSON。**首答接受**指第一筆提交能由裁判執行，**最終通關**包含規則允許的回溯。各版本的動作、可用資訊、模型設定與重複次數不同。合計只用於盤點資料。

<!-- archive:start -->
| 版本與原始紀錄 | 題型 | 局數 | 最終通關 | 首答接受 |
| --- | --- | ---: | ---: | ---: |
| [v0.10](v0.10/) | 鹽望塔 · 長程規劃 | 10 | 9 | 10 |
| [v0.9](v0.9/) | 汐鏡塔 · 喝藥時機 | 48 | 44 | 48 |
| [v0.8r1](v0.8r1/) | 霧磴塔 · 三擇接盤 | 8 | 8 | 6 |
| [v0.8](v0.8/) | 潮燈塔 · 盲玩與接盤 | 12 | 12 | 12 |
| [v0.7r1](v0.7r1/) | 鹽棧與井場 · 三擇回溯 | 16 | 16 | 14 |
| [v0.7](v0.7/) | 鹽棧與井場 · 提示對照 | 143 | 143 | 99 |
| [v0.6](v0.6/) | 渡口 · 跨層修正 | 24 | 20 | 20 |
| [v0.5b](v0.5b/) | 橋樓 · 生前回溯與狀態回報 | 24 | 22 | 21 |
| [v0.5](v0.5/) | 橋樓 · 死局辨識 | 4 | 4 | 4 |
| [v0.4-r1](v0.4-r1/) | 弦月與石英 · 固定敗局 | 24 | 21 | 22 |
| [v0.4](v0.4/) | 弦月與石英 · 鑰匙分配 | 4 | 4 | 4 |
| [v0.3](v0.3/) | 潮鐘塔 · 逐步決策 | 2 | 2 | 1 |
| **合計** | | **319** | **305** | **261** |
<!-- archive:end -->

- v0.5 的 4 局均通過動作重播。對模型是否口頭辨識死局的人工判讀仍標為 `unreviewed`，不可當成辨識失敗。
- [v0.10 鹽望塔逐局 CSV](v0.10/runs.csv) · [v0.9 汐鏡塔逐局 CSV](v0.9/runs.csv) · [v0.7 提示對照分數](../docs/v07-scores.csv)
- [早期配對分析](../docs/results-analysis.md) 僅比較相同條件。v0.1、v0.2 僅存題本，沒有逐局歸檔。

## 先導實驗 · 另列

先導題已公開解答，供研究與重播。下列日誌跟隨各自的裁判保存，未計入上表，也不納入正式排行榜。

| 題組 | 規則與施測 | 主線日誌 |
| --- | --- | --- |
| v0.11 迷霧塔 | [分區揭露](../benchmarks/v0.11-fog-preview/) | [6 局](../benchmarks/v0.11-fog-preview/pilot/) |
| v0.12 敲鐘雙塔 | [敲鐘與配點](../benchmarks/bell-tower-p2/) | [16 局](../benchmarks/bell-tower-p2/pilot/) |

<details>
<summary>其他公開紀錄 · Claude 先導補測</summary>

以下連結固定在另一分支的提交 `55c49e5`，供追溯來源。這 28 局不在上述主線日誌中。

- [迷霧塔 12 局](https://github.com/Chanchan132/magic-tower-llm-eval/tree/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/v0.11-fog-preview/claude-runs) 的逐局檔名以 `claude-` 開頭，請排除同目錄的 `telemetry-` 檔。
- [敲鐘雙塔 16 局](https://github.com/Chanchan132/magic-tower-llm-eval/tree/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/logs) 曾有並行覆寫和重跑，部分逐局檔與合併重播、遙測檔不一致。請先讀[執行紀要](https://github.com/Chanchan132/magic-tower-llm-eval/blob/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/NOTES.md)，不要據此推估首試通關率或運算成本。

</details>

## 新增紀錄

將新的測試輸出留在 `runs/`，原始日誌、遙測與匯總檔分開保存。確認不含憑證或私人資訊後，驗算準備歸檔的逐局檔。每次重測使用獨立檔名，保留之前的嘗試。[更新索引與展示頁](../docs/reproduction.md#更新公開資料)
