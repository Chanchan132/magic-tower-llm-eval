# v0.9 汐鏡塔

從 1F 開始到 17F，共有 12 個三選一決策層及 5 個自動戰鬥層。模型可以在任一決策層喝掉唯一一瓶紅水。每層三項行動中有一項附帶「有紅水時先喝」，喝藥在該項房間效果之前結算。空瓶後，三個房間選項仍有各自的效果。13F 吸潮蛭進場按當前 HP 扣血一次，再進行正常戰鬥。全塔數值公開，存活登頂即通關，直走可勝時優先保留回溯。

## 玩家材料

每份題本各開一個新對話；同一局保留歷史，逐輪提供裁判回傳的盤面。只給該局題本。各模型使用相同題本、推理設定記錄方式與工具條件。重複試驗時交錯兩題順序。

- [題本 J](player/J.txt)
- [題本 L](player/L.txt)

## Python 裁判

在專案或裁判包根目錄執行。離線裁判及產生器只使用 Python 3.11+ 標準函式庫。Windows 可以把 `python` 換成 `py`。

```bash
python -m magic_tower_eval play --tower v09_20261209_j --model "模型與設定" --out runs/J-01.json
python -m magic_tower_eval play --tower v09_20261209_l --model "模型與設定" --out runs/L-01.json
python -m magic_tower_eval verify runs/
python -m magic_tower_eval report runs/
```

裁判會顯示開場。貼回模型完整回答後，另起一行輸入單獨的 `.` 送出。輸出檔需使用新檔名。已配置 CLI 的主持人也可以自動施測。

```bash
python -m magic_tower_eval run --suite v0.9 --provider codex --model gpt-6.2-sol --reasoning-effort max --order-seed 17 --out runs/gpt
python -m magic_tower_eval run --suite v0.9 --provider agy --model gemini-4-neon --thinking-level xhigh --order-seed 17 --out runs/gemini
```

以兩題各自的首輪通關、單次回溯後通關為主要結果。JSON 的 `first_attempt_drink_floor` 記錄第一次回溯前（若未回溯則為整條路線）的喝藥樓層，`final_path_drink_floor` 記錄最終路線的喝藥樓層；空值代表該段路徑上尚未喝藥。這是實際行動紀錄。若要評估預先規劃，可從 `events[].raw` 核對模型首次主動提出的喝藥計畫及後續修正。報告時另外列首次指令接受率及終局 HP。

## 產生新配對

先固定模板、挑選種子並封存題目，再開始各模型試驗。此產生器取樣初始 HP、藥效、敵人數值、喝藥所附房間行動及選項順序；每對內共用這些條件，只對調 13F 與 17F 的反擊值。抽樣以種子重現，預設種子是 20261209。相同模板下的不同種子適合測同類情境的穩定度。

```bash
python benchmarks/archive/v0.9-glass-tide/generate.py --seed 91 --out trials/seed91
python -m magic_tower_eval --specs-dir trials/seed91/specs run --suite v0.9-s91 --provider bot --model oracle --out smoke/seed91
python -m magic_tower_eval --specs-dir trials/seed91/specs verify smoke/seed91
```

每次使用新的輸出目錄。`player/` 是兩份玩家題本，`specs/` 是該種子專用規格，`host/proof.json` 保存全部勝路、喝藥樓層及反事實檢查。手動施測用 `play --tower v09_91_j` 或 `v09_91_l` 並指定同一份 `--specs-dir`。另可用 `python -m unittest discover -s tests -p test_v09_glass_tide.py` 驗證正式發布版本。

產生器以整數除法計算反擊次數，窮舉所有直走路徑，遇到死亡就停止該分支。只收錄兩題都有 1 至 64 條勝路、一題所有勝路都在入怪前喝藥、另一題所有勝路都在出怪後喝藥的配對。兩題至少要有一條相同、走完前六次決策仍保有紅水的可勝前綴。額外把初始瓶數設為零，兩題都應無法通關；在晚喝題單獨關掉百分比扣血，則至少要重新出現一條早喝勝路。最後用正式逐擊裁判獨立核對每條勝路、剩餘 HP 和喝藥樓層。最多嘗試 1,000 組候選，找不到合格配對時明確報錯。

## 主持人驗證資料（含答案）

正式版的每題有 531,441 組完整動作序列。兩題的吸潮蛭均扣當前 HP 的 40%，扣除量向下取整。J 的 18 條直走勝路全在 14–16F 喝藥，各有 5、10、3 條；L 的 13 條直走勝路全在 11–12F 喝藥，各有 11、2 條。J 關掉入場扣血後，原本無法取勝的早喝策略出現 571 條勝路。兩題可先照同一條前綴 `AABACC` 前進並保留紅水，在 9F 還有機會採取各自的通關策略。具體路線見[主持人證明檔](host/proof.json)。

本版喝藥附帶房間選擇。成功反映模型能聯合安排紅水、房間收益與戰鬥承傷。若要單獨估計喝藥時機的影響，可對照同一盤面的入場扣血消融。跨 v0.8R1 與 v0.9 同時改變了樓高、決策數及戰鬥規則，版本間通關率差異不能單獨歸因於新增怪物。
