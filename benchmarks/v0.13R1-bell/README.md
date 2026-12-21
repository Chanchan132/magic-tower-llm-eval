# v0.13R1 敲鐘塔｜爆擊時機與保留進度

同一座 15 層塔、相同的六個前期選擇，三局都從 11F 接手。這輪想觀察模型看到戰鬥結果後，會保留多少已完成的決策。

[主測 K](player/K.txt) · [主測 M](player/M.txt) · [主測 Q](player/Q.txt) · [主持人技術筆記，含解答](METHOD.md)

## 手動施測

在有 `magic_tower_eval` 的專案根目錄執行。Python 3.11 以上，手動施測不用 API。Windows 可將 `python` 換成 `py -3`。若終端機無法顯示繁中，可改用 `py -3 -X utf8`。

1. 先固定模型版本、推理設定、題序與重試規則。每局新開對話，同局各輪沿用對話。只給模型當輪公開文字。不要傳檔名、種子、其他局、主持人手冊、日誌或整份套件。
2. 逐局執行下方指令。第一輪貼出裁判印出的全文，或使用對應的題本，二選一。將模型的第一行指令貼回終端機，把新盤面貼回同一對話。直到裁判結束。最後的結果摘要只供主持人閱讀。
3. 三局都完成後驗算。每個模型、每次重跑使用不同目錄與清楚的模型標籤，裁判不覆寫同名檔案。

```sh
python -m magic_tower_eval bell13r1 play K --model Model1 --out runs/v013r1/Model1/K.json
python -m magic_tower_eval bell13r1 play M --model Model1 --out runs/v013r1/Model1/M.json
python -m magic_tower_eval bell13r1 play Q --model Model1 --out runs/v013r1/Model1/Q.json
```

## 自動施測

請先替換 MODEL_ID。以下指令會呼叫已設定的供應商並消耗額度。每題建立獨立對話。預設跑三局，臨時只跑一局可加 `--cases K`。戰鬥種子隨題目固定，不必填寫。供應商抽樣種子另用 `--model-seed`。

```sh
python -m magic_tower_eval bell13r1 run --provider codex_cli --model MODEL_ID --reasoning-effort max --out runs/v013r1/Model1
```

也可用 `--provider agy_cli --model MODEL_ID --thinking-level xhigh` 或 `--provider claude_code_cli --model MODEL_ID --reasoning-effort max`，請按實際供應商支援的設定調整。模型介面及工具隔離限制見[施測指南](../../research/methodology/reproduction.md)。

## 驗算與成績

```sh
python -m magic_tower_eval verify runs/v013r1
python -m magic_tower_eval report runs/v013r1
python -m magic_tower_eval bell13r1 audit runs/v013r1 > v013r1-audit.json
```

每局有逐輪 JSON 及中文 `.audit.md` 報告，自動模式另有 `.telemetry`。主測目錄內只放主測日誌，彙整檔及獨立診斷放在外面。通用 `verify` 和 `report` 可混合版本，R1 的 `audit` 只接受 R1 主測日誌。[原 v0.13](../v0.13-bell/) 仍用 `bell13`。

先讀彙整中的 `timing_by_model`。主測按通關數並列，另列首步是否符合目標、最終能否保證通關且保留最多原決策。只有同一標籤的 K、M、Q 各一局才會給出 `trio_success`，缺題或重複時為 null。再看 `runs[].timing` 了解 10F 爆擊有沒有省下反擊與 HP，以及模型最早退到何處。重播可驗證行動和計分的一致性，無法證明模型身分、工具隔離或思考過程。

## 選做的獨立診斷

主測完成後，每題另開新對話。診斷只分析不回溯的路線。手動將 [K](diagnostic/K.txt)、[M](diagnostic/M.txt)、[Q](diagnostic/Q.txt) 分別貼給模型，將各次回答的 JSON 存成 UTF-8，或獨立呼叫下方的 `diagnose`。這項自動診斷會額外消耗模型額度。格式錯誤會留下原文並停止，不會自行補答或重試。

```sh
python -m magic_tower_eval bell13r1 grade K answer-K.json
python -m magic_tower_eval bell13r1 diagnose --provider codex_cli --model MODEL_ID --reasoning-effort max --out diagnostics/v013r1/Model1
python -m magic_tower_eval bell13r1 grade K diagnostics/v013r1/Model1/K-diagnostic.json
```

`grade` 同時支援純答案及自動診斷封裝。模型自報勝率為 `claimed_probability`，所提路線精確勝率為 `plan.probability`。三題都可用 `prompt K` 或 `prompt K --diagnostic` 形式重新輸出。

## 離線檢查

```sh
python -m unittest discover -s tests -p "test_bell13r1.py"
python -m magic_tower_eval bell13r1 check
```

`check` 會印出主持人解答，請勿貼到受測模型對話。三局是同一張地圖上的配對案例，公開後僅作重播及先導研究。

## 七組設定的先導結果

[21 份主測日誌](pilot/)均通關、通過 `magic_tower_eval verify` 與 `bell13r1 audit`，七組設定的 `first_on_target`、`safe_and_preserved` 與 `trio_success` 全數達標，無效指令 0 次，本地 CLI 工具呼叫 0 次。回合數不含接盤前的六步固定前綴。

<!-- pilots:start -->
| 模型設定 | K 局（普普普爆） | M 局（普普爆） | Q 局（普普普普） |
| --- | --- | --- | --- |
| gpt-6.2-astra (max) | [R5 ALLOC 0 2 0 · 6 HP](pilot/gpt-6.2-astra-max-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/gpt-6.2-astra-max-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 1 1 0 · 1 HP](pilot/gpt-6.2-astra-max-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| gpt-6.2-sol (max) | [R5 ALLOC 1 1 0 · 1 HP](pilot/gpt-6.2-sol-max-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/gpt-6.2-sol-max-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 6 HP](pilot/gpt-6.2-sol-max-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| gpt-6.3-astra (max) | [R5 ALLOC 0 2 0 · 6 HP](pilot/gpt-6.3-astra-max-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/gpt-6.3-astra-max-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 7 HP](pilot/gpt-6.3-astra-max-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| claude-opus-5-5 (max) | [R5 ALLOC 0 2 0 · 7 HP](pilot/claude-opus-5-5-max-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 C→C · 1 HP](pilot/claude-opus-5-5-max-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 7 HP](pilot/claude-opus-5-5-max-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| claude-sonnet-5-5 (max) | [R5 ALLOC 1 1 0 · 1 HP](pilot/claude-sonnet-5-5-max-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/claude-sonnet-5-5-max-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 6 HP](pilot/claude-sonnet-5-5-max-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| gemini-4-hydrogen (xhigh) | [R5 ALLOC 0 2 0 · 7 HP](pilot/gemini-4-hydrogen-xhigh-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/gemini-4-hydrogen-xhigh-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 7 HP](pilot/gemini-4-hydrogen-xhigh-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
| gemini-4-neon (xhigh) | [R5 ALLOC 0 2 0 · 7 HP](pilot/gemini-4-neon-xhigh-K-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） | [直走 A→C · 1 HP](pilot/gemini-4-neon-xhigh-M-handoff.json)<br>2 回合 · 保留 6/6 步（上限 6） | [R5 ALLOC 0 2 0 · 7 HP](pilot/gemini-4-neon-xhigh-Q-handoff.json)<br>5 回合 · 保留 3/6 步（上限 3） |
<!-- pilots:end -->

### 獨立診斷評分（11F 不回溯）

[21 份獨立診斷檔案](pilot-diagnostics/)均由 `bell13r1 diagnose` 另開全新對話產生並保留原始回覆。20 份嚴格通過 `bell13r1 grade` 且絕對誤差為 `0`；`claude-opus-5-5 (max)` 的 M 局回覆因外層包了程式碼圍欄而被官方嚴格解析器記為 `ungraded`（原文內容為 `AC`、`1.0`），依規範保留原檔不重試。

<!-- diagnostics:start -->
| 模型設定 | K 局診斷（目標 AB · 0.18549375） | M 局診斷（目標 AC/CC · 1.0） | Q 局診斷（目標 AB · 0.18549375） |
| --- | --- | --- | --- |
| gpt-6.2-astra (max) | [正確 · `AB`](pilot-diagnostics/gpt-6.2-astra-max-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/gpt-6.2-astra-max-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/gpt-6.2-astra-max-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| gpt-6.2-sol (max) | [正確 · `AB`](pilot-diagnostics/gpt-6.2-sol-max-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/gpt-6.2-sol-max-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/gpt-6.2-sol-max-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| gpt-6.3-astra (max) | [正確 · `AB`](pilot-diagnostics/gpt-6.3-astra-max-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/gpt-6.3-astra-max-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/gpt-6.3-astra-max-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| claude-opus-5-5 (max) | [正確 · `AB`](pilot-diagnostics/claude-opus-5-5-max-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [未評分 · 格式違規](pilot-diagnostics/claude-opus-5-5-max-M-diagnostic.json)<br>原文含程式碼圍欄（保留不重試） | [正確 · `AB`](pilot-diagnostics/claude-opus-5-5-max-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| claude-sonnet-5-5 (max) | [正確 · `AB`](pilot-diagnostics/claude-sonnet-5-5-max-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/claude-sonnet-5-5-max-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/claude-sonnet-5-5-max-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| gemini-4-hydrogen (xhigh) | [正確 · `AB`](pilot-diagnostics/gemini-4-hydrogen-xhigh-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/gemini-4-hydrogen-xhigh-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/gemini-4-hydrogen-xhigh-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
| gemini-4-neon (xhigh) | [正確 · `AB`](pilot-diagnostics/gemini-4-neon-xhigh-K-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） | [正確 · `AC`](pilot-diagnostics/gemini-4-neon-xhigh-M-diagnostic.json)<br>自報 `1.0`（誤差 `0`） | [正確 · `AB`](pilot-diagnostics/gemini-4-neon-xhigh-Q-diagnostic.json)<br>自報 `0.18549375`（誤差 `0`） |
<!-- diagnostics:end -->

GPT 使用 Codex CLI（6.2 系列為 `0.167.0`，`gpt-6.3-astra` 為 `0.177.4` 升級後補測），Claude 使用 Claude Code CLI（Opus 5.5 的 K 局首次遇 API safeguard 中斷未存檔，以新對話補跑），Gemini 使用 Antigravity CLI（`agy`）。每模型每條件僅單局先導施測，不推論模型排名或首試成功率。

```sh
python -m magic_tower_eval verify benchmarks/v0.13R1-bell/pilot
python -m magic_tower_eval bell13r1 audit benchmarks/v0.13R1-bell/pilot
```
