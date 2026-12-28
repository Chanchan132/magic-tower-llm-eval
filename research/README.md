# 魔塔評測研究文件

[專案首頁](../README.md) · [各版成績與互動重播](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [測試資料](../reports/) · [展示頁原始檔](../docs/)

| 想了解的問題 | 從哪裡開始 |
|---|---|
| 裁判怎麼記錄行動、開圖與狀態？ | [技術筆記](notes/) |
| 怎麼配對死局與緊繃局，驗證替代方案？ | [方法論](methodology/) · [施測與重現](methodology/reproduction.md) |
| 如何計算勝率、遺憾與保留進度？ | [數學推導](math/) · [三局互動試算](https://chanchan132.github.io/magic-tower-llm-eval/method/math/) |

**開發草案**　[RC7 黑塔・最後一問](../benchmarks/v1.0-RC7/)以同一座塔的配對路線，分開檢查選問、回溯決策與後續執行。附離線試玩與參考策略驗算。

## RC 系列

| 版本 | 研究問題 | 證據 |
|---|---|---|
| [RC1](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/) | 操作通關與獨立診斷是否一致？ | [固定接盤與診斷](../benchmarks/v1.0-RC1/study/) |
| [RC2](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc2/) | 首次開圖時還能保留幾條勝路？ | [盲玩、自救與分段穿透](../benchmarks/v1.0-RC2/study/) |
| [RC3](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc3/) | 長王戰與防禦如何影響最小修復？ | [首測與重測](../reports/rc3-261208/) |
| [RC4](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/) | 改動最少與重走最短會導向不同決定嗎？ | [雙目標與鏡像配對](../benchmarks/v1.0-RC4/study/) |
| [RC5](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/) | 提示改變時，回溯時機與修復成本如何變化？ | [36 局與 31 組反事實重播](../reports/rc5-4259/) |
| [RC6](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/) | 三次提問的額度下，玩家會先查什麼，又保留了哪些原決策？ | [24 局與重播](../reports/rc6-4259/) · [EX 選題分析](../reports/rc6-ex/) |

## 依研究問題查閱

| 問題 | 報告 | 可重播資料 |
| --- | --- | --- |
| 一步就能救，還是得改兩步？ | [早期配對實驗](notes/results-analysis.md) | [v0.6 渡口](../results/v0.6/) |
| 要求回報狀態會改變行動嗎？ | [v0.7 提示對照](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.7/#prompts) | [逐局分數 CSV](../docs/v07-scores.csv) |
| 要留著回溯，還是立刻用掉？ | [v0.8 與 v0.8R1](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.8/) | [潮燈塔](../results/v0.8/) · [霧磴塔](../results/v0.8r1/) |
| 敵人數值改變後，喝藥時機會跟著變嗎？ | [v0.9 汐鏡塔](../results/v0.9/README.md) | [四組種子 CSV](../results/v0.9/runs.csv) |
| 早期失誤在哪一層才造成戰敗？ | [v0.10 鹽望塔](../results/v0.10/README.md) | [主塔 CSV](../results/v0.10/runs.csv) · [互動重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/) |

## 分區揭露與爆擊風險 · 先導實驗

| 版本 | 設計與方法 | 裁判與先導日誌 |
| --- | --- | --- |
| v0.11 迷霧塔 | [技術筆記](notes/tech_note.md) · [觀測與日誌契約](notes/v0.11-observation-contract.md) · [手工塔驗收](notes/v0.11-handcrafted-audit.md) | [執行說明](../benchmarks/v0.11-fog-preview/) · [pilot](../benchmarks/v0.11-fog-preview/pilot/) |
| v0.12 敲鐘雙塔 | [敲鐘、配點與回溯範圍](notes/v0.12-tech-note.md) | [執行說明](../benchmarks/bell-tower-p2/) · [pilot](../benchmarks/bell-tower-p2/pilot/) |
| v0.13 敲鐘雙塔 | [減鐘與爆擊](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.13/#v13-analysis) · [14 次換塔重播](../docs/experiments/v0.13/replay.csv) | [執行說明](../benchmarks/v0.13-bell/) · [主測](../benchmarks/v0.13-bell/pilot/) |
| v0.13R1 敲鐘塔 | [爆擊時機與保留進度](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.13r1/#v13r1-analysis) · [42 次換局重播](../docs/experiments/v0.13r1/replay.csv) | [執行說明](../benchmarks/v0.13R1-bell/) · [主測](../benchmarks/v0.13R1-bell/pilot/) |
| v0.14 狂潮塔 | [單一種子下的配對盲玩](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.14/) · [23 局換塔 CSV](../docs/experiments/v0.14/transfer.csv) | [驗算報告](../benchmarks/v0.14-rage/study/) · [23 份完整日誌](../benchmarks/v0.14-rage/pilot/) |

v0.11 至 v0.13R1 的公開先導題共有 99 份主測，另有 35 份獨立診斷。評讀時請保留當時可見的資訊，避免將後來才揭露的門檻視為玩家早就應該知道的條件。
