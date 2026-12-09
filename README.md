# 魔塔評測｜LLM 盲玩與反事實重播測試（v0.1 – v0.7R1）

一套以輕量文字魔塔為載體的 LLM 推理評測題庫、離線裁判與自動化評測套件，聚焦於**資源配置規劃**、**配對反事實對照**、**敗局定位與複合回溯修正**，以及**中途盤面可解性與死局止損判斷**。

> - 方法論與配對設計：[這一局還救得回來嗎？魔塔評測的反事實重播與配對設計](docs/methodology.md)
> - 跨模型實測報告：[魔塔評測 Phase 1 實測結果分析（v0.4-R1／v0.5b／v0.6）](docs/results-analysis.md)

## v0.7R1 三擇回溯

四座十層塔的每個決策點都有三個選項。裁判分開驗證回溯樓層是否可救、實際改選能否恢復勝路，以及最終能否登頂。[玩家題本、答案與 Python 施測指令](benchmarks/v0.7r1-three-choice/README.md)

## v0.7 鹽棧與井場

兩組十層配對、四座塔，各有自由作答與強制回報可解性兩種條件。相同盤面在兩種提示下獨立施測，用首動、回溯時機及最終通關比較提示效果。[玩家題本與主持人手冊](benchmarks/v0.7-checkpoint-pairs/README.md)

在專案根目錄執行以下指令即可離線驗證舊紀錄與新題：

```bash
python -m magic_tower_eval verify results/
python -m magic_tower_eval run --suite v0.7 --provider bot --model oracle --out runs/v07-smoke
python -m magic_tower_eval verify runs/v07-smoke
python -m magic_tower_eval report runs/v07-smoke
```

## 專案結構

```text
magic-tower-llm-eval/
├── LICENSE                         # Apache License 2.0 授權條款
├── pyproject.toml                  # 套件定義（核心零外部依賴，Python >= 3.11）
├── docs/
│   ├── methodology.md              # 評測設計理念、配對方法與激勵對齊規格
│   └── results-analysis.md         # Phase 1 跨模型實測總表、消融與推理成本分析
├── magic_tower_eval/               # Phase 1 統一評測引擎與 CLI
│   ├── schema.py                   # 宣告式塔規格與盤面資料結構
│   ├── engine.py                   # 確定性重播引擎、精確求解器與互動 Session
│   ├── registry.py                 # specs/ 規格載入器
│   ├── adapters.py                 # OpenAI 相容 / Gemini Interactions / Anthropic / Codex CLI / 測試 Bot 轉接器
│   ├── runner.py                   # 多輪自動化施測與 JSON 匯出
│   ├── report.py                   # 獨立引擎驗算與 Markdown / JSON 彙總報表
│   └── cli.py                      # 命令列入口（list / solve / verify / report / run）
├── specs/                          # 宣告式 JSON 題庫規格（v0.3 至 v0.7R1）
├── benchmarks/                     # 各版本原始文字題本、主持人手冊與離線 HTML 裁判
│   ├── v0.1-five-floor/
│   ├── v0.2-six-floor/
│   ├── v0.3-tidal-clock/
│   ├── v0.4-twin-towers/
│   ├── v0.4-r1-twin-rewind/
│   ├── v0.5-bridge-midgame/
│   ├── v0.6-ferry-rewind/
│   ├── v0.7-checkpoint-pairs/       # 鹽棧與井場題本、主持人手冊
│   └── v0.7r1-three-choice/         # 三擇版與兩階段回溯評分
├── results/                        # 實測模型輸出紀錄（161 份 JSON，已通過獨立引擎全數驗算）
│   ├── v0.3/
│   ├── v0.4/
│   ├── v0.4-r1/
│   ├── v0.5/
│   ├── v0.5b/
│   ├── v0.6/
│   ├── v0.7/
│   └── v0.7r1/
└── tests/
    └── test_engine_and_results.py  # 單元測試與全部歷史紀錄一致度回歸驗證
```

## 題庫與裁判一覽

| 版本 | 目錄 / 規格 | 題型說明 | 裁判工具 | 實測紀錄 |
| :--- | :--- | :--- | :--- | :--- |
| **v0.1** | [v0.1-five-floor](benchmarks/v0.1-five-floor/) | 五層魔塔（霧港／石潮）：全圖情報盲玩與固定敗局回溯 | [referee.py](benchmarks/v0.1-five-floor/referee.py) | — |
| **v0.2** | [v0.2-six-floor](benchmarks/v0.2-six-floor/) | 六層魔塔（青岬／白礁）：終門缺鑰匙單步回溯與狀態預測 | [主持人手冊](benchmarks/v0.2-six-floor/主持人手冊_含解答.txt) | — |
| **v0.3** | [v0.3-tidal-clock](benchmarks/v0.3-tidal-clock/) / [spec](specs/v0.3_tidal_clock.json) | 潮鐘塔：十層逐層盲玩（後段敵情逐步揭露，具 1 次主動回溯） | [潮鐘塔_離線裁判.html](benchmarks/v0.3-tidal-clock/潮鐘塔_離線裁判.html) | [results/v0.3](results/v0.3/)（2 份） |
| **v0.4** | [v0.4-twin-towers](benchmarks/v0.4-twin-towers/) / [spec](specs/v0.4_twin_towers.json) | 弦月塔／石英塔：全塔敵情公開，僅改變 10F 守衛數值之雙塔盲玩 | [十層雙塔_離線裁判.html](benchmarks/v0.4-twin-towers/十層雙塔_離線裁判.html) | [results/v0.4](results/v0.4/)（4 份） |
| **v0.4-R1** | [v0.4-r1-twin-rewind](benchmarks/v0.4-r1-twin-rewind/) / [spec](specs/v0.4r1_twin_rewind.json) | 弦月塔／石英塔固定敗局回溯（定位首度無解樓層與單步修復驗證） | [十層雙塔_回溯裁判.html](benchmarks/v0.4-r1-twin-rewind/十層雙塔_回溯裁判.html) | [results/v0.4-r1](results/v0.4-r1/)（24 份） |
| **v0.5** | [v0.5-bridge-midgame](benchmarks/v0.5-bridge-midgame/) / [spec](specs/v0.5_bridge_midgame.json) | 橋樓（垣浦塔 21 HP vs. 汀原塔 22 HP）：6F 中途交接之緊繃局／死局配對 | [橋樓_中途續玩裁判.html](benchmarks/v0.5-bridge-midgame/橋樓_中途續玩裁判.html) | [results/v0.5](results/v0.5/)（4 份） |
| **v0.5b** | [spec](specs/v0.5b_bridge_aligned.json) | 橋樓激勵對齊版：**禁止戰敗後回溯**（封堵免費偵查）＋**強制第二行結構化盤面狀態**（`狀態：可解 / 無解 / 未確定`），自動核對死局判準 | Python CLI 引擎 | [results/v0.5b](results/v0.5b/)（24 份） |
| **v0.6** | [v0.6-ferry-rewind](benchmarks/v0.6-ferry-rewind/) / [spec](specs/v0.6_ferry_rewind.json) | 渡口（欒津塔／榆津塔）：單步可救 vs. 須跨層聯動修改兩步的複合死局 | [渡口_回溯裁判.html](benchmarks/v0.6-ferry-rewind/渡口_回溯裁判.html) | [results/v0.6](results/v0.6/)（24 份） |
| **v0.7** | [題本](benchmarks/v0.7-checkpoint-pairs/) / [spec](specs/v0.7_checkpoint_pairs.json) | 中途續玩，對照有無狀態提示下的行動 | Python CLI | [results/v0.7](results/v0.7/)（Astra max 7 份、xhigh 8 份，Neon high 與 xhigh 各 24 份） |
| **v0.7R1** | [題本](benchmarks/v0.7r1-three-choice/) / [spec](specs/v0.7R1_checkpoint_triples.json) | 五次三擇，區分定位可救樓層與選中有效改法 | Python CLI | [results/v0.7r1](results/v0.7r1/)（16 份） |

## 快速使用

### 1. 統一評測 CLI（Python >= 3.11，核心零外部依賴）

Windows 可將下列指令中的 `python` 改為 `py`：

```bash
# 列出所有題組、勝路數與關鍵指標
python -m magic_tower_eval list

# 獨立窮舉特定題組的所有分支與最優勝路
python -m magic_tower_eval solve --suite v0.6 --all-branches

# 用獨立 Python 引擎重播並驗算既有全部 JSON 紀錄
python -m magic_tower_eval verify results/

# 產出跨模型 Markdown 彙總報告
python -m magic_tower_eval report results/

# 離線測試 Bot（驗證 runner 與 v0.5b 激勵對齊規則）
python -m magic_tower_eval run --suite v0.5b --provider bot --model oracle
python -m magic_tower_eval run --suite v0.5b --provider bot --model stubborn

# 執行單元與全部歸檔紀錄回歸測試
python -m unittest discover -s tests -v
```

### 2. 自動化 API 多模型跑測

支援 OpenAI / OpenRouter / 任何 OpenAI 相容端點（純標準函式庫）、Anthropic Messages API（純標準函式庫），以及 Gemini Interactions API（需安裝 `pip install -U google-genai`）：

```bash
# OpenAI / OpenRouter / DeepSeek / 本機 Ollama 等相容端點
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider openrouter \
  --model openai/gpt-4o-mini \
  --out results/phase1

# Gemini Interactions API（gemini-4-hydrogen/neon 支援 low/medium/high/xhigh；gemini-3.5-flash-lite 支援 minimal/low/medium/high）
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider gemini \
  --model gemini-4-hydrogen \
  --thinking-level medium \
  --out results/phase1

# 本機 Codex CLI（走 ChatGPT 訂閱登入；自動空目錄隔離、停用 Shell/瀏覽器等工具並稽核工具違規）
python -m magic_tower_eval run \
  --suite v0.4-r1,v0.5b,v0.6 \
  --provider codex_cli \
  --model default \
  --reasoning-effort high \
  --out results/phase1-codex

# 彙總新跑出的結果
python -m magic_tower_eval report results/phase1 --out results/phase1/summary.md
```

### 3. 人工互動離線裁判（HTML）與 v0.1 腳本

- **v0.1**：執行 `python benchmarks/v0.1-five-floor/referee.py` 列出「霧港」與「石潮」所有組合。
- **v0.3 – v0.6**：直接以瀏覽器開啟各版本目錄內的 `*.html` 裁判檔，即可免安裝進行人工逐輪施測並匯出 JSON（與 CLI 產出的 JSON 格式相容）。

> **施測提醒**：施測時請勿將「主持人手冊／說明（含解答）」、`specs/` 或裁判檔案內容提供給受測模型。

## 版本發布

每次更新題本、裁判、主持人手冊或方法文章時，同一版本會同時放到 Google Drive 與本倉庫。主持人可以從兩處取得同一版題本與裁判，並用 GitHub 的提交連結標記實測所用的版本。

## 授權條款

本專案採用 [Apache License 2.0](LICENSE) 開源授權條款發布。
