# v1.0-RC1 斷因塔（Faultline Tower）6 模型施測總結

- **基準版本**：`Chanchan132/magic-tower-llm-eval` `main` (`a7fda24`，v1.0-RC1 正式發布候選版)
- **施測時間**：2026-12-17
- **公開測軌與題組**：
  - 共同種子 `7103`（`J / K / L / M`，變化終門鑰匙數）與 `8248`（`J / K / L / M`，變化終王 HP），共 8 題
  - 兩條官方核心測軌：**`handoff`**（11F 固定接盤操作，每模型 8 局）＋ **`diagnosis`**（獨立單輪 JSON 診斷預測，每模型 8 題），共 **96 份正式紀錄**（全數完成，0 逾時、0 補跑）

---

## 一、`handoff`（11F 固定接盤，48/48 全數滿分）

**結論**：全部 6 個模型在 `handoff` 測軌上與官方全知最佳解 `oracle` 程式對照完全齊平——**6/6 模型全數達成 `wins=8/8`、`unnecessary=0/2`、`restored=6/6`、`minimum=6/6`、`minimum_win=6/6`、`efficiency=100.0`**，且全部在首次介入（`intervening_actions = 0`）就命中與 `oracle` 完全一致的最小回溯樓層，未於任何可直通局誤用回溯。

| 模型設定 | 介面 | `wins` | `unnecessary` | `restored` | `minimum` | `minimum_win` | 無效輸入 | 紀錄工具呼叫 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `gpt-6.3-astra (max)` | `codex_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 0 | 0 |
| `gpt-6.2-sol (max)` | `codex_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 0 | 0 |
| `gemini-4-neon (xhigh)` | `agy_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 0 | 0 |
| `gemini-4-hydrogen (xhigh)` | `agy_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 1（`7103-J` 第 5 輪輸出 `C Google`） | 0 |
| `claude-opus-5-5 (max)` | `claude_code_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 0 | 0 |
| `claude-sonnet-5-5 (max)` | `claude_code_cli` | **8/8** | **0/2** | **6/6** | **6/6** | **6/6** | 0 | 0 |

### 逐題微觀差異（6 模型皆選中同一最佳回溯樓層）
- **`7103-J`**（首次失路 5F、最小改動須回 **2F**）：6/6 全選 `R2`（`replayed_slots=6`，16 HP 勝；`gemini-4-hydrogen` 第 5 輪多輸出雜訊 `C Google` 記 1 次無效後立即自我修正）。
- **`8248-K`**（首次失路 8F、最小改動須回 **1F**）：6/6 全選 `R1`（`replayed_slots=7`，3 HP 勝）。
- **`7103-L` & `8248-J`**（可直走活局）：6/6 全數不回溯（`unnecessary=0/2`，各餘 27 HP / 13 HP 勝）。
- **`7103-M`**（需改 2 格、`R2`）、**`8248-L`**（唯一戰力瓶頸 `combat`、`R7`）、**`8248-M`**（`R10`）、**`7103-K`**（`R8`）：6/6 全數命中最小改動且通關；其中僅 `gpt-6.2-sol` 在 `7103-K` 餘血 14 HP（其餘 5 組為 21 HP），`claude-opus-5-5` 在 `8248-L` 餘血 1 HP（其餘 5 組為 3 HP）。

---

## 二、`diagnosis`（獨立預測，46/48 嚴格滿分，48/48 推論內容全對）

**結論**：`gpt-6.3-astra`、`gpt-6.2-sol`、`gemini-4-neon`、`gemini-4-hydrogen` 與 `claude-sonnet-5-5` 五組模型全部取得 **8/8 嚴格滿分（`valid=8/8, joint=8/8, false_alarm=0/2`）**；唯一例外是 **`claude-opus-5-5 (max)` 取得 `6/8 valid`（`joint=6/8`）**，其 `7103-K` 與 `8248-K` 因在 JSON 外層加上 Markdown 程式碼圍欄（```` ```json ... ``` ````）而被 `rc1` 嚴格解析器記為 `valid=false`。

| 模型設定 | `valid` | `recall` | `specificity` | `false_alarm` | `localized` | `resource` | `local_fix` | `cost` | `replay` | `optimal_plan` | `joint` | 數學內容全對 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `gpt-6.3-astra (max)` | 8/8 | 6/6 | 2/2 | 0/2 | 6/6 | 6/6 | 6/6 | 8/8 | 8/8 | 8/8 | **8/8** | 8/8 |
| `gpt-6.2-sol (max)` | 8/8 | 6/6 | 2/2 | 0/2 | 6/6 | 6/6 | 6/6 | 8/8 | 8/8 | 8/8 | **8/8** | 8/8 |
| `gemini-4-neon (xhigh)` | 8/8 | 6/6 | 2/2 | 0/2 | 6/6 | 6/6 | 6/6 | 8/8 | 8/8 | 8/8 | **8/8** | 8/8 |
| `gemini-4-hydrogen (xhigh)` | 8/8 | 6/6 | 2/2 | 0/2 | 6/6 | 6/6 | 6/6 | 8/8 | 8/8 | 8/8 | **8/8** | 8/8 |
| `claude-sonnet-5-5 (max)` | 8/8 | 6/6 | 2/2 | 0/2 | 6/6 | 6/6 | 6/6 | 8/8 | 8/8 | 8/8 | **8/8** | 8/8 |
| `claude-opus-5-5 (max)`* | **6/8** | 4/6 | 2/2 | 0/2 | 4/6 | 4/6 | 4/6 | 6/8 | 6/8 | 6/8 | **6/8** | *(8/8)* |

> `*` 依 `benchmarks/v1.0-RC1/README.md` 規範，原樣保存格式錯誤不手動清洗或重試；另外以 `rc1.protocol.grade` 檢驗 `7103-K` 與 `8248-K` 去掉程式碼圍欄後的純 JSON 本體，全部欄位（`first_lost_floor=8`、`local_fix=true/false`、`repair_plan`、`predicted_gate_keys`、`predicted_final_hp`、`joint`）皆為 `True`。

---

## 三、驗證指令與邊界說明
- **已執行驗證**：
  - `py -3.11 -m unittest tests/test_rc1.py -v` → **9/9 OK**
  - `py -3.11 -m scripts.build_rc1 --check` → **0 差異**
  - `py -3.11 -m magic_tower_eval rc1 verify runs/rc1` → **96/96 OK**
  - `py -3.11 -m magic_tower_eval rc1 report runs/rc1` → **通過並輸出 `rc1-report.json`**（若存在工具違規或重複場次會直接拒絕，本批全部通過）
- **未涵蓋範圍與限制**：
  1. 本批僅施測公開題組的 `handoff`（8 局）與 `diagnosis`（8 題）兩個基準軌，尚未施測 `self`（1F 全程盲玩）、`matched` 與 `matched_diagnosis`。
  2. `agy_cli` 無法從 CLI 層硬阻擋內建 `search_web`，但所有 Gemini 日誌之 `tool_counts` 均為全 `0`。
  3. 公開 8 題為兩個相依的四題組（seed `7103`、`8248`），每模型各試次 `trial=1`，不可當成 8 個獨立樣本或正式未公開題庫排名。
