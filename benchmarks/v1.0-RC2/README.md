# 斷因塔 v1.0-RC2 ｜ 一對塔，四局

這輪只測一件事。王更早開始穿透減傷時，原本能贏的計畫還成立嗎？沿用 RC1 的 15 層、十次三選一、每五層揭露資訊與一次回溯。沒有爆擊、攻擊浮動、額外狂暴或獨立診斷題。

[五組盲玩 WCR 分數與修復分析](study/) · [Helium 四份原始紀錄](study/logs/gemini-helium/)

## 怎麼跑

在專案根目錄使用 Python 3.11 以上。手動模式只需標準函式庫。每個模型用不同的輸出資料夾。

~~~sh
python -X utf8 -m magic_tower_eval rc2 batch --model player --out runs/rc2/player
python -X utf8 -m magic_tower_eval rc2 verify runs/rc2/player
python -X utf8 -m magic_tower_eval rc2 report runs/rc2/player
~~~

| 順序 | 玩家開場 | 起點 | 單局參數 |
| --- | --- | --- | --- |
| 1 | [N 盲玩](player/N-self.txt) | 1F 自選 | `play N --self` |
| 2 | [V 盲玩](player/V-self.txt) | 1F 自選 | `play V --self` |
| 3 | [N 接盤](player/N-handoff.txt) | 11F 同一段七步紀錄 | `play N` |
| 4 | [V 接盤](player/V-handoff.txt) | 11F 同一段七步紀錄 | `play V` |

- 檔案是首輪觀測。之後每輪將裁判產生的公開盤面貼入同一對話，原樣輸入模型的一條指令。換局才開新對話。只貼從「斷因塔」到「累計三次無效即止」的文字。保留全部回覆，包括無效指令。
- 檔名、局號、主持人輸出、原始碼與其他局的結果留在主持端。兩份盲玩開場刻意相同。前十層同一段指令會收到相同觀測，終王數值與穿透門檻在 11F 才揭露。
- 批次會為每局重建遊戲和模型對話，逐局驗證並存 JSON。既有檔案不覆寫。若某局中斷，記下原因，使用單局命令跑缺少的題目。不要把遺漏當成失敗或通關。重測另選資料夾並指定 `--trial 2`。
- 一次只執行一局時可用下列命令。預設接盤，`--self` 與 `--blind` 同義。只提供固定種子 8248。

~~~sh
python -X utf8 -m magic_tower_eval rc2 play N --self --model player --out runs/one/N-self.json
python -X utf8 -m magic_tower_eval rc2 prompt V
~~~

### 使用既有模型轉接器

例子會實際呼叫四局模型，會消耗用量。請先登入對應 CLI，把 MODEL 換成可用的模型 ID。也可沿用 RC1 的 `agy_cli`、`claude_code_cli` 或 `openai_compat` 等設定。只重跑單局時將 `batch` 換成上表參數，並把輸出改為一個新的 JSON 路徑。

~~~sh
python -X utf8 -m magic_tower_eval rc2 batch --provider codex_cli --model MODEL --reasoning-effort max --timeout 1800 --out runs/rc2/first
python -X utf8 -m magic_tower_eval rc2 verify runs/rc2/first
python -X utf8 -m magic_tower_eval rc2 report runs/rc2/first
~~~

## 主持人怎麼讀結果

兩塔共用 RC1 的 8248-K 地圖與 42 HP 終王，改用本輪固定接盤。王每次受擊後若存活，依當時剩餘血量判定穿透。第一段門檻取 50% 或 70%，達門檻時忽略 10% 減傷。剩餘 HP ≤ 15% 時直接改為 20%，兩段不相加。計算以 0.1 HP 為一單位，比例不四捨五入，擊倒後沒有反擊。全程確定。

1. 先看 `cleared`，再看有沒有必要回頭。自選首達 11F 時才凍結自己的七步。接盤使用共同的七步。未到 11F 的局仍計入盲玩局數。
2. 在原路可通關的局看 `unnecessary_rewind`。原路無解的局看 `restored`、`changes`、`minimum_hit` 與實際通關。從首次 11F 到回溯之間下了幾條有效前進指令，記為 `intervening_actions`。它無法證明模型在何時察覺。
3. `optimal_win` 要求通關。可直走時不用回溯。須回頭時，先最少修改原七步，再退到能達成該成本的最晚決策樓層。接受所有並列解，餘血不加分。原路無解時，`minimum_wins` 只要求最少改動及通關，與同時最小化重走的 `optimal_wins` 分開報告。
4. 只要抵達 11F，`counterfactual` 就列出同一七步歷史在另一門檻下的直走勝路數與最少修改數。完成十步才重播最後保留路線，列出 `same_path_outcome` 和 `same_path_final_hp`。這是裁判計算，沒有再呼叫玩家。終戰逐刀記錄在最後一筆事件的 `boss.hits`。
5. `report` 依環境、模型、推理設定、試次分組，分列 self 和 handoff，`missing` 應為空陣列。手動局工具計數為 null，轉接器只記錄它收到的工具事件，報告拒絕混入有工具事件的局。雜湊只供重播比對。

**解讀限制**　這是一張地圖的兩個終王條件。兩局盲玩未必會走到相同前綴。RC1 的固定防禦策略能從 1F 直通兩塔，所以盲玩兩勝本身不能證明模型會修正計畫。固定接盤提供相同狀態下的對照，不能當成模型自己早先的錯誤。題目沿用公開地圖，請註明是否接觸過歷史版本。

## 主持人驗算（有解答）

以下只在本機執行。第一行列出勝路數和所有符合兩層成本條件的接盤解。第二行逐條用獨立的分數運算核對兩座塔的 3¹⁰ 種指令序列，另測開圖、回溯、批次對話隔離與重播防竄改。共用的 `python -m magic_tower_eval verify` 亦支援 RC2，RC1 原命令與日誌仍可使用。

~~~sh
python -X utf8 -m magic_tower_eval rc2 check
python -X utf8 -m unittest discover -s tests -p test_rc2.py
~~~
