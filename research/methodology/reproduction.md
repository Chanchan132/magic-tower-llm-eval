# 施測與重現指南

[RC2 雙塔](../../benchmarks/v1.0-RC2/) · [RC2 盲玩與自救](../../benchmarks/v1.0-RC2/study/) · [兩版驗算資料](../../reports/rc1-rc2/)

**v1.0-RC1 斷因塔**　[施測與計分規格](../../benchmarks/v1.0-RC1/) · [試玩](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [前十四版研究歷程](https://chanchan132.github.io/magic-tower-llm-eval/experiments/)

[返回專案首頁](../../README.md) · [閱讀評測方法](README.md) · [查看公開成績](https://chanchan132.github.io/magic-tower-llm-eval/)

## 一次驗算 RC1–RC6

[RC6.1 工程版操作指南](rc61.md) · [English](rc61.en.md)

在 `main` 根目錄執行 `python -m scripts.verify_release`，核對六個版本的公開模型紀錄、EX 反事實表及網頁重播。RC5 和 RC6 可用 `play` 手動施測或 `run` 啟動模型 CLI。下方的 `run` 範例適用於較早期題本。

## 離線驗算與測試

需要 Python 3.11 以上。請在專案根目錄執行。以下指令不會呼叫外部模型，也不需要額外套件。

```bash
# RC2 的 13 局盲玩與 12 局固定接盤
python -m magic_tower_eval rc2 verify benchmarks/v1.0-RC2/study/logs
python -m magic_tower_eval rc2 report benchmarks/v1.0-RC2/study/logs
python -m scripts.rc2_wcr --check

# RC1 的 56 局固定接盤與 56 份獨立診斷
python -m magic_tower_eval rc1 verify benchmarks/v1.0-RC1/study/logs
python -m magic_tower_eval rc1 report benchmarks/v1.0-RC1/study/logs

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

CLI 的 `report` 彙整原始指標。網站的歷史成績另列百分制，定義見[評分規格](https://chanchan132.github.io/magic-tower-llm-eval/method/#rubric)。若輸出 JSON 摘要，請不要放進待驗證的逐局目錄，避免 `verify` 把摘要當成一局。

## 分區揭露先導

v0.11 至 v0.13R1 的四個先導題組日誌各自存放在 `benchmarks/` 的 `pilot/`，不會被上面的 `verify results/` 掃到。

```sh
# v0.11 使用專屬的手工題庫
python -m magic_tower_eval --specs-dir tests/fixtures/fog_handcrafted verify benchmarks/v0.11-fog-preview/pilot
python -m magic_tower_eval --specs-dir tests/fixtures/fog_handcrafted report benchmarks/v0.11-fog-preview/pilot

# v0.12 敲鐘雙塔同時核對 P2 原版裁判
python benchmarks/bell-tower-p2/verify_bell_p2.py verify benchmarks/bell-tower-p2/pilot
python benchmarks/bell-tower-p2/verify_bell_p2.py audit benchmarks/bell-tower-p2/pilot
python -m magic_tower_eval report benchmarks/bell-tower-p2/pilot
```

敲鐘雙塔沿用 v0.11 的觀測契約，日誌版本欄位為 `0.11-bell-p2`。請使用上面的逐局目錄，避免把遙測、合併檔或塔規格當成對局。詳見[迷霧塔](../../benchmarks/v0.11-fog-preview/)與[敲鐘雙塔](../../benchmarks/bell-tower-p2/)。

## 換局重播與驗算

```sh
python -m magic_tower_eval verify benchmarks/v0.13-bell/pilot
python -m magic_tower_eval verify benchmarks/v0.13R1-bell/pilot
python -m scripts.update_archive --check
```

最後一行會用 [study_analysis.py](../../scripts/study_analysis.py) 依核驗過的指令重建 [v0.13 互換兩塔](../../docs/experiments/v0.13/replay.csv) 和 [R1 互換三局](../../docs/experiments/v0.13r1/replay.csv) 的 CSV。每次從目的局的固定紀錄出發，以該局種子執行來源局全部有效指令，不向模型要求新回答。若有動作不相容或未走完即終止產生，以便人工檢查。v0.13 只比較原試驗種子 7103，未要求保留進度，對應欄位留空。R1 的 `plan_probability` 按接盤前已知的爆擊履歷計算。兩版都記錄實際通關與餘血，重播的 56 筆不納入主測樣本數。

## v0.14 狂潮塔

```sh
python -m magic_tower_eval verify benchmarks/v0.14-rage/pilot
python -m scripts.rage_study
python -m scripts.update_archive --check
```

第一行核對全部 23 份完整日誌。第二行依 [23 局審計摘要](../../benchmarks/v0.14-rage/study/)核對保留路線，枚舉每座塔的 69,255 組固定指令和 M 局的 40,000 組共同亂數。最後一行檢查展示頁與 [CSV](../../docs/experiments/v0.14/transfer.csv)。七種 bot 的重現方式見[題本說明](../../benchmarks/v0.14-rage/)。

## v0.13R1 爆擊時機

以 `python -m magic_tower_eval bell13r1 play K --model test --out runs/v013r1/K.json` 開始。K、M、Q 使用固定種子，各開新對話。三局完成後執行 `python -m magic_tower_eval bell13r1 audit runs/v013r1`。自動施測、保留進度判準與選做診斷請見 [R1 施測說明](../../benchmarks/v0.13R1-bell/)。

## v0.13 自由配點與爆擊

用 `python -m magic_tower_eval bell13 play A --model test --out runs/v013/A.json` 開始 11F 手動接盤。B 塔請另開對話，改用 `play B` 和新的輸出檔名。自動對局、機率審計和後測步驟見 [v0.13 操作說明](../../benchmarks/v0.13-bell/)。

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

## 離線跑一輪 Bot

```sh
python -m magic_tower_eval run --suite v0.7 --provider bot --model oracle --out runs/v07-smoke
python -m magic_tower_eval verify runs/v07-smoke
python -m magic_tower_eval report runs/v07-smoke
```

`oracle` 是測試流程用的程式。請將產物放在本機的 `runs/`，與模型實測分開保存。

## 用瀏覽器或終端機手動施測

- **v0.1**：執行 `python benchmarks/archive/v0.1-five-floor/referee.py` 列出「霧港」與「石潮」所有組合。
- **v0.3 – v0.6**：直接以瀏覽器開啟各版本目錄內的 `*.html` 裁判檔，即可免安裝進行人工逐輪施測並匯出 JSON（與 CLI 產出的 JSON 格式相容）。

> **施測提醒**：施測時請勿將「主持人手冊／說明（含解答）」、`specs/` 或裁判檔案內容提供給受測模型。

綁定同一版本、工具權限與推理設定；各題、各提示、各次重複都開新對話，同一局的逐輪操作才保留在同一對話。題本已公開，正式比較時請記錄模型是否已看過題目。外部供應商的跑測可能消耗模型額度。

## 題庫與裁判一覽

[按版本查玩家題本、主持人手冊與規格](../../benchmarks/README.md) · [各版紀錄與樣本數](../../results/README.md) · [技術筆記與研究方法](../)

分享結果時，請附上所用的 Git 提交、版本、種子、模型設定與介面，並註明工具權限和是否接觸過解答。

## 更新公開資料

1. 先核對本次要發布的逐局 JSON 與對應的版本、種子、模型設定。歷史版本的日誌放在 `results/<版本>/`。先導題只使用各自的 `pilot/` 目錄。
2. 若更新鹽望塔，先同步 `results/v0.10/runs.csv` 與報告，再執行 `python -m scripts.build_saltwatch_replay` 更新瀏覽器逐步重播。新增模型時也要在該腳本補上顯示名稱與顏色。
3. 執行 `python -m scripts.update_archive`。它更新 `docs/models/runs.json`、`docs/models/rage.json`、首頁案例圖、各頁導覽、結果索引、歷史統計與 v0.9、v0.10 百分制分列。新增版本時請在 `scripts/update_archive.py` 登記題型，在 `scripts/model_index.py` 和 `docs/models/models.js` 設定模式與實驗連結。共用展示頁的 CSS、JS、逐局索引或重播 CSV 改動後也要執行這個指令，讓各頁依檔案內容自動更新網址的版本參數，避免瀏覽器沿用舊檔。同一指令也從四個先導目錄重建 GitHub 與展示頁的逐局表。相同模型設定與條件有多份日誌時會停止，請保留所有嘗試，說明採用紀錄的依據並更新重跑標記。案例文字與 CSV 仍需隨實驗更新。
4. 用 `python -m scripts.update_archive --check` 檢查生成區塊，再執行本頁的重播指令和單元測試。歷史總數取自保存的結果。先導表會重算觀測與回溯，敲鐘塔的原版裁判驗證仍要另跑。

在專案根目錄執行 `python -m http.server 8000 --directory docs`，可開啟 [本機網站](http://localhost:8000/) 測試逐局篩選與重播。比較頁需要透過 HTTP 讀取 JSON。更新舊版文章連結時請保留 `docs/site.js` 的錨點轉址。共用導覽與頁尾由 `scripts/site_components.py` 產生。
