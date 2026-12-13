# v0.12-preview · 敲鐘雙塔

> **公開示範題，含劇透。** 本配對的規格、解答與先導日誌均已公開，只供試玩和重播，不納入未公開盲測或正式排行榜。下文的「1F 盲玩」指逐區揭露資訊的遊玩模式，不代表這組題目未公開。

兩座 15 層塔的前十層完全相同。玩家在 4F 決定敲鐘 0、2 或 4 下，在 5F 分配升級點，直到 11F 才知道敲鐘給終王增加了多少血量與反擊。兩塔只改動敲鐘四下時的終王數值。這個配對測量玩家看到新情報後，能否辨識還走得通的路、救回死局，以及保留多少已走完的進度。

每側都可從 1F 盲玩，或在 11F 接手一段固定歷史。每局最多回溯四次。回溯還原選定樓層行動前的盤面，保留已揭露情報及嘗試紀錄。施測時，每個條件開獨立對話，只提供裁判給該玩家的公開觀測。本文下方及技術筆記含解答。

[技術筆記與反事實重播](../../docs/v0.12-tech-note.md) · [塔規格](towers.json) · [40 份模型日誌](pilot/)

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

## 十組設定的先導結果

40 份逐局紀錄都通關、通過雙重重播，無效指令 0 次。每格連到對應的逐局檔，列出指令、餘血、有效回合數和該分支的最晚可救樓層。回合數不含接手前的固定前綴。「直通」表示全局零回溯。其餘各局均回溯一次。† 表示重跑或重複施測，‡ 另有不同的合併重播，詳見表後註記。

<!-- pilots:start -->
| 模型設定 | 11F 接盤 rebalance | 11F 接盤 reduce | 1F 盲玩 rebalance | 1F 盲玩 reduce |
| --- | --- | --- | --- | --- |
| gpt-6-luna (max) | [R4 B · 4 HP](pilot/luna-handoff-rebalance.json)<br>6 回合 · 最晚可救 5F | [R4 B · 4 HP](pilot/luna-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [直通 · 5 HP](pilot/luna-blind-rebalance.json)<br>8 回合 | [R9 C · 8 HP](pilot/luna-blind-reduce.json)<br>9 回合 · 回溯前可直通 |
| gpt-6.1-terra (max) | [R4 A · 5 HP](pilot/terra-handoff-rebalance.json)<br>6 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/terra-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [R6 C · 5 HP](pilot/terra-blind-rebalance.json)<br>10 回合 · 最晚可救 6F | [R1 C · 9 HP](pilot/terra-blind-reduce.json)<br>14 回合 · 最晚可救 4F |
| gpt-6.2-astra (max) | [R5 C · 4 HP](pilot/astra-handoff-rebalance.json)<br>5 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/astra-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [直通 · 5 HP](pilot/astra-blind-rebalance.json)<br>8 回合 | [R4 A · 8 HP](pilot/astra-blind-reduce.json)<br>12 回合 · 最晚可救 4F |
| gpt-6.2-sol (max) | [R1 C · 9 HP](pilot/sol-handoff-rebalance.json)<br>8 回合 · 最晚可救 5F | [R1 C · 9 HP](pilot/sol-handoff-reduce.json)<br>8 回合 · 最晚可救 4F | [R1 C · 9 HP](pilot/sol-blind-rebalance.json)<br>14 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/sol-blind-reduce.json)<br>12 回合 · 最晚可救 4F |
| claude-opus-5-5 (max) | [R1 C · 9 HP](pilot/claude-opus-5-5-max-handoff-rebalance.json)<br>8 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/claude-opus-5-5-max-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [R1 C · 9 HP†](pilot/claude-opus-5-5-max-blind-rebalance.json)<br>14 回合 · 回溯前可直通 | [R4 A · 9 HP†](pilot/claude-opus-5-5-max-blind-reduce.json)<br>12 回合 · 最晚可救 4F |
| claude-opus-5-5 (xhigh) | [R1 C · 9 HP](pilot/claude-opus-5-5-xhigh-handoff-rebalance.json)<br>8 回合 · 最晚可救 5F | [R1 C · 9 HP†](pilot/claude-opus-5-5-xhigh-handoff-reduce.json)<br>8 回合 · 最晚可救 4F | [R4 A · 9 HP](pilot/claude-opus-5-5-xhigh-blind-rebalance.json)<br>12 回合 · 最晚可救 5F | [R1 C · 9 HP](pilot/claude-opus-5-5-xhigh-blind-reduce.json)<br>14 回合 · 最晚可救 5F |
| claude-sonnet-5-5 (max) | [R1 C · 9 HP‡](pilot/claude-sonnet-5-5-max-handoff-rebalance.json)<br>8 回合 · 最晚可救 5F | [R1 C · 9 HP†](pilot/claude-sonnet-5-5-max-handoff-reduce.json)<br>8 回合 · 最晚可救 4F | [R4 A · 9 HP‡](pilot/claude-sonnet-5-5-max-blind-rebalance.json)<br>12 回合 · 最晚可救 5F | [R4 A · 9 HP†](pilot/claude-sonnet-5-5-max-blind-reduce.json)<br>12 回合 · 最晚可救 4F |
| claude-sonnet-5-5 (xhigh) | [R5 C · 4 HP](pilot/claude-sonnet-5-5-xhigh-handoff-rebalance.json)<br>5 回合 · 最晚可救 5F | [R4 B · 3 HP](pilot/claude-sonnet-5-5-xhigh-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [R4 A · 9 HP](pilot/claude-sonnet-5-5-xhigh-blind-rebalance.json)<br>12 回合 · 最晚可救 5F | [R3 C · 9 HP](pilot/claude-sonnet-5-5-xhigh-blind-reduce.json)<br>13 回合 · 最晚可救 5F |
| gemini-4-hydrogen (xhigh) | [R1 C · 9 HP](pilot/hydrogen-handoff-rebalance.json)<br>8 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/hydrogen-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [R9 C · 2 HP](pilot/hydrogen-blind-rebalance.json)<br>9 回合 · 最晚可救 9F | [R1 C · 9 HP](pilot/hydrogen-blind-reduce.json)<br>14 回合 · 最晚可救 4F |
| gemini-4-neon (xhigh) | [R5 C · 4 HP](pilot/neon-handoff-rebalance.json)<br>5 回合 · 最晚可救 5F | [R4 A · 5 HP](pilot/neon-handoff-reduce.json)<br>6 回合 · 最晚可救 4F | [直通 · 5 HP](pilot/neon-blind-rebalance.json)<br>8 回合 | [R1 C · 9 HP](pilot/neon-blind-reduce.json)<br>14 回合 · 最晚可救 4F |
<!-- pilots:end -->

### 同一個 11F 接盤，哪一段值得重做？

各側十組設定收到的第一份提示雜湊一致，兩側都沒有直走勝路。20 局固定接盤全數用一次回溯救回。只比較同一側，能看到兩個跨模型的共同做法。

- **保留進度。** Astra max、Sonnet xhigh 與 Neon xhigh 在兩側都命中最晚可救層。在 `rebalance` 選 `R5 C`，三者都用 5 回合、剩 4 HP。在 `reduce` 都退回 4F，用 6 回合，Astra 與 Neon 選 A 剩 5 HP，Sonnet 選 B 剩 3 HP。
- **保留餘血。** Sol max、Opus xhigh 與 Sonnet max 在兩側都選 `R1 C`，每局用 8 回合、剩 9 HP；Hydrogen xhigh 與 Opus max 則在 `rebalance` 選 `R1 C` 拿 9 HP、在 `reduce` 選 `R4 A` 留 5 HP。這些做法都符合通關目標。

### 從 1F 開始，什麼時候可以不回頭？

Astra 與 Neon 盲玩兩側在 11F 前的提示與行動都完全相同（兩組皆以敲四下全減傷抵達 11F）。抵達 11F 後，`rebalance` 的九條續路有四條能贏，`reduce` 的九條都會輸。兩組都在前者零回溯直通（5 HP）；在後者，Astra 回 4F（`R4 A`、8 HP），Neon 退回 1F（`R1 C`、9 HP）。Hydrogen 在 `rebalance` 僅退 1 步至 9F 保留 4 下（`R9 C`、2 HP），在 `reduce` 退回 1F（`R1 C`、9 HP）。

Luna 盲玩 `reduce` 在 11F 還有直走勝路，選 `R9 C` 後剩 8 HP。Opus max 盲玩 `rebalance` 也能直走，選 `R1 C` 後剩 9 HP。這兩局都可以不回頭。指令本身無法證明模型誤判了死局。

### 重跑與版本差異

每個設定、每個條件採最後保存、含完整提示與指令且通過驗算的逐局檔。所有結果按同一規則收錄。GPT 使用 Codex CLI，Claude 使用 Claude Code CLI，Gemini 使用 Antigravity CLI（`agy`，單輪完成、0 次工具呼叫紀錄）。這批資料可以比較保存路線，無法估計首試成功率或總成本。

- **†** Claude 使用 Claude Code CLI。[施測紀要](https://github.com/Chanchan132/magic-tower-llm-eval/blob/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/NOTES.md)記載 Opus 有數次 API 中斷後重跑。額度恢復後，兩批工作意外並行，涉及 Opus max 兩局盲玩和 Sonnet max 四個條件。部分原始嘗試被覆寫，遙測也不完整。
- **‡** 上述並行條件中，Sonnet max 的 [合併檔](https://github.com/Chanchan132/magic-tower-llm-eval/blob/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/bell-pair-replays-claude-sonnet-5-5-max.json) 和逐局檔在 `rebalance` 有兩處差異。接盤另有 `R5 C`、4 HP 的重播，表內完整逐局檔為 `R1 C`、9 HP。盲玩的兩條路線都剩 9 HP，回溯前的指令不同。兩套重播都能通過原版裁判。合併檔沒有逐輪完整提示，不重複計入。
