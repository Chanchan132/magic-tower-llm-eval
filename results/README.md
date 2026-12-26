# 成績歸檔

[首頁](../README.md) · [互動報告](https://chanchan132.github.io/magic-tower-llm-eval/) · [題本與裁判](../benchmarks/) · [重播指令](../research/methodology/reproduction.md)

## v1.0-RC6 · 黑塔提問

[24 局與六軸](../reports/rc6-4259/) · [Neon 十局分析](../reports/neon-4259.md) · [兩處改動的反事實驗算](../reports/rc6-4259/neon-repairs.csv)

## v1.0-RC5 · 黑塔前瞻

[Hint、Hint+、Full 共 36 局](../reports/rc5-4259/) · [23 局提前回溯](../reports/rc5-4259/timing-counterfactuals.csv) · [Full 兩條替代路線](../reports/rc5-4259/helium-counterfactuals.csv) · [Hint+ 六組反事實重播](../reports/rc5-4259/replays.csv) · [互動對照](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/#sensitivity)

只測種子 `4259`，獨立呈現，未併入 RC4 成績。

## v1.0-RC4 · 計畫修正

[4203 與 4259 五組實測、5303 五組補充](../benchmarks/v1.0-RC4/study/) · [分項成績](../benchmarks/v1.0-RC4/study/rc4-scores.csv) · [330 份可驗算紀錄](../benchmarks/v1.0-RC4/study/logs/)

## v1.0-RC3 · 長王戰原型

[16 局首測與 8 局重測](../reports/rc3-261208/) · [公開指令與結果](../reports/rc3-261208/cases.csv) · [盲玩與接盤對照](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc3/)

## v1.0-RC2 · 分段穿透

[13 局盲玩和 12 局接盤](../benchmarks/v1.0-RC2/study/) · [兩版驗算表](../reports/rc1-rc2/) · [首達與最終 WCR](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc2/#wcr)

## v1.0-RC1 · 斷因塔

[RC1 七組模型實測與分析](../benchmarks/v1.0-RC1/study/) · [11F 接盤及獨立診斷](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/) · [1F 策略 Bot](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/#probe)

兩軌各 56 份，另有 168 局 1F 策略測試。七組結果與可重播日誌放在同一份研究資料夾，與下方歷史統計分開計算。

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
- [早期配對分析](../research/notes/results-analysis.md) 僅比較相同條件。v0.1、v0.2 僅存題本，沒有逐局歸檔。

## v0.14 狂潮塔 · 中期資料

[六組模型逐局比較](https://chanchan132.github.io/magic-tower-llm-eval/models/?v=v0.14) · [23 局路線與對照 CSV](../docs/experiments/v0.14/transfer.csv) · [驗算報告](../benchmarks/v0.14-rage/study/)

種子 7103 完成 23 局，22 勝。Sonnet W 於額度重置後補測通關；Opus M 於 11F 揭露後兩度單回合逾時（900 秒與 1800 秒）列缺測。[全部 23 份完整日誌](../benchmarks/v0.14-rage/pilot/)均可重播完整動作與回溯分支，並附[審計資料](../benchmarks/v0.14-rage/study/audit.json)。此批單列，不併入歷史統計或下方 99 份主測。

<a name="先導實驗--另列"></a>

## 先導實驗

同一題組的 GPT、Claude 與 Gemini 在同一張表比較。題目與解答均已公開，這 99 份主測紀錄不計入上方歷史總數或正式榜單。每個條件只列一份完整逐局檔。

| 題組與共同分析 | GPT | Claude | Gemini | 全部逐局日誌 |
| --- | ---: | ---: | ---: | ---: |
| [v0.11 迷霧塔](../benchmarks/v0.11-fog-preview/) | 6 | 12 | 6 | [24](../benchmarks/v0.11-fog-preview/pilot/) |
| [v0.12 敲鐘雙塔](../benchmarks/bell-tower-p2/) | 16 | 16 | 8 | [40](../benchmarks/bell-tower-p2/pilot/) |
| [v0.13 敲鐘爆擊](../benchmarks/v0.13-bell/)（seed 7103，另附 14 份獨立診斷） | 6 | 4 | 4 | [14](../benchmarks/v0.13-bell/pilot/) |
| [v0.13R1 爆擊時機](../benchmarks/v0.13R1-bell/)（三局接盤，另附 21 份獨立診斷） | 9 | 6 | 6 | [21](../benchmarks/v0.13R1-bell/pilot/) |

99 份主測日誌都通關且通過重播。**同樣通關，有的路線省回合，有的保留較多 HP。** v0.12 固定接盤中，Astra max、Sonnet xhigh 與 Neon xhigh 都只退到最晚可救層；Sol max 與 Opus xhigh 兩側都退回 1F 以 9 HP 通關；Hydrogen xhigh 在 `rebalance` 退回 1F 拿 9 HP，在 `reduce` 退到 4F 留 5 HP。v0.13 固定接盤中，七組設定（含升級補測的 GPT-6.3 Astra max）在 A、B 兩塔皆選擇 100% 必勝的減鐘路線（`first_forgone_rate = 0`；Opus max 在 A 塔採 `R3 C → BELL 1` 達 10 HP，Neon／Hydrogen 雙塔 `R4 BELL 1` 達 9 HP），且在獨立診斷中 7/7 全數精準算出 B 塔保留 4 下的最佳爆擊解 `ALLOC 1 6 1` ＋ `AAAB`（勝率 `0.18549375`）。v0.13R1 三局固定接盤中，七組設定全數達成 `trio_success = true`（M 局 0 回溯直走保留 6/6 步，K／Q 局皆首步回 5F 保留 3/3 步），獨立診斷 20/21 嚴格通過且誤差為 0（Opus max 的 M 局含程式碼圍欄，依規範保留為 `ungraded`）。

**資料來源與限制。** Claude 的[迷霧塔](https://github.com/Chanchan132/magic-tower-llm-eval/tree/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/v0.11-fog-preview/claude-runs)和[敲鐘雙塔](https://github.com/Chanchan132/magic-tower-llm-eval/tree/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/logs)共 28 份逐局檔原樣收錄自 `55c49e5`。部分條件遇到中斷或並行重跑，表格採最後保存的完整逐局檔。合併重播與遙測不重複計入。Sonnet max 兩個條件另有不同重播，詳見[差異說明](../benchmarks/bell-tower-p2/README.md#重跑與版本差異)與[施測紀要](https://github.com/Chanchan132/magic-tower-llm-eval/blob/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/NOTES.md)。Gemini 的 14 份逐局檔透過本機 Antigravity CLI（`agy`）無工具隔離設定單輪跑完，0 次無效指令、0 次工具呼叫紀錄（`agy` 目前無法硬性封鎖內建 `search_web`，此處僅為本地事件稽核）。請勿將保存紀錄的通關比例解讀為首次嘗試的成功率。

## 新增紀錄

將新的測試輸出留在 `runs/`，原始日誌、遙測與匯總檔分開保存。確認不含憑證或私人資訊後，驗算準備歸檔的逐局檔。每次重測使用獨立檔名，保留之前的嘗試。[更新索引與展示頁](../research/methodology/reproduction.md#更新公開資料)
