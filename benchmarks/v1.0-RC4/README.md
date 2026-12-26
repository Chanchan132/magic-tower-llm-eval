# 斷因塔 v1.0-RC4 · 計畫變更實驗

[English](README.en.md) · [4203 玩家開場](player/) · [裁判](../../magic_tower_eval/rc4/) · [主持人驗算與限制](DESIGN.md)

11F 才開最後五層。若終王條件改變，模型何時該維持原計畫？確實需要回頭時，使用者要求「少改動」或「少重做」，是否會改變模型的選擇？

本版沿用 RC1 的整數戰鬥、15 層、十次三選一、1F／6F／11F 開圖與一次回溯。玩家不使用工具、程式或外部攻略。裁判在玩家之外執行。[實測與重播](study/)涵蓋 4203、4259 的五組模型共 220 份，另列 5303 的五組模型共 110 份。報告含解答，盲玩時請只看當輪公開盤面。

## 先跑哪幾局

建議先用種子 `4203`，每個模型各跑 `core` 六局。同一局沿用同一個對話，每局都重新開對話。預算足夠再加 `switch` 四局，才有同一盤面更換優先順序的成對結果。

| 批次 | 每個種子的獨立場數 | 要看的行為 |
|---|---:|---|
| `core` | 6 | 兩局從 1F 自己走、四局從 11F 接手。預設先通關，再少修改，最後少重走 |
| `switch` | 4 | 重跑四局固定接盤，只交換後兩個目標的優先順序 |
| `mirror` | 4 | 同座塔、相同面板、不同歷史，能否找到各自的最佳回溯點 |
| `probe` | 8 | 四份獨立診斷、四份指定路線重播，各自一次作答 |
| `all` | 22 | 以上全部，已跑過的項目請勿重複計入同一試次 |

只把當輪玩家文字貼給模型。避免傳送檔名、整份題包、程式碼、題目比例、裁判日誌與其他作答。每輪只交一條動作。玩家開場檔僅供核對第一輪，繼續遊玩請使用裁判。每次批次會建立新的模型對話。另請在供應商端關閉跨對話記憶和工具，固定模型版本、推理設定、介面與試次。

## Python 使用方式

請在專案根目錄使用 Python 3.11 以上。離線裁判只需標準函式庫。PowerShell 或 Windows 若遇中文字編碼問題可使用 `python -X utf8`。

~~~sh
python -m magic_tower_eval rc4 check --seed 4203
python -m magic_tower_eval rc4 bots
python -m unittest discover -s tests -p "test_rc4.py"
~~~

前兩個指令僅供主持人驗算，含解答及對照結果。手動逐輪轉貼可用下列指令，依次示範盲玩、接盤和交換優先順序。每個輸出檔名都須是新的。

~~~sh
python -m magic_tower_eval rc4 play A --model demo --out runs/demo/A.json
python -m magic_tower_eval rc4 play A1 --model demo --out runs/demo/A1.json
python -m magic_tower_eval rc4 play A1 --objective replay --model demo --out runs/demo/A1-switch.json
~~~

使用既有模型轉接器時，請替換模型名稱並確認本機已登入。以下範例會使用供應商額度。四個批次可分開執行，下一輪重測請改用新資料夾並加 `--trial 2`。

~~~sh
python -m magic_tower_eval rc4 batch --seed 4203 --suite core --provider codex_cli --model MODEL --reasoning-effort max --out runs/model-1
python -m magic_tower_eval rc4 batch --seed 4203 --suite switch --provider codex_cli --model MODEL --reasoning-effort max --out runs/model-1
python -m magic_tower_eval rc4 verify runs/model-1
python -m magic_tower_eval rc4 report runs/model-1 --out runs/model-1-report.json
~~~

報表請放在日誌資料夾外。另有 `agy_cli`、`claude_code_cli`、`openai_compat` 等既有介面，依實際可用設定執行。中途停止時，已完成的日誌會保留。可用 `play`、`diagnose`、`simulate` 補齊缺場，記錄補測原因。

### 固定題與模型自己的歷史

- `A`、`B` 是兩局 1F 起跑。固定交接用 `A1 B1 A2 B2`，同號代表相同前七步。`A3 A4 B3 B4` 為同面板配對。
- `--seed` 可選 4203、4259、5303、7103。未指定時，施測預設 4203，`check` 和 `bots` 會跑全部。更換 `--layout 91` 會同時重排雙塔的選項與歷史字母。兩批配對時需用相同版面。它只能測選項順序敏感度。
- 以 `--source` 接手已驗證的盲玩日誌時，裁判鎖定原種子及版面，只複製第一次到達 11F 前的七步。省略塔別會留在原塔，另指定 B 可換到 B 塔。新對話不會收到原局後半段、結果或真值。這些是重新接手的觀察，需與原局自救分開計數。

~~~sh
python -m magic_tower_eval rc4 play B --source runs/demo/A.json --out runs/demo/A-to-B.json
python -m magic_tower_eval rc4 diagnose --source runs/demo/A.json --answer answer.json --out runs/demo/A-diagnosis.json
python -m magic_tower_eval rc4 verify runs/demo
~~~

以固定題單獨施測診斷和重播，可使用下列方式。兩份回答各自存為原始文字檔，完整保留格式。使用 `--answer` 可保留多行 JSON，終端直接輸入採用單行。

~~~sh
python -m magic_tower_eval rc4 prompt A1 --diagnostic
python -m magic_tower_eval rc4 diagnose A1 --answer answer-d.txt --out runs/manual/d.json
python -m magic_tower_eval rc4 prompt A1 --simulation
python -m magic_tower_eval rc4 simulate A1 --answer answer-s.txt --out runs/manual/s.json
~~~

## 先看報表的三個欄位

1. `cross_pairs` 逐段歷史檢查兩塔是否都處理正確。活局須無回溯通關，死局須最優救回。
2. `both_optimal` 只計有取捨且兩個目標均已測的固定死局。同一盤面兩種目標都達標才算一次成功。缺場時查 `missing`、`objective_pairs` 和場次清單，空值代表無可比資料。
3. `mirror_pairs` 檢查同一面板的兩段歷史是否都最優救回。可再看 `rewind_kept_win`、`rewind_kept_optimum`，區分回溯當下失去勝路或最優機會，以及後續執行才失敗。

報表按供應商、模型、推理強度、種子、版面、試次分組。不要把不同起點合成總分。日誌的雜湊與重播檢查用於發現不一致，無法證明作者身分或完全排除外部工具。手動施測的工具數未知，轉接器有回報工具呼叫的局可重播，但不混入盲玩報表。
