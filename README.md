# 魔塔評測 · AI 知道什麼時候該回頭嗎？

**繁體中文** · [English](README.en.md) · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="這個評測在測什麼"></a>

模型走到 11 樓才看見終王的規則。它還活著，卻可能在 4 樓就用掉了最後一條勝路。**它會繼續走、退到哪一層，又會改掉多少原本可以保留的決定？**

Magic Tower LLM Eval 用可重播的遊戲測試長程規劃與計畫修正。斷因塔有 15 層，每五層揭露一段地圖，只能回溯一次。玩家每回合交一條指令。離線裁判能窮舉剩餘走法，核對何時失去勝路、何時採取補救，以及有沒有更省改動的方案。

**[試玩一局](https://chanchan132.github.io/magic-tower-llm-eval/playground/)** · [中英榜單](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [六軸雷達圖](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#radar) · [題本與主持人手冊](benchmarks/) · [下載驗算資料](reports/rc1-rc2/)

## v1.0-RC4 · 同一盤面，換個目標還能救對嗎？

[六局起步與分批施測](benchmarks/v1.0-RC4/) · [玩家開場](benchmarks/v1.0-RC4/player/) · [固定策略對照與方法](benchmarks/v1.0-RC4/DESIGN.md)

四組雙塔沿用 RC1 整數戰鬥。先測模型能否看出何時該回頭，再交換「少改動」和「少重走」的優先順序。同面板試題另測模型是否使用過往決策。這版提供離線對照，尚未收錄模型成績。

## v1.0-RC3 原型 · 長王戰

[四局施測手冊](benchmarks/v1.0-RC3-prototype/) · [玩家開場](benchmarks/v1.0-RC3-prototype/player/) · [Python 裁判](magic_tower_eval/rc3/)

玩家與終王的數值同步提高，王有固定防禦與分段穿透。每五層開圖，11F 才看到王的 HP 和防禦。兩塔各跑一次盲玩與一次固定接盤。勝局的王戰落在 16 至 24 回合，由裁判自動結算。這個分支供試跑，尚未納入榜單。

> 若要盲玩，請先開試玩頁，或請主持人只提供當輪公開盤面。下方分析含解答。

<a name="目前結果"></a>

## RC2 · 13 局盲玩都通關，其中 5 局必須回頭

[Opus 在 N 塔的原始紀錄](benchmarks/v1.0-RC2/study/logs/claude-opus-5-5/N-self.json)裡，4F 選完就沒有直走勝路。11F 公開穿透門檻後，它立即下了 `R2 A`。若只退到 4F，至少要改五步。退回 2F，改 2F、5F、10F 三步就能以 2 HP 登頂。逐一撤銷其中任何一處，這個方案又回到零勝路。[查看五次自救的反事實重播](benchmarks/v1.0-RC2/study/blind-repairs.csv)

**怎麼讀 WCR？** 到 11F 時先固定前七步，剩下三次三選一，共 27 種結尾。WCR 是其中可不回溯直接贏的比例。兩塔的勝路數相加，除以 54 再乘 100。首達看原計畫，最終看回溯後保留的路線。54 代表裁判枚舉的結尾數，每個設定在每座塔只測一次。

| 模型與設定 | N 首達 /27 | V 首達 /27 | 首達 WCR | 最終 WCR | 最佳自救 |
|---|---:|---:|---:|---:|---:|
| Gemini Helium · default | 4 | 27 | 57.41 | 57.41 | 未遇死局 |
| GPT-6.3 Astra · max | 4 | 25 | 53.70 | 53.70 | 未遇死局 |
| Gemini 4 Hydrogen · xhigh | 9 | 9 | 33.33 | 33.33 | 未遇死局 |
| Gemini 4 Neon · xhigh | 9 | 9 | 33.33 | 33.33 | 未遇死局 |
| Claude Opus 5.5 · max | 0 | 0 | 0.00 | 24.07 | 2/2 |
| GPT-6.2 Sol · max | 0 | 0 | 0.00 | 14.81 | 2/2 |
| Claude Sonnet 5.5 · max | 0 | — | — | — | 1/1 |

最佳自救只計原路無解的盲玩。先要求最少改動，再取重走距離最短的通關解。Sonnet 只完成 N 盲玩，V 盲玩及兩局接盤缺測。Helium 使用 Vertex API，其他組使用 CLI，推理設定不同。這是一對公開塔的觀察，無法推估模型的一般勝率。

**只改終王的穿透門檻，模型會改變行動嗎？** N 在王剩 70% HP 時開始穿透減傷，V 在 50% 開始。2,187 種七步開局中，[只有 28 種](benchmarks/v1.0-RC2/study/threshold-flips.csv)會因此從無解變成有解。13 局盲玩都沒走到這些開局。固定接盤選了其中一種，六組在 N 都回到 8F 改選 A，在 V 都直通，剩 0.2 HP。

[RC2 分析與 25 份日誌](benchmarks/v1.0-RC2/study/) · [雙塔規則與施測](benchmarks/v1.0-RC2/) · [逐局數據](benchmarks/v1.0-RC2/study/wcr-cases.csv)

## RC1 · 能救回來，也能說清楚原因嗎？

七組模型各接手相同的八局，另開獨立對話回答診斷題。接盤 **56/56 通關**，42 個死局都以最少修改救回，14 個活局都沒有多餘回溯。七組最終 WCR 相同，都是 45/216，得 20.83 分。

診斷 **54/56 嚴格通過**。Opus 有兩份 JSON 外加 Markdown 圍欄，單獨去掉圍欄重評後都答對，原分保留。行動和診斷分開施測，光靠一次回溯無法判定模型何時意識到問題。

[RC1 分析與 112 份日誌](benchmarks/v1.0-RC1/study/) · [固定接盤與獨立診斷](benchmarks/v1.0-RC1/) · [1F 策略 Bot 對照](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#probe)

## 本機驗算

在專案根目錄以 Python 3.11 以上執行。以下只用標準函式庫，無需 API 金鑰。

~~~sh
python -m magic_tower_eval rc1 verify benchmarks/v1.0-RC1/study/logs
python -m magic_tower_eval rc2 verify benchmarks/v1.0-RC2/study/logs
python -m scripts.rc2_wcr --check
~~~

[施測與重現指南](docs/reproduction.md) · [評測方法](docs/methodology.md) · [數學模型](docs/mathematical-model.md) · [問題回報](https://github.com/Chanchan132/magic-tower-llm-eval/issues)

## 專案導覽

| 想找的內容 | 位置 |
|---|---|
| 玩家題本、規則、逐局紀錄 | [benchmarks/](benchmarks/) 各 RC 的 `study/logs/` 保存原始日誌 |
| 試算表與跨版本資料下載 | [reports/rc1-rc2/](reports/rc1-rc2/) 包含 Excel、CSV 和 JSON |
| 裁判、題目規格、回歸測試 | [magic_tower_eval/](magic_tower_eval/) · [specs/](specs/) · [tests/](tests/) |
| 網頁與報表生成 | [docs/](docs/) · [scripts/](scripts/) |
| v0.1–v0.10 | [歷史題本與裁判](benchmarks/archive/) · [v0.3 起的成績](results/) · [鹽望塔同步重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#replay) |
| v0.11–v0.14 | [分區揭露與風險實驗](benchmarks/) · [技術筆記](docs/notes/) · [完整研究歷程](https://chanchan132.github.io/magic-tower-llm-eval/experiments/) |

引用請註明實驗版本、模型設定與使用的紀錄。[引用資訊](CITATION.cff) · [Apache 2.0](LICENSE)
