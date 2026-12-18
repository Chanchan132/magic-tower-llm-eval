# 潮燈塔 v0.8｜十五層三擇試驗版

**一座塔、兩種入口。** 15 層、10 個決策點，每個決策點有 A／B／C。其餘五層自動戰鬥或結算。沿用 v0.7R1 的確定性戰鬥、一次生前回溯、黃鑰匙終門與三擇改選。沒有新資源系統；人工裁判仍完全離線。

| 入口 | 玩家從哪裡開始 | 想測什麼 |
| --- | --- | --- |
| 全程盲玩（blind） | 1F；自己走完 10 個決策點 | 為後段保留資源，並察覺自己的選擇何時已讓盤面無解 |
| 固定交接（handoff-1／handoff-2） | 8F；前 5 個決策已作出，仍有一次回溯 | 判斷能否直走、找對回溯樓層、選對替代動作、完成後續 |

兩種入口都給玩家**全塔規則與公開數值**。這裡的盲玩是「沒有先驗路線和答案」，不是遮住未來敵情。兩個交接案的實際盤面和歷史相同，只改最後守門人的 1 HP。先分開看入口成績，不混成一個通關率。

## 用本機開一局

解壓，在同一層資料夾開啟終端機。建議 Python 3.11 以上，不需額外套件、網路或金鑰。Windows 可使用 `py`。

```powershell
py referee.py blind
py referee.py handoff-1
py referee.py handoff-2
py referee.py handoff-1 --log logs/handoff-1.json
```

輸入 `A`、`B`、`C`、`END`，或依畫面指定回溯樓層與替代行動。回溯格式是 `R樓層 選項`（樓層數字後不加 F）。格式錯誤不會推進遊戲；戰敗便不能回溯。請每局用新的紀錄檔名。

想重跑完整離線驗證：`py validate.py`。**輸出含解答**，不要和玩家一起開。

## 用 Gemini API 試跑（選填）

在這個資料夾開啟 PowerShell，不用另外安裝 Python 套件：

```powershell
# 不連網、不耗用額度：確認裁判、指令與紀錄流程
python -X utf8 gemini_play.py blind --mock

# 只呼叫一次 API：確認金鑰及模型可用
python -X utf8 gemini_play.py blind --max-calls 1

# 試跑一局並保留紀錄（每局請用新檔名）
python -X utf8 gemini_play.py blind --log logs/gemini-blind-01.json
```

用 [Google AI Studio](https://aistudio.google.com/api-keys) 建立 API key。程式會讀取目前環境的 `GEMINI_API_KEY`；未設定時會在 PowerShell 要求隱藏輸入。不要把 key 寫進命令列、程式碼、紀錄或公開頁面。

目前預設模型為 [Gemini 4 Neon](https://aistudio.google.com/models/neon)，可用 `--thinking-level low` 做低思考檔位的連通測試。Neon 每次請求的輸出上限預設為 8192 tokens，可用 `--max-output-tokens` 調整。每單局最多呼叫 12 次（含無效動作），不自動重送失敗的 API 請求。可用 `--model 模型ID` 和 `--max-calls 20` 自訂。將 `blind` 換成 `handoff-1` 或 `handoff-2` 可試不同入口。若到達請求上限，但仍在遊戲中，紀錄會標明未結束。

實跑會把選定入口的玩家開場、裁判回覆與本局對話送給 Google Gemini API，不傳主持人手冊、解答或原始題庫檔。JSON 紀錄僅存在本機；試跑與模擬的結果不等同於正式評測。

## 檔案怎麼用

- `player/`：三份可直接複製的玩家開場文字。未來要施測時，只給該局的開場與逐輪裁判輸出。
- `host/HOST_GUIDE.md`：主持人手冊、配對驗算、一次回溯的完整可救矩陣。內含解答。
- `host/proof.json`：機器可讀的離線驗算結果。內含解答。
- `specs/`（位於倉庫根目錄）：`v0.8_tide_lantern_blind.json` 與 `v0.8_tide_lantern_handoff.json`，可交給統一評測 CLI 讀取，不要發給受測模型。
- `referee.py`／`validate.py`：本機人工跑局和窮舉驗證；亦可直接於倉庫根目錄使用 `python -m magic_tower_eval run --suite handoff --provider codex_cli|agy_cli ...` 自動化施測。

已整合至 `Chanchan132/magic-tower-llm-eval` 主倉庫，網頁試玩版見 [潮燈塔試玩頁](https://chanchan132.github.io/magic-tower-llm-eval/play/)，授權見倉庫根目錄 `LICENSE`。
