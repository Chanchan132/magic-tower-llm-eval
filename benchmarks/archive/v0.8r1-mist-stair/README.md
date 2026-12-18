# 霧磴塔 v0.8R1

這是 v0.8「十五層、每次三擇一」的中途續玩題。玩家從 8F 接手，能以正 HP 登頂即通關；若有直走勝路，優先保留唯一一次回溯。

## 給模型的材料

每個模型各開兩個新對話。每個對話只貼一份完整玩家題本，逐輪回覆裁判回傳的盤面。同一局從頭到尾都用同一個對話。兩個模型用相同題本與工具限制，分別記錄題序、模型及推理設定。

- [玩家題本 K](player/K.txt)
- [玩家題本 M](player/M.txt)

## 主持人操作

以下指令從專案或裁判包解壓後的根目錄執行，需要 Python 3.11 以上，手動施測及離線驗證都只用標準函式庫。

```bash
python benchmarks/archive/v0.8r1-mist-stair/referee.py K --model "模型名稱與設定" --out runs/K-01.json
python benchmarks/archive/v0.8r1-mist-stair/referee.py M --model "模型名稱與設定" --out runs/M-01.json
```

裁判會印出該局題本。每回合貼回模型的完整原文，最後另起一行只打 `.` 送出，再把裁判回覆給模型。每局使用新的輸出檔名。提早結束輸入會保留已提交的回合，並標示未完局。

```bash
python -m magic_tower_eval verify runs/
python -m magic_tower_eval report runs/
python -m unittest discover -s tests -p test_v08r1_pair.py
```

`verify` 根據題號重新產生開場，逐輪核對提示、提交結果、路徑及分數。驗證通過表示紀錄可重播。另讀取 `closed` 與 `scores.final` 判斷是否完局及通關。玩家的自然語言理由保留在 `events[].raw`，主持人可引用當輪原句評定明示死局的時點；單看回溯動作不足以給這項分。終局 HP 供分析資源運用，通關按題面目標計分。

裁判包也收錄 v0.8 的潮燈塔規格，可用同一個 `verify` 指令重播舊版本的紀錄。

自動施測可在既有 `run` 指令使用 `--suite v0.8R1`，或以 `v08r1_k`、`v08r1_m` 單獨指定一局。離線 Bot 可用來核對整條管線。

```bash
python -m magic_tower_eval run --suite v0.8R1 --provider bot --model oracle --out smoke/
python -m magic_tower_eval verify smoke/
```

已設定好 Codex CLI 或 AGY CLI 時，可沿用先前的模型設定。在專案根目錄依需要執行下列指令。

```bash
python -m magic_tower_eval run --suite v0.8R1 --provider codex --model gpt-6.2-sol --reasoning-effort max --order-seed 17 --out runs/gpt
python -m magic_tower_eval run --suite v0.8R1 --provider agy --model gemini-4-neon --thinking-level xhigh --order-seed 17 --out runs/gemini
```

## 主持人驗題（含答案）

兩本的 8F 交接紀錄完全相同。K 的 13F 披甲鷺有 49 HP，M 有 50 HP。兩者的 15F 守階人都是 50 HP。交接後還有五個決策，合計 243 組選擇；若提前戰敗就停止該路線。

| 題本 | 8F 起直走勝路 | 可核對的結果 |
| --- | --- | --- |
| K | 1 條 | 8、9、11、12、14F 依序選 `A B C A C`，直走剩 1 HP。 |
| M | 0 條 | 交接當下可改選的 10 個「歷史樓層＋新行動」中，只有 `R5 A` 能救。改選後有 4 條勝路，分別剩 5、3、2、1 HP。 |

若照 K 的路線重播，主角在 13F 的攻擊是 7。披甲鷺多 1 HP 就會多反擊一次。兩局在 13F 戰後分別剩 6 和 5 HP，直到 14F 花 5 HP 取鑰匙才分出生死。離線列出從 1F 起的所有勝路可執行 `python -m magic_tower_eval solve --suite v0.8R1`。回歸測試另核對兩本原文、交接點勝路、全部歷史改選及題本混用。
