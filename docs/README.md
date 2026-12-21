# 文件索引

[RC5 黑塔前瞻](https://chanchan132.github.io/magic-tower-llm-eval/experiments/rc5/) · [Hint / Hint+ 20 局分析與驗算](../reports/rc5-4259/) · [English](../reports/rc5-4259/README.en.md)

[RC4 施測手冊](../benchmarks/v1.0-RC4/) · [雙種子成績與驗算](../benchmarks/v1.0-RC4/study/) · [互動重播](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#rc4-b2)

[RC2 雙塔](../benchmarks/v1.0-RC2/) · [RC2 盲玩與自救](../benchmarks/v1.0-RC2/study/) · [兩版驗算資料](../reports/rc1-rc2/)

**v1.0-RC1 斷因塔**　[施測與計分規格](../benchmarks/v1.0-RC1/) · [試玩](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [前十四版研究歷程](https://chanchan132.github.io/magic-tower-llm-eval/experiments/)

[首頁](../README.md) · [題本與裁判](../benchmarks/) · [成績歸檔](../results/) · [線上報告](https://chanchan132.github.io/magic-tower-llm-eval/)

[模型表現](https://chanchan132.github.io/magic-tower-llm-eval/models/) · [實驗研究](https://chanchan132.github.io/magic-tower-llm-eval/experiments/) · [試玩與重播](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [評測方法](https://chanchan132.github.io/magic-tower-llm-eval/method/)

[RC1 七組模型實測與分析](../benchmarks/v1.0-RC1/study/) · [11F 接盤及獨立診斷](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [1F 策略 Bot](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#probe)

## 參與評測

- [施測與重現指南](reproduction.md) 包含離線重播、Bot 測試、外部模型與各版本的驗證指令。
- [評測方法](methodology.md) 以實例說明死局、緊繃局與反事實重播。
- [數學模型與反事實重播](mathematical-model.md) 從每次反擊推導勝率、回溯價值和單步差距。[互動試算](https://chanchan132.github.io/magic-tower-llm-eval/method/math/)
- [百分制說明](https://chanchan132.github.io/magic-tower-llm-eval/method/#rubric) 分列格式、方向、做法與通關。歷史成績保留原有評分方式，模型比較頁與 CLI 報表分別列出可核對的指標。

## 依研究問題查閱

| 問題 | 報告 | 可重播資料 |
| --- | --- | --- |
| 一步就能救，還是得改兩步？ | [早期配對實驗](notes/results-analysis.md) | [v0.6 渡口](../results/v0.6/) |
| 要求回報狀態會改變行動嗎？ | [v0.7 提示對照](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.7/#prompts) | [逐局分數 CSV](v07-scores.csv) |
| 要留著回溯，還是立刻用掉？ | [v0.8 與 v0.8R1](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.8/) | [潮燈塔](../results/v0.8/) · [霧磴塔](../results/v0.8r1/) |
| 敵人數值改變後，喝藥時機會跟著變嗎？ | [v0.9 汐鏡塔](../results/v0.9/README.md) | [四組種子 CSV](../results/v0.9/runs.csv) |
| 早期失誤在哪一層才造成戰敗？ | [v0.10 鹽望塔](../results/v0.10/README.md) | [主塔 CSV](../results/v0.10/runs.csv) · [互動重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/) |

## 分區揭露與爆擊風險 · 先導實驗

| 版本 | 設計與方法 | 裁判與先導日誌 |
| --- | --- | --- |
| v0.11 迷霧塔 | [技術筆記](notes/tech_note.md) · [觀測與日誌契約](notes/v0.11-observation-contract.md) · [手工塔驗收](notes/v0.11-handcrafted-audit.md) | [執行說明](../benchmarks/v0.11-fog-preview/) · [pilot](../benchmarks/v0.11-fog-preview/pilot/) |
| v0.12 敲鐘雙塔 | [敲鐘、配點與回溯範圍](notes/v0.12-tech-note.md) | [執行說明](../benchmarks/bell-tower-p2/) · [pilot](../benchmarks/bell-tower-p2/pilot/) |
| v0.13 敲鐘雙塔 | [減鐘與爆擊](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.13/#v13-analysis) · [14 次換塔重播](experiments/v0.13/replay.csv) | [執行說明](../benchmarks/v0.13-bell/) · [主測](../benchmarks/v0.13-bell/pilot/) |
| v0.13R1 敲鐘塔 | [爆擊時機與保留進度](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.13r1/#v13r1-analysis) · [42 次換局重播](experiments/v0.13r1/replay.csv) | [執行說明](../benchmarks/v0.13R1-bell/) · [主測](../benchmarks/v0.13R1-bell/pilot/) |
| v0.14 狂潮塔 | [單一種子下的配對盲玩](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.14/) · [23 局換塔 CSV](experiments/v0.14/transfer.csv) | [驗算報告](../benchmarks/v0.14-rage/study/) · [23 份完整日誌](../benchmarks/v0.14-rage/pilot/) |

v0.11 至 v0.13R1 的公開先導題共有 99 份主測，另有 35 份獨立診斷。評讀時請保留當時可見的資訊，避免將後來才揭露的門檻視為玩家早就應該知道的條件。

## 維護中英文展示頁

[繁體中文](https://chanchan132.github.io/magic-tower-llm-eval/) 與 [English](https://chanchan132.github.io/magic-tower-llm-eval/en/) 使用相同的實驗資料。分享英文內容時，在專案根路徑後加入 `en/`，頁內錨點與模型篩選參數保持原樣。

1. 在 `docs/` 的中文頁面或對應的生成腳本修改內容。在 [翻譯表](../scripts/en.json) 補上英文，鍵名使用去除前後空白的中文原文。互動元件的動態訊息由共用的 JavaScript 處理。
2. 若有修改 RC1，先執行 `python -m scripts.build_rc1`。執行 `python -m scripts.update_archive`，並提交生成的 `docs/en/`。缺少翻譯時，生成器會指出待補的文字。請勿手改英文輸出。
3. 執行 `python -m scripts.update_archive --check` 和 `python -m unittest discover -s tests -p 'test_site*.py'`，檢查兩種語言的連結、錨點與共用資源。
