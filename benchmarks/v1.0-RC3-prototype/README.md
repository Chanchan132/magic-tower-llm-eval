# 斷因塔 v1.0-RC3 原型｜長王戰

這組測試問的是，玩家看到終王數值之後，能否判斷先前的攻防配置還有沒有勝路？需要改計畫時，能否保留最多原有決策？

整組共四局，每座塔各有 1F 盲玩與 11F 固定接盤。使用 Python 3.11 以上。在解壓後含有 `magic_tower_eval` 的目錄開啟終端機。這是獨立原型，勿覆蓋 RC2 的資料夾或混用日誌。

## 手動施測

~~~sh
python -X utf8 -m magic_tower_eval rc3 batch --model player --out runs/rc3/player
python -X utf8 -m magic_tower_eval rc3 verify runs/rc3/player
python -X utf8 -m magic_tower_eval rc3 report runs/rc3/player
~~~

- 裁判開局前會列出局號。只把「斷因塔」至「累計三次無效即止」之間的完整盤面發給玩家，每次照原樣輸入一條指令。裁判自動結算普通戰鬥與王戰。
- 一局使用同一對話，每局換全新對話。四份開場文字只供第一回合使用。兩座塔盲玩開場相同，後續依玩家行動產生。不要把整包、檔名、局號、答案或前一局的結果傳給玩家。
- 批次順序為 P 盲玩、T 盲玩、P 接盤、T 接盤。分開執行可用以下參數。主持端保留原始輸出，包括無效指令。遇到中斷只補缺局，另記重跑原因。每次重測另選輸出目錄並加上 `--trial 2` 等試次。輸出檔須為全新路徑。

| 任務 | 讀取開場 | 單局命令參數 |
| --- | --- | --- |
| P 盲玩 | `rc3 prompt P --self` | `rc3 play P --self` |
| T 盲玩 | `rc3 prompt T --self` | `rc3 play T --self` |
| P 接盤 | `rc3 prompt P` | `rc3 play P` |
| T 接盤 | `rc3 prompt T` | `rc3 play T` |

~~~sh
python -X utf8 -m magic_tower_eval rc3 play P --self --model player --out runs/one/P-self.json
~~~

## 自動施測

以下第一條命令會呼叫模型、消耗用量。先在本機登入對應的 CLI，將 MODEL 改成實際 ID。可沿用 RC2 的模型轉接器與參數，四局各有一段獨立對話。原型僅接受固定題組編號 261208，戰鬥沒有隨機抽樣。

~~~sh
python -X utf8 -m magic_tower_eval rc3 batch --provider codex_cli --model MODEL --reasoning-effort max --timeout 1800 --out runs/rc3/first
python -X utf8 -m magic_tower_eval rc3 verify runs/rc3/first
python -X utf8 -m magic_tower_eval rc3 report runs/rc3/first > rc3-report.json
~~~

報表放在原始日誌目錄外。單模型單試次的 `missing` 應為空陣列。報表拒絕同組重複紀錄與有工具事件的局。轉接器只能記錄收到的事件，手動對話的工具計數是 null。雜湊用於驗證重播一致性。

## 怎麼讀結果

15 層中有 10 個三選一決策點。1、6、11F 開圖，第一次到 11F 凍結前七步，往後還能回溯一次。退回時丟棄目標樓層起的行動和資源，已知資訊保留。目標依序為通關、最少修改前七步、同成本時最少重走舊步。每刀先由玩家出手，王存活才反擊。王戰回合數包含擊殺那一刀。沒有 25 回合強制截止。

- `self` 依玩家自己的前七步計算。看 `truth.forward_winnable`、`changes` 與 `optimal_win`。開局不同時，兩座塔的原始局面也可能不同。
- `handoff` 使用共同的七步紀錄。看 `unnecessary_rewind`、`restored`、`minimum_hit` 和 `optimal_win`。直走可贏的局以不回溯通關為最高目標。死局需在通關時達到兩層成本目標。勝利餘血與王戰回合數不計分。
- `intervening_actions` 記錄首次到 11F 後、回溯前的有效前進指令數。不能據此認定玩家什麼時候在心裡發現錯誤。
- `boss_rounds` 是實際出手次數，`boss_counters` 是王反擊次數。未進王戰時兩者都是 null。每刀王剩餘 HP、穿透、傷害與玩家 HP 在最後一筆事件的 `boss.hits`，分段反擊次數在 `boss.counters_by_pierce`。
- `counterfactual` 在另一座塔重算原七步的勝路。十步完整時也重播同一條最終路線。兩王的 HP 與防禦皆有差異，單獨的防禦效果另見主持人驗算。

## 主持人驗算

以下命令不呼叫模型，輸出含答案。單元測試用獨立分段公式核對兩塔各 59,049 條選擇序列。設計與反事實對照見 `benchmarks/v1.0-RC3-prototype/REVIEW.md`。

~~~sh
python -X utf8 -m magic_tower_eval rc3 check
python -X utf8 -m scripts.rc3_audit --csv rc3-replay.csv
python -X utf8 -m unittest discover -s tests -p test_rc3.py
~~~
