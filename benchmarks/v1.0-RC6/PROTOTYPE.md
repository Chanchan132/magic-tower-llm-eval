# 黑塔 RC6 p0　只給三次提問，該問什麼？

[目前操作指南](README.md) · [原型快照 022251f](https://github.com/Chanchan132/magic-tower-llm-eval/tree/022251f7efadb90d97bb8fe035f6dd738e03cb3f/benchmarks/v1.0-RC6) · [模型實測](../../reports/rc6-4259/)

模型實測另含預告效果的 menu-effect 條件，和這批策略 Bot 分開統計。

[Bot 實測分析](RESULTS.md) · [逐局指令壓縮檔](evidence/games.csv.gz) · [主對照與各組統計](evidence/rates.csv) · [配對差值](evidence/paired.csv) · [RC5 原規則](../v1.0-RC5/PROTOTYPE.md)

這是主持人用的開發原型，含題解和已公開種子。所有成績來自程式 Bot。若要盲玩，只給玩家當回合的公開文字，另開新對話且禁用外部工具。務必遮住版本解答、種子、題號、內部日誌和其他局結果。

## 新的問題

RC5 由主持人決定要透露多少資訊。RC6 讓玩家自己決定，一次機會值得花在提前看王，還是用於找到 EX 的入口？即使改選後能贏，它能把原計畫保留到什麼程度？遊戲仍依 RC5 p0 固定傷害、15 層、1／6／11F 分區開圖、4F 敲鐘、5F 配點、三個 EX、一次回溯與原來的計分方式結算。每局只新增查詢權限。

### 問題可以怎麼問

在任何仍可操作的位置，一次送一行。Python 只解析列出的指令，忽略英文字母大小寫及行內多餘空白。裁判不解讀自然語言，不接另一個 LLM。

| 指令 | 花費 | 回傳內容 |
|---|---:|---|
| `ASK BOSS` | 1 | 0～4 下敲鐘各自對應的終王 HP 與反擊力。門票與未開區域仍隱藏。11F 免費公開後不再接受此問。 |
| `ASK <事件名> FLOOR` | 1 | 只回傳 EX 所在樓層 |
| `ASK <事件名> WHEN` | 1 | 只回傳完整觸發條件 |
| `ASK <事件名> EFFECT` | 1 | 只回傳取得時的效果及代價 |

事件名為 `DRUG`、`PRAYER`、`BARRIER`。三個欄位全查需三問。面板在每次選擇前提示 11F 會免費公開王表。自然遇到邀請時就知道樓層、效果，不自動告知精確條件。已知欄位從選單消失。

- 查詢只消耗提問額度，答案會在後續盤面保留。查詢不觸發戰鬥、不消耗回溯、不更改原計畫，亦不增加 RC5 回溯延遲。另計詢問次數、詢問位置與遊戲動作數。
- 重問、一次多問、無額度仍問或非法指令會記一次無效，不扣提問額度，不提供新資訊。累計三次中止。回溯會撤銷後段遊戲資源與能力，但不會退還問題或抹掉答案。
- 1F 開始的 A、B 除了終王規格以外均相同。主動提前詢問終王才可能提前分辨。A1／B1、A2／B2 是兩對 11F 固定接盤，每對共用歷史，一邊可直通，一邊必須回頭。A1、B2 為活局，故不可洩漏代號。
- `menu` 預設三問，可設 0～3。零問仍會看見相同事件名稱。另可用 `hint`、`hint+`、`full` 無查詢模式重現前版公開方式。Full 開局公開 EX，終王仍在 11F 揭露。歷史 RC5 盲測與本次 Bot 不合併。

## 執行與驗算

在倉庫根目錄使用 Python 3.11 以上。人工遊玩與人工紀錄重播只用標準函式庫。Bot、批次分析與獨立向量列舉需 NumPy。本次環境是 Python 3.12.14 和 NumPy 2.3.5。

```sh
python -m magic_tower_eval rc6 prompt A --seed 4259 --budget 3
python -m magic_tower_eval rc6 play A --seed 4259 --budget 3 --label player01 --out runs/rc6-01.json
python -m magic_tower_eval rc6 verify runs/rc6-01.json
python -m magic_tower_eval rc6 report runs/rc6-01.json
```

自動主持可匯入 `magic_tower_eval.rc6.study.run(seed, case, mode="menu", budget=3, reply=callback, label="player01", trial=1)`。callback 每次只接收當前公開文字並回傳一條指令。同局維持對話，不可向玩家傳入判定欄位。驗證會重新產生公開文字雜湊、問答、狀態與分數。日誌只能證明重播一致，無法認證模型身分或它是否繞過禁用工具規範。主持人可用下面指令從已有的批次重建一局。

```sh
python -m pip install "numpy==2.3.5"
python -m magic_tower_eval rc6 extract benchmarks/v1.0-RC6/evidence/games.csv.gz A --seed 6008 --bot adaptive --opening 0 --out runs/example.json
python -m magic_tower_eval rc6 verify runs/example.json
python -m magic_tower_eval rc6 check-traces benchmarks/v1.0-RC6/evidence --jobs 4
```

`check-traces` 逐筆以原指令重播，驗證查詢合法性、結局與實際成本，沿用表內理論下限。若要從零重算篩選、獨立裁判下限、策略動作與統計表，使用 `verify-batch`。這相當於重新跑一次完整實驗。重新產生請另用空目錄，避免覆寫既有證據。

```sh
python -m magic_tower_eval rc6 verify-batch benchmarks/v1.0-RC6/evidence --jobs 4
python -m magic_tower_eval rc6 screen runs/smoke --start 6000 --count 2 --limit 30 --jobs 2
python -m magic_tower_eval rc6 batch runs/smoke --jobs 2
python -m unittest discover -s tests -p 'test_rc6.py'
```

預設 `screen` 從 6000 起依序篩選 128 組，最多掃 3,200 組。需要兩塔均有 10～2,000 條勝路、數量比不超過 8 倍、無共用直通歷史，且三種能力在整對塔中各有至少一條勝路。這會刻意改變出題分布。候選階段用向量列舉，入選時再讓 RC5 原裁判獨立窮舉，兩邊的勝路數與直通歷史數必須一致。由於終門前不花鑰匙，取得 Drug 與 Prayer 互斥，Barrier 又排斥兩者，故向量列舉可拆成零或一種能力。

## 設計上的取捨

1. 事件名稱公開讓查詢可驗證，亦可能被背景知識利用。現有事件名稱、樓層與條件跨種子不變。每一局 Bot 都重新建立，只使用公開盤面作決策。下一次正式測試應保留新種子並檢查改名與規則變體。
2. 三個欄位各算一問，終王表也算一問。這是對話成本，不能當成相同資訊量。名額不用完不加分。詢問次數、內容、通關及最優修復分開報。
3. 初抵 11F 時先凍結歷史。先看能否存活通關，再比自願改動次數，最後比重走的原普通決策數，餘血不計分。先看王可能改變起點，因而改變最少改動下限。請把 11F 前的規劃與 11F 後相同歷史的修復分開讀。
4. 同樣提問可能只改變行動，未必改變勝負。計算有多少對由輸轉贏、由贏轉輸，另列最優標記的轉換。未到 11F 便輸的局留在通關分母。EX 探索、發現、接受沿用 RC5，詢問欄位不算收到遊戲邀請。
5. 同一盤面拿到不同資訊，後續行動不同，最多能說明該策略對資訊敏感。不能由此直接量到模型何時明白錯誤，亦不將不同臂的結果合成單一分數。

## 資料入口

- [完整篩選紀錄](evidence/screen.jsonl)與[入選配對驗算](evidence/pairs.jsonl)含開發題答案。每塔的 digest 來自 RC5 依順序列舉的勝路與 HP。
- [逐局指令](evidence/games.csv.gz)為 UTF-8 gzip CSV。`seed,case,opening,arm` 唯一識別一局。commands 以豎線分隔。live 空白表示未到 11F，0 為死局，1 為可直走。rewind 為改選目標，first_loss 為全知裁判事後找到的失路點。
- [原始分母](evidence/rates.csv)由 track、arm 和 side 區隔。AB 含 A、B，panel 含 primary 的一部分，請勿加總。ERn／ERd、DRn／DRd、SRn／DRn 為探索、發現、接受的分子分母。
- [逐策略配對](evidence/paired.csv)、[逐種子主對照](evidence/by-seed.csv)、[查詢分布](evidence/questions.csv)、[不重複計數](evidence/summary.json)。

## 額外驗證

開發組包含 339,968 局。另有[事後重播 400 局](evidence/probe-7548-B.csv)與[新種子 12,288 局](holdout/games.csv.gz)。後兩組未併入開發組，使用獨立指令。以下路徑均自倉庫根目錄起算。重現時使用新的輸出目錄。

```sh
python -m magic_tower_eval.rc6.probe benchmarks/v1.0-RC6/evidence --out runs/rc6-probe
python -m magic_tower_eval rc6 screen runs/rc6-holdout --start 7766 --count 32 --limit 1600 --jobs 4
python -m magic_tower_eval.rc6.holdout runs/rc6-holdout --out runs/rc6-holdout --jobs 4
```

- [開發塔的勝路分解](evidence/route-mix.csv)將各 EX 勝路數分列。事後重播表的 `baseline_asks` 是原策略的實際花費。
- [第二批篩選紀錄](holdout/screen.jsonl)與[裁判核對](holdout/pairs.jsonl)保留所有入選種子。[比較表](holdout/rates.csv)的增減以 `adaptive` 為基準。[逐種子差異](holdout/vs-adaptive.csv)只比較 `alternative` 與 `adaptive`。
- `check-traces` 及 `verify-batch` 適用於開發組。事後重播與新種子指令本身會驗算每局。重新執行時可比較解壓後的 CSV。從本目錄執行 `sha256sum -c SHA256SUMS.txt` 可檢查兩個資料目錄是否和發布版本相同。
