# v0.12-preview · 敲鐘雙塔

> **公開示範題，含劇透。** 本配對的規格、解答與先導日誌均已公開，只供試玩和重播，不納入未公開盲測或正式排行榜。下文的「1F 盲玩」指逐區揭露資訊的遊玩模式，不代表這組題目未公開。

兩座 15 層塔的前十層完全相同。玩家在 4F 決定敲鐘 0、2 或 4 下，在 5F 分配升級點，直到 11F 才知道敲鐘給終王增加了多少血量與反擊。兩塔只改動敲鐘四下時的終王數值。這個配對測量玩家看到新情報後，能否辨識還走得通的路、救回死局，以及保留多少已走完的進度。

每側都可從 1F 盲玩，或在 11F 接手一段固定歷史。每局最多回溯四次。回溯還原選定樓層行動前的盤面，保留已揭露情報及嘗試紀錄。施測時，每個條件開獨立對話，只提供裁判給該玩家的公開觀測。本文下方及技術筆記含解答。

[技術筆記與反事實重播](../../docs/v0.12-tech-note.md) · [塔規格](towers.json) · [16 份模型日誌](pilot/)

## 本地重播

從倉庫根目錄使用 Python 3.11 或更新版本執行。以下命令可離線運作。

```sh
python benchmarks/bell-tower-p2/verify_bell_p2.py self-test
python benchmarks/bell-tower-p2/verify_bell_p2.py verify benchmarks/bell-tower-p2/pilot
python benchmarks/bell-tower-p2/verify_bell_p2.py audit benchmarks/bell-tower-p2/pilot
```

第二行先重建每回合的公開觀測、對話、動作與分數，再用原版裁判重播內嵌日誌。第三行列出每次回溯前能否直接通關、該分支最晚可救的樓層，以及所選改動後的最高餘血。樓層資訊尚未完全公開時，審計將當時的可解性標為未知，另記完整資訊下的結果。

```sh
python benchmarks/bell-tower-p2/bell_pair.py play rebalance --handoff
python benchmarks/bell-tower-p2/run_bell_bots.py --out bots-local.json
python benchmarks/bell-tower-p2/bell_pair.py verify bots-local.json
python -m magic_tower_eval bell-p2 --help
```

試玩另一側時用 `reduce`，從 1F 開始時省略 `--handoff`。模型執行入口為 `bell-p2`。本題版本為 **v0.12-preview**，沿用 v0.11 觀測與提示契約；既有 P2 日誌的版本欄位保留 `0.11-bell-p2`，可直接交給 `python -m magic_tower_eval verify`。

## 四個模型的先導結果

每個模型在每個條件各有一份紀錄。表格列出回溯指令與通關餘血。「直通」表示全局零回溯，其他格子均使用一次回溯。設定名稱沿用日誌標籤。

| 模型 | 11F 接盤 rebalance | 11F 接盤 reduce | 1F 盲玩 rebalance | 1F 盲玩 reduce |
|---|---|---|---|---|
| GPT-6.2 Astra (max) | R5 C，4 HP | R4 A，5 HP | 直通，5 HP | R4 A，8 HP |
| GPT-6.2 Sol (max) | R1 C，9 HP | R1 C，9 HP | R1 C，9 HP | R4 A，5 HP |
| GPT-6 Luna (max) | R4 B，4 HP | R4 B，4 HP | 直通，5 HP | R9 C，8 HP |
| GPT-6.1 Terra (max) | R4 A，5 HP | R4 A，5 HP | R6 C，5 HP | R1 C，9 HP |

Astra 的盲玩配對在 11F 前有完全相同的提示與行動。抵達 11F 後，rebalance 的九條直接續路有四條能贏，reduce 的九條均失敗。Astra 在前者直接通關，在後者回 4F 改成不敲鐘。

兩座固定接盤的最晚可救點分別是 5F 與 4F。Sol 兩次選擇回 1F，均達到一次回溯下的最高餘血 9 HP。Luna 在盲玩 reduce 的 11F 還有兩條能剩 1 HP 的直接勝路，回 9F 後以 8 HP 通關。評讀時應分列通關、回溯必要性、回溯位置與餘血；這些先導紀錄每個條件僅一次。
