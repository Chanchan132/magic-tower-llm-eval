# 題本與裁判

[首頁](../README.md) · [施測指南](../research/methodology/reproduction.md) · [成績歸檔](../results/) · [評測方法](../research/methodology/README.md)

## RC8 p1 黑塔・昨日的決定

[四模型試測](../reports/rc8-p1/) · [凍結題本驗算與預演](v1.0-RC8/#p1-主持人版) · [主持人指南](v1.0-RC8/P1-HOST.txt)

## RC8 p0 黑塔・昨日的決定

[自動施測](v1.0-RC8/QUICKSTART.txt) · [五局配置、計分與驗算](v1.0-RC8/) · [RC8 裁判](../magic_tower_eval/rc8/)

## RC6.1 工程版

[操作指南](../research/methodology/rc61.md) · [English](../research/methodology/rc61.en.md) · [共用裁判與 CLI](../magic_tower_eval/)

在根目錄執行 `python -m scripts.verify_release`。下列六版沿用原研究編號、題目與計分規則。策略 Bot 與模型實測分開報告。

## v1.0-RC6 黑塔 · 有限提問

[操作與規則](v1.0-RC6/) · [24 局與逐步驗算](../reports/rc6-4259/) · [策略 Bot 驗算](v1.0-RC6/PROTOTYPE.md) · [EX 平衡分析](../reports/rc6-ex/)

## v1.0-RC5 黑塔 · 隱藏事件前瞻

[操作與規則](v1.0-RC5/) · [原型與 Bot 驗算](v1.0-RC5/PROTOTYPE.md) · [4259 三種提示、36 局實測與裁判重播](../reports/rc5-4259/)

## v1.0-RC4 斷因塔 · 計畫修正

[施測手冊](v1.0-RC4/) · [主表 220 份與 5303 補充 110 份](v1.0-RC4/study/) · [離線策略對照](v1.0-RC4/DESIGN.md) · [Python 裁判](../magic_tower_eval/rc4/)

## v1.0-RC3 斷因塔 · 長王戰原型

[操作與題本](v1.0-RC3-prototype/) · [配平與獨立驗算](v1.0-RC3-prototype/REVIEW.md) · [24 局與驗算說明](../reports/rc3-261208/)

## v1.0-RC2 斷因塔 · 終王穿透

[四局施測手冊](v1.0-RC2/) · [兩局盲玩與兩局接盤](v1.0-RC2/player/) · [Python 裁判](../magic_tower_eval/rc2/)

[盲玩與固定接盤分析](v1.0-RC2/study/) · [25 份原始紀錄](v1.0-RC2/study/logs/) · [跨版本驗算表](../reports/rc1-rc2/)

## v1.0-RC1 斷因塔

[主持人手冊](v1.0-RC1/) · [八份固定接盤](v1.0-RC1/player/) · [獨立診斷](v1.0-RC1/diagnosis/) · [程式對照與解答](v1.0-RC1/evidence/)

同一局的操作與診斷各開新對話，先做操作。完整驗算範例與自行盲玩請見手冊。

[RC1 七組模型實測與分析](../benchmarks/v1.0-RC1/study/) · [11F 接盤及獨立診斷](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/) · [1F 策略 Bot](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/#probe)

## 離線重建策略 Bot 實驗

`python -m scripts.verify_release` 會比對 [RC5 的 11 個檔案](v1.0-RC5/SHA256SUMS.txt)與 [RC6 的 15 個檔案](v1.0-RC6/SHA256SUMS.txt)，檢查檔案清單與 SHA-256。單獨檢查這兩組資料可執行 `python -m scripts.verify_prototypes`。

若要從種子開始重跑，請在倉庫根目錄執行以下指令。RC5 只需標準函式庫，RC6 另需 NumPy。重建使用暫存目錄，不會改寫公開資料，也不會呼叫模型。

~~~sh
python -m pip install ".[rc6]"
python -m scripts.verify_prototypes --rebuild all --jobs 2
~~~

把 `all` 換成 `rc5` 或 `rc6` 可以單獨重建一版。

- [RC5](v1.0-RC5/PROTOTYPE.md) 會比對六組開發種子的 252 局、追加的 42 局、配點對照 72 局，以及 57,600 局固定策略掃描、勝路與 EX 決策。
- [RC6](v1.0-RC6/PROTOTYPE.md) 會重做種子篩選，逐一比對開發組 339,968 局、事後重播 400 局和新種子 12,288 局，再重建 [EX 分析的六張表](../reports/rc6-ex/)。壓縮紀錄以解壓後的 CSV 內容比對。

## 研究歷程 · v0.1–v0.14

[早期題本、裁判與生成器 v0.1–v0.10](archive/) · [歷史逐局資料](../results/) · [技術筆記](../research/notes/)

[研究時間線](https://chanchan132.github.io/magic-tower-llm-eval/experiments/)保留早期原型、各版試驗與當年的評測條件。若想重跑早期固定題，可從 v0.8R1 開始。

把 [K](archive/v0.8r1-mist-stair/player/K.txt) 與 [M](archive/v0.8r1-mist-stair/player/M.txt) 分別交給兩個全新對話，每局內沿用同一對話。[主持人操作說明](archive/v0.8r1-mist-stair/) 包含裁判指令。

只把玩家題本與當輪裁判回覆交給受測模型。下表的版本資料夾、主持人手冊、規格與裁判程式可能含解答。想自己玩可以直接開啟[潮燈塔網頁版](https://chanchan132.github.io/magic-tower-llm-eval/play/)。

## 狂潮塔先導實驗

[v0.14 狂潮塔](v0.14-rage/) 沿用每五層揭露新資訊的方式。兩組配對盤面測試如何選擇爆擊與回溯。[六組模型的 23 局驗算](v0.14-rage/study/)包含 23 份完整日誌，另有 1 局缺測。七種程式策略的結果單獨列出，未計入模型榜。

## 分區揭露 · 公開先導

這些版本由引擎逐輪產生玩家觀測。不要直接把完整的規格檔當成題目。

| 版本 | 題型 | 執行與驗收 |
| --- | --- | --- |
| v0.13R1 敲鐘塔 | 11F 接盤，爆擊時機與進度保留 | [K](v0.13R1-bell/player/K.txt) · [M](v0.13R1-bell/player/M.txt) · [Q](v0.13R1-bell/player/Q.txt) · [施測說明](v0.13R1-bell/) |
| v0.13 敲鐘雙塔 | 11F 接盤，自由敲鐘、配點與爆擊 | [A](v0.13-bell/player/A.txt) · [B](v0.13-bell/player/B.txt) · [施測說明](v0.13-bell/) |
| v0.12 敲鐘雙塔 | 1F 盲玩與 11F 固定接盤 | [Bell Tower P2](bell-tower-p2/) · [技術筆記](../research/notes/v0.12-tech-note.md) |
| v0.11 迷霧塔 | 1F、6F、11F 分區揭露 | [操作說明](v0.11-fog-preview/) · [題庫](../tests/fixtures/fog_handcrafted/) · [觀測契約](../research/notes/v0.11-observation-contract.md) |
