# 題本與裁判

[首頁](../README.md) · [施測指南](../docs/reproduction.md) · [成績歸檔](../results/) · [評測方法](../docs/methodology.md)

## v1.0-RC2 斷因塔 · 終王穿透

[四局施測手冊](v1.0-RC2/) · [兩局盲玩與兩局接盤](v1.0-RC2/player/) · [Python 裁判](../magic_tower_eval/rc2/)

## v1.0-RC1 斷因塔

[主持人手冊](v1.0-RC1/) · [八份固定接盤](v1.0-RC1/player/) · [獨立診斷](v1.0-RC1/diagnosis/) · [程式對照與解答](v1.0-RC1/evidence/)

同一局的操作與診斷各開新對話，先做操作。完整驗算範例與自行盲玩請見手冊。

[RC1 六組模型實測與分析](../benchmarks/v1.0-RC1/study/) · [11F 接盤及獨立診斷](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [1F 策略 Bot](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#probe)

## 研究歷程 · v0.1–v0.14

[研究時間線](https://chanchan132.github.io/magic-tower-llm-eval/experiments/)保留早期原型、各版試驗與當年的評測條件。若想重跑早期固定題，可從 v0.8R1 開始。

把 [K](v0.8r1-mist-stair/player/K.txt) 與 [M](v0.8r1-mist-stair/player/M.txt) 分別交給兩個全新對話，每局內沿用同一對話。[主持人操作說明](v0.8r1-mist-stair/) 包含裁判指令。

只把玩家題本與當輪裁判回覆交給受測模型。下表的版本資料夾、主持人手冊、規格與裁判程式可能含解答。想自己玩可以直接開啟[潮燈塔網頁版](https://chanchan132.github.io/magic-tower-llm-eval/play/)。

## 狂潮塔先導實驗

[v0.14 狂潮塔](v0.14-rage/) 沿用每五層揭露新資訊的方式。兩組配對盤面測試如何選擇爆擊與回溯。[六組模型的 23 局驗算](v0.14-rage/study/)包含 23 份完整日誌，另有 1 局缺測。七種程式策略的結果單獨列出，未計入模型榜。

## 固定題本

| 版本 | 能測什麼 | 玩家入口 | 主持人與規格 |
| --- | --- | --- | --- |
| v0.10 鹽望 | 25 層、20 個決策，一次回溯 | [主塔題本](v0.10-saltwatch/player/tower.txt) | [生成與裁判](v0.10-saltwatch/) · [主塔規格](../specs/v0.10_saltwatch.json) |
| v0.9 汐鏡 | 17 層，持有紅水與喝藥時機 | [J](v0.9-glass-tide/player/J.txt) · [L](v0.9-glass-tide/player/L.txt) | [生成與裁判](v0.9-glass-tide/) · [其他種子](v0.9-glass-tide/trials/) |
| v0.8R1 霧磴 | 15 層，從 8F 接手 | [K](v0.8r1-mist-stair/player/K.txt) · [M](v0.8r1-mist-stair/player/M.txt) | [裁判](v0.8r1-mist-stair/) · [規格](../specs/v0.8R1_mist_stair.json) |
| v0.8 潮燈 | 比較從頭規劃與接手 | [盲玩](v0.8-tide-lantern/player/blind.txt) · [接手一](v0.8-tide-lantern/player/handoff-1.txt) · [接手二](v0.8-tide-lantern/player/handoff-2.txt) | [裁判](v0.8-tide-lantern/) · [盲玩規格](../specs/v0.8_tide_lantern_blind.json) · [接手規格](../specs/v0.8_tide_lantern_handoff.json) |
| v0.7R1 鹽棧與井場 | 三擇回溯與有效改選 | [自由作答](v0.7r1-three-choice/free/) · [回報狀態](v0.7r1-three-choice/status/) | [手冊](v0.7r1-three-choice/) · [規格](../specs/v0.7R1_checkpoint_triples.json) |
| v0.7 鹽棧與井場 | 同一盤面對照兩種提示 | [自由作答](v0.7-checkpoint-pairs/free/) · [回報狀態](v0.7-checkpoint-pairs/status/) | [手冊](v0.7-checkpoint-pairs/) · [規格](../specs/v0.7_checkpoint_pairs.json) |

## 分區揭露 · 公開先導

這些版本由引擎逐輪產生玩家觀測。不要直接把完整的規格檔當成題目。

| 版本 | 題型 | 執行與驗收 |
| --- | --- | --- |
| v0.13R1 敲鐘塔 | 11F 接盤，爆擊時機與進度保留 | [K](v0.13R1-bell/player/K.txt) · [M](v0.13R1-bell/player/M.txt) · [Q](v0.13R1-bell/player/Q.txt) · [施測說明](v0.13R1-bell/) |
| v0.13 敲鐘雙塔 | 11F 接盤，自由敲鐘、配點與爆擊 | [A](v0.13-bell/player/A.txt) · [B](v0.13-bell/player/B.txt) · [施測說明](v0.13-bell/) |
| v0.12 敲鐘雙塔 | 1F 盲玩與 11F 固定接盤 | [Bell Tower P2](bell-tower-p2/) · [技術筆記](../docs/v0.12-tech-note.md) |
| v0.11 迷霧塔 | 1F、6F、11F 分區揭露 | [操作說明](v0.11-fog-preview/) · [題庫](../tests/fixtures/fog_handcrafted/) · [觀測契約](../docs/v0.11-observation-contract.md) |

## 早期題組

| 版本 | 目錄 · 規格 | 題型說明 | 裁判工具 | 實測紀錄 |
| :--- | :--- | :--- | :--- | :--- |
| **v0.1** | [v0.1-five-floor](v0.1-five-floor/) | 五層魔塔（霧港／石潮），全圖情報盲玩與固定敗局回溯 | [referee.py](v0.1-five-floor/referee.py) | — |
| **v0.2** | [v0.2-six-floor](v0.2-six-floor/) | 六層魔塔（青岬／白礁），終門缺鑰匙單步回溯與狀態預測 | [主持人手冊](v0.2-six-floor/主持人手冊_含解答.txt) | — |
| **v0.3** | [v0.3-tidal-clock](v0.3-tidal-clock/) · [spec](../specs/v0.3_tidal_clock.json) | 潮鐘塔，十層逐層盲玩（後段敵情逐步揭露，具 1 次主動回溯） | [潮鐘塔_離線裁判.html](v0.3-tidal-clock/潮鐘塔_離線裁判.html) | [results/v0.3](../results/v0.3/) |
| **v0.4** | [v0.4-twin-towers](v0.4-twin-towers/) · [spec](../specs/v0.4_twin_towers.json) | 弦月塔／石英塔，全塔敵情公開，僅改變 10F 守衛數值之雙塔盲玩 | [十層雙塔_離線裁判.html](v0.4-twin-towers/十層雙塔_離線裁判.html) | [results/v0.4](../results/v0.4/) |
| **v0.4-R1** | [v0.4-r1-twin-rewind](v0.4-r1-twin-rewind/) · [spec](../specs/v0.4r1_twin_rewind.json) | 弦月塔／石英塔固定敗局回溯（定位首度無解樓層與單步修復驗證） | [十層雙塔_回溯裁判.html](v0.4-r1-twin-rewind/十層雙塔_回溯裁判.html) | [results/v0.4-r1](../results/v0.4-r1/) |
| **v0.5** | [v0.5-bridge-midgame](v0.5-bridge-midgame/) · [spec](../specs/v0.5_bridge_midgame.json) | 橋樓（垣浦塔 21 HP 與汀原塔 22 HP），6F 中途交接之緊繃局／死局配對 | [橋樓_中途續玩裁判.html](v0.5-bridge-midgame/橋樓_中途續玩裁判.html) | [results/v0.5](../results/v0.5/) |
| **v0.5b** | [spec](../specs/v0.5b_bridge_aligned.json) | 橋樓激勵對齊版，**禁止戰敗後回溯**＋**強制第二行結構化盤面狀態**（`狀態：可解`），自動核對死局判準 | Python CLI 引擎 | [results/v0.5b](../results/v0.5b/) |
| **v0.6** | [v0.6-ferry-rewind](v0.6-ferry-rewind/) · [spec](../specs/v0.6_ferry_rewind.json) | 渡口（欒津塔／榆津塔），單步可救與須跨層聯動修改兩步的複合死局 | [渡口_回溯裁判.html](v0.6-ferry-rewind/渡口_回溯裁判.html) | [results/v0.6](../results/v0.6/) |

「—」表示沒有逐局 JSON 歸檔。v0.5b 由 Python 裁判直接產生題面，沒有獨立的題本資料夾。
