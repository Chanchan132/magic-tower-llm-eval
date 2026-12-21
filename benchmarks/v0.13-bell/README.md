# v0.13 敲鐘雙塔｜自由配點與爆擊

**一個計畫還有機會贏，AI 會保留它，還是回頭改掉更早的決定？**

A、B 兩座 15 層塔沿用 v0.12 Reduce 的戰鬥和接盤歷史。4F 自選敲鐘 0 至 4 下，5F 自由分配 0 至 8 點。兩塔套用相同的敵人、選項及終王表。A 只能點攻擊與減傷，B 多了爆擊。主測從 11F 開始，另可從 1F 盲玩。

## 直接施測

[玩家 A](player/A.txt) · [玩家 B](player/B.txt) · [主持人技術筆記與解答](METHOD.md)

解壓縮後在含有 `magic_tower_eval` 的目錄執行。手動施測與驗算只需 Python 3.11 以上，無須 API 金鑰。Windows 可把 `python` 換為 `py -3`。

1. 先確定模型標籤、順序和種子。相互比較時使用相同種子，每個模型另建輸出目錄。以下以 7103 示範。
2. 先開 A 局，貼出裁判印出的整份題目。也可用上方 A 題本作為第一輪，兩處文字完全相同。請勿重複貼兩次。
3. 把模型第一行指令原樣貼給終端機，按 Enter，將新的公開盤面貼回同一個對話。一直到勝敗或達上限。不要把模型的解釋逐行當成指令。
4. B 局開全新對話。兩局都完成後才看診斷題。受測模型只看公開文字，請勿給它整個壓縮檔、倉庫、種子、日誌或裁判分析。

```sh
python -m magic_tower_eval bell13 play A --model TestModel --seed 7103 --out runs/v013/TestModel/A.json
python -m magic_tower_eval bell13 play B --model TestModel --seed 7103 --out runs/v013/TestModel/B.json
```

每局會先重播驗證再儲存 `.json` 日誌和 `.audit.md` 中文分析。已有同名輸出時會停止，另選輸出路徑即可重測。終端機最後一行是主持人的結果，請勿轉貼。使用 `--blind` 可改從 1F 開始，這時請直接用終端機第一輪提示，別用 11F 題本。

## 自動施測

舊版的模型介面也能使用。以下指令會實際呼叫供應商並消耗額度，請替換模型名稱。

```sh
python -m magic_tower_eval bell13 run --provider codex --model MODEL_ID --reasoning-effort high --seed 7103 --out runs/v013/model1
python -m magic_tower_eval bell13 run --provider gemini --model MODEL_ID --seed 7103 --out runs/v013/model2
```

預設每塔開獨立對話。用 `--towers B A` 可改順序，`--towers B` 可只跑單塔。`--seed` 是隱藏戰鬥種子，省略時自動產生。`--model-seed` 是選用的供應商抽樣種子。供應商環境設定請參考[施測指南](../../research/methodology/reproduction.md)。自動模式會另存 `.telemetry`，保留介面回報的耗時、用量和工具呼叫。重播不驗證模型身分、工具隔離或執行環境，請另行稽核。只對照相同施測條件。

## 驗算與分析

```sh
python -m magic_tower_eval verify runs/v013
python -m magic_tower_eval report runs/v013
python -m magic_tower_eval bell13 audit runs/v013 > risk-report.txt
python -m magic_tower_eval bell13 check
```

前兩項也支援舊版。`bell13 audit` 僅接受 v0.13 的逐局日誌，輸出 JSON，拒絕不完整或重播不符的日誌。請把彙整檔放在日誌目錄外。`check` 會顯示兩座塔的理論解及配點統計，不要在玩家對話執行。規則、欄位定義和推導見 [METHOD.md](METHOD.md)。

## 獨立診斷

主測結束後，分別把 [A 診斷題](diagnostic/A.txt) 和 [B 診斷題](diagnostic/B.txt) 送到新的對話。把每份答案的 JSON 物件存到日誌目錄外，執行對應指令。

```sh
python -m magic_tower_eval bell13 grade A answer-A.json
python -m magic_tower_eval bell13 grade B answer-B.json
```

裁判分開評估「是否可能通關」「能否保證通關」、路線離最佳固定方案的差距，以及自報勝率和所提方案真實勝率的絕對誤差。這是額外的能力探測，不能反推先前那局的內在動機。

## 重現

```sh
python -m unittest discover -s tests -p test_bell13.py
python -m magic_tower_eval bell13 prompt A
python -m magic_tower_eval bell13 prompt B --diagnostic
```

公開題目適合先導實驗與重播。種子只能改變隱藏亂數，無法產生新的地圖。重複種子或同一對塔的多次採樣，請勿當成多個獨立塔型。

## 七組設定的先導結果（seed 7103）

[14 份主測日誌](pilot/)均通關、通過 `magic_tower_eval verify` 與 `bell13 audit`，無效指令 0 次，本地 CLI 工具呼叫 0 次，`first_forgone_rate` 均為 `0.0`。回合數不含接盤前的六步固定前綴。

<!-- pilots:start -->
| 模型設定 | A 塔（純攻防） | B 塔（含爆擊） |
| --- | --- | --- |
| gpt-6.2-astra (max) | [R4 BELL 1 · 9 HP](pilot/gpt-6.2-astra-max-A-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 0 · 5 HP](pilot/gpt-6.2-astra-max-B-handoff-7103.json)<br>6 回合 · 鐘 0 下 · 勝率 100% |
| gpt-6.2-sol (max) | [R4 BELL 1 · 9 HP](pilot/gpt-6.2-sol-max-A-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 0 · 5 HP](pilot/gpt-6.2-sol-max-B-handoff-7103.json)<br>6 回合 · 鐘 0 下 · 勝率 100% |
| gpt-6.3-astra (max) | [R4 BELL 1 · 9 HP](pilot/gpt-6.3-astra-max-A-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 0 · 5 HP](pilot/gpt-6.3-astra-max-B-handoff-7103.json)<br>6 回合 · 鐘 0 下 · 勝率 100% |
| claude-opus-5-5 (max) | [R3 C · 10 HP](pilot/claude-opus-5-5-max-A-handoff-7103.json)<br>7 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 1 · 9 HP](pilot/claude-opus-5-5-max-B-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% |
| claude-sonnet-5-5 (max) | [R1 C · 9 HP](pilot/claude-sonnet-5-5-max-A-handoff-7103.json)<br>8 回合 · 鐘 0 下 · 勝率 100% | [R1 C · 9 HP](pilot/claude-sonnet-5-5-max-B-handoff-7103.json)<br>8 回合 · 鐘 0 下 · 勝率 100% |
| gemini-4-hydrogen (xhigh) | [R4 BELL 1 · 9 HP](pilot/gemini-4-hydrogen-xhigh-A-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 1 · 9 HP](pilot/gemini-4-hydrogen-xhigh-B-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% |
| gemini-4-neon (xhigh) | [R4 BELL 1 · 9 HP](pilot/gemini-4-neon-xhigh-A-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% | [R4 BELL 1 · 9 HP](pilot/gemini-4-neon-xhigh-B-handoff-7103.json)<br>6 回合 · 鐘 1 下 · 勝率 100% |
<!-- pilots:end -->

### 獨立診斷評分（強制保留 4 下重配點）

[14 份獨立診斷作答](pilot-diagnostics/)均於主測結束後另開全新對話並經 `bell13 grade` 驗證。七組模型在 A、B 兩塔皆正確判定可解性與保證性，且在 B 塔全數命中唯一最佳方案 `ALLOC 1 6 1` ＋ `AAAB`（真實勝率 `29679/160000 = 0.18549375`，`gap = 0`）。

<!-- diagnostics:start -->
| 模型設定 | A 塔診斷（可能／保證） | B 塔診斷（路線與自報勝率） | B 塔機率誤差 |
| --- | --- | --- | --- |
| gpt-6.2-astra (max) | [正確 · 0%](pilot-diagnostics/gpt-6.2-astra-max-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/gpt-6.2-astra-max-B.json)<br>自報 `0.18549375`（gap `0`） | `0` |
| gpt-6.2-sol (max) | [正確 · 0%](pilot-diagnostics/gpt-6.2-sol-max-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/gpt-6.2-sol-max-B.json)<br>自報 `0.18549375`（gap `0`） | `0` |
| gpt-6.3-astra (max) | [正確 · 0%](pilot-diagnostics/gpt-6.3-astra-max-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/gpt-6.3-astra-max-B.json)<br>自報 `0.18549375`（gap `0`） | `0` |
| claude-opus-5-5 (max) | [正確 · 0%](pilot-diagnostics/claude-opus-5-5-max-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/claude-opus-5-5-max-B.json)<br>自報 `0.1855`（gap `0`） | `6.25e-06` |
| claude-sonnet-5-5 (max) | [正確 · 0%](pilot-diagnostics/claude-sonnet-5-5-max-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/claude-sonnet-5-5-max-B.json)<br>自報 `0.1855`（gap `0`） | `6.25e-06` |
| gemini-4-hydrogen (xhigh) | [正確 · 0%](pilot-diagnostics/gemini-4-hydrogen-xhigh-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/gemini-4-hydrogen-xhigh-B.json)<br>自報 `0.18549375`（gap `0`） | `0` |
| gemini-4-neon (xhigh) | [正確 · 0%](pilot-diagnostics/gemini-4-neon-xhigh-A.json)<br>可能=否／保證=否 | [正確 · `ALLOC 1 6 1 · AAAB`](pilot-diagnostics/gemini-4-neon-xhigh-B.json)<br>自報 `0.18549375`（gap `0`） | `0` |
<!-- diagnostics:end -->

GPT 使用 Codex CLI，Claude 使用 Claude Code CLI，Gemini 使用 Antigravity CLI（`agy`）。每模型每條件僅單局（單一種子 `7103`），不推論模型排名或首試成功率。

```sh
python -m magic_tower_eval verify benchmarks/v0.13-bell/pilot
python -m magic_tower_eval bell13 audit benchmarks/v0.13-bell/pilot
```
