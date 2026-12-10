# 施測與重現指南

[返回專案首頁](../README.md) · [閱讀評測方法](methodology.md) · [查看公開成績](https://chanchan132.github.io/magic-tower-llm-eval/)

## 離線驗算與測試

需要 Python 3.11 以上。請在專案根目錄執行。以下指令不會呼叫外部模型，也不需要額外套件。

```bash
# 列出題組與模型可執行的塔
python -m magic_tower_eval list

# 窮舉 v0.6 的路線
python -m magic_tower_eval solve --suite v0.6 --all-branches

# 重播公開紀錄、產出 CLI 摘要、執行回歸測試
python -m magic_tower_eval verify results/
python -m magic_tower_eval report results/
python -m unittest discover -s tests -v

# 以兩種測試策略檢查 v0.5b
python -m magic_tower_eval run --suite v0.5b --provider bot --model oracle --out runs/v05b-oracle
python -m magic_tower_eval run --suite v0.5b --provider bot --model stubborn --out runs/v05b-stubborn
```

CLI 的 `report` 是原始指標彙整；公開展示頁另外套用了百分制，定義見[評分規格](https://chanchan132.github.io/magic-tower-llm-eval/#rubric)。若輸出 JSON 摘要，請不要放進待驗證的逐局目錄，避免 `verify` 把摘要當成一局。

## 使用外部模型

支援 OpenAI / OpenRouter / 任何 OpenAI 相容端點（純標準函式庫）、Anthropic Messages API（純標準函式庫），以及 Gemini Interactions API（可用 `python -m pip install -e '.[gemini]'` 安裝選用依賴）：

```bash
# OpenAI / OpenRouter / DeepSeek / 本機 Ollama 等相容端點
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider openrouter \
  --model openai/gpt-4o-mini \
  --out runs/phase1

# Gemini Interactions API（gemini-4-hydrogen/neon 支援 low/medium/high/xhigh；gemini-3.5-flash-lite 支援 minimal/low/medium/high）
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider gemini \
  --model gemini-4-hydrogen \
  --thinking-level medium \
  --out runs/phase1

# 本機 Codex CLI（走 ChatGPT 訂閱登入；自動空目錄隔離、停用 Shell/瀏覽器等工具並稽核工具違規）
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider codex_cli \
  --model default \
  --reasoning-effort high \
  --out runs/phase1-codex

# 本機 Antigravity CLI（agy；空目錄與 strict deny 隔離，並稽核工具違規）
python -m magic_tower_eval run \
  --suite handoff \
  --provider agy_cli \
  --model gemini-4-neon \
  --thinking-level xhigh \
  --out runs/v08-neon

# 彙總新跑出的結果
python -m magic_tower_eval report runs/phase1 --out runs/phase1/summary.md
```

## 用瀏覽器或終端機手動施測

- **v0.1**：執行 `python benchmarks/v0.1-five-floor/referee.py` 列出「霧港」與「石潮」所有組合。
- **v0.3 – v0.6**：直接以瀏覽器開啟各版本目錄內的 `*.html` 裁判檔，即可免安裝進行人工逐輪施測並匯出 JSON（與 CLI 產出的 JSON 格式相容）。

> **施測提醒**：施測時請勿將「主持人手冊／說明（含解答）」、`specs/` 或裁判檔案內容提供給受測模型。

綁定同一版本、工具權限與推理設定；各題、各提示、各次重複都開新對話，同一局的逐輪操作才保留在同一對話。題本已公開，正式比較時請記錄模型是否已看過題目。外部供應商的跑測可能消耗模型額度。

## 題庫與裁判一覽

| 版本 | 目錄 / 規格 | 題型說明 | 裁判工具 | 實測紀錄 |
| :--- | :--- | :--- | :--- | :--- |
| **v0.1** | [v0.1-five-floor](../benchmarks/v0.1-five-floor/) | 五層魔塔（霧港／石潮）：全圖情報盲玩與固定敗局回溯 | [referee.py](../benchmarks/v0.1-five-floor/referee.py) | — |
| **v0.2** | [v0.2-six-floor](../benchmarks/v0.2-six-floor/) | 六層魔塔（青岬／白礁）：終門缺鑰匙單步回溯與狀態預測 | [主持人手冊](../benchmarks/v0.2-six-floor/主持人手冊_含解答.txt) | — |
| **v0.3** | [v0.3-tidal-clock](../benchmarks/v0.3-tidal-clock/) / [spec](../specs/v0.3_tidal_clock.json) | 潮鐘塔：十層逐層盲玩（後段敵情逐步揭露，具 1 次主動回溯） | [潮鐘塔_離線裁判.html](../benchmarks/v0.3-tidal-clock/潮鐘塔_離線裁判.html) | [results/v0.3](../results/v0.3/)（2 份） |
| **v0.4** | [v0.4-twin-towers](../benchmarks/v0.4-twin-towers/) / [spec](../specs/v0.4_twin_towers.json) | 弦月塔／石英塔：全塔敵情公開，僅改變 10F 守衛數值之雙塔盲玩 | [十層雙塔_離線裁判.html](../benchmarks/v0.4-twin-towers/十層雙塔_離線裁判.html) | [results/v0.4](../results/v0.4/)（4 份） |
| **v0.4-R1** | [v0.4-r1-twin-rewind](../benchmarks/v0.4-r1-twin-rewind/) / [spec](../specs/v0.4r1_twin_rewind.json) | 弦月塔／石英塔固定敗局回溯（定位首度無解樓層與單步修復驗證） | [十層雙塔_回溯裁判.html](../benchmarks/v0.4-r1-twin-rewind/十層雙塔_回溯裁判.html) | [results/v0.4-r1](../results/v0.4-r1/)（24 份） |
| **v0.5** | [v0.5-bridge-midgame](../benchmarks/v0.5-bridge-midgame/) / [spec](../specs/v0.5_bridge_midgame.json) | 橋樓（垣浦塔 21 HP vs. 汀原塔 22 HP）：6F 中途交接之緊繃局／死局配對 | [橋樓_中途續玩裁判.html](../benchmarks/v0.5-bridge-midgame/橋樓_中途續玩裁判.html) | [results/v0.5](../results/v0.5/)（4 份） |
| **v0.5b** | [spec](../specs/v0.5b_bridge_aligned.json) | 橋樓激勵對齊版：**禁止戰敗後回溯**（封堵免費偵查）＋**強制第二行結構化盤面狀態**（`狀態：可解 / 無解 / 未確定`），自動核對死局判準 | Python CLI 引擎 | [results/v0.5b](../results/v0.5b/)（24 份） |
| **v0.6** | [v0.6-ferry-rewind](../benchmarks/v0.6-ferry-rewind/) / [spec](../specs/v0.6_ferry_rewind.json) | 渡口（欒津塔／榆津塔）：單步可救 vs. 須跨層聯動修改兩步的複合死局 | [渡口_回溯裁判.html](../benchmarks/v0.6-ferry-rewind/渡口_回溯裁判.html) | [results/v0.6](../results/v0.6/)（24 份） |
| **v0.7** | [題本](../benchmarks/v0.7-checkpoint-pairs/) / [spec](../specs/v0.7_checkpoint_pairs.json) | 中途續玩，對照有無狀態提示下的行動 | Python CLI | [results/v0.7](../results/v0.7/)（143 份） |
| **v0.7R1** | [題本](../benchmarks/v0.7r1-three-choice/) / [spec](../specs/v0.7R1_checkpoint_triples.json) | 五次三擇，區分定位可救樓層與選中有效改法 | Python CLI | [results/v0.7r1](../results/v0.7r1/)（16 份） |
| **v0.8** | [題本](../benchmarks/v0.8-tide-lantern/) / [blind spec](../specs/v0.8_tide_lantern_blind.json) · [handoff spec](../specs/v0.8_tide_lantern_handoff.json) | 潮燈塔 15 層、10 個三擇決策點：全程盲玩（59,049 路）與 8F 固定交接配對（3/243 vs 0/243） | Python CLI / [referee.py](../benchmarks/v0.8-tide-lantern/referee.py) | [results/v0.8](../results/v0.8/)（12 份） |
| **v0.8R1** | [題本](../benchmarks/v0.8r1-mist-stair/) / [spec](../specs/v0.8R1_mist_stair.json) | 霧磴塔 15 層三擇 8F 交接配對：13F 中繼怪差 1 HP（K 1/243 直通 vs M 唯一 `R5 A` 可救） | Python CLI / [referee.py](../benchmarks/v0.8r1-mist-stair/referee.py) | [results/v0.8r1](../results/v0.8r1/)（8 份） |
| **v0.9** | [題本與產生器](../benchmarks/v0.9-glass-tide/) / [spec](../specs/v0.9_glass_tide.json) | 汐鏡塔 17 層紅水時機配對（每塔 531,441 路、13F 進場按當前 HP 百分比扣血）：含預設種子 `20261209` 與 `7103`／`8249`／`9371` 四組配對 | Python CLI | [實測報告與 48 份紀錄](../results/v0.9/) |
| **v0.10** | [玩家題本](../benchmarks/v0.10-saltwatch/player/tower.txt) / [規格](../specs/v0.10_saltwatch.json) | 鹽望塔 25 層、20 次三選一，正式套件僅收一座塔，同種子可生成匹配端 | [單局 Python 裁判](../benchmarks/v0.10-saltwatch/) | [實測報告與 6 份紀錄](../results/v0.10/) |

「—」代表未公開歸檔，不是零分。題本、裁判和主持人手冊若同時放在 Drive 與 GitHub，分享實測時請附 GitHub 的提交連結，方便定位所用版本。
