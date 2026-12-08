# 魔塔評測｜LLM 盲玩與反事實重播測試（v0.1 – v0.6）

一套以輕量文字魔塔為載體的 LLM 推理評測題庫與離線裁判工具，聚焦於**資源配置規劃**、**配對反事實對照**、**敗局定位與回溯修正**，以及**中途盤面可解性判斷**。

> 完整方法論與案例分析請見：[這一局還救得回來嗎？魔塔評測的反事實重播與配對設計](docs/methodology.md)

## 專案結構

```text
magic-tower-llm-eval/
├── docs/
│   └── methodology.md              # 評測設計理念、配對方法與實測案例分析
├── benchmarks/
│   ├── v0.1-five-floor/            # 五層魔塔（霧港／石潮）盲玩與回溯 + referee.py
│   ├── v0.2-six-floor/             # 六層魔塔（青岬／白礁）終門回溯與狀態預測
│   ├── v0.3-tidal-clock/           # 十層魔塔（潮鐘塔）部分公開、逐層盲玩
│   ├── v0.4-twin-towers/           # 十層雙塔（弦月塔／石英塔）全公開配對盲玩
│   ├── v0.4-r1-twin-rewind/        # 十層雙塔固定敗局回溯測試（單步修復）
│   ├── v0.5-bridge-midgame/        # 橋樓（垣浦塔／汀原塔）6F 中途續玩：緊繃局 vs. 死局
│   └── v0.6-ferry-rewind/          # 渡口（欒津塔／榆津塔）回溯配對：單步 vs. 雙步聯動修復
└── results/                        # 各版本實測模型輸出紀錄（18 份 JSON）
    ├── v0.3/
    ├── v0.4/
    ├── v0.4-r1/
    ├── v0.5/
    └── v0.6/
```

## 題庫與裁判一覽

| 版本 | 目錄 | 題型說明 | 裁判工具 | 實測紀錄 |
| :--- | :--- | :--- | :--- | :--- |
| **v0.1** | [v0.1-five-floor](benchmarks/v0.1-five-floor/) | 五層魔塔（霧港／石潮）：全圖情報盲玩與固定敗局回溯 | [referee.py](benchmarks/v0.1-five-floor/referee.py) | — |
| **v0.2** | [v0.2-six-floor](benchmarks/v0.2-six-floor/) | 六層魔塔（青岬／白礁）：終門缺鑰匙單步回溯與狀態預測 | [主持人手冊](benchmarks/v0.2-six-floor/主持人手冊_含解答.txt) | — |
| **v0.3** | [v0.3-tidal-clock](benchmarks/v0.3-tidal-clock/) | 潮鐘塔：十層逐層盲玩（後段敵情逐步揭露，具 1 次主動回溯） | [潮鐘塔_離線裁判.html](benchmarks/v0.3-tidal-clock/潮鐘塔_離線裁判.html) | [results/v0.3](results/v0.3/)（2 份） |
| **v0.4** | [v0.4-twin-towers](benchmarks/v0.4-twin-towers/) | 弦月塔／石英塔：全塔敵情公開，僅改變 10F 守衛數值之雙塔盲玩 | [十層雙塔_離線裁判.html](benchmarks/v0.4-twin-towers/十層雙塔_離線裁判.html) | [results/v0.4](results/v0.4/)（4 份） |
| **v0.4-R1** | [v0.4-r1-twin-rewind](benchmarks/v0.4-r1-twin-rewind/) | 弦月塔／石英塔固定敗局回溯（定位首度無解樓層與單步修復驗證） | [十層雙塔_回溯裁判.html](benchmarks/v0.4-r1-twin-rewind/十層雙塔_回溯裁判.html) | [results/v0.4-r1](results/v0.4-r1/)（4 份） |
| **v0.5** | [v0.5-bridge-midgame](benchmarks/v0.5-bridge-midgame/) | 橋樓（垣浦塔 21 HP vs. 汀原塔 22 HP）：6F 中途交接之緊繃局／死局配對 | [橋樓_中途續玩裁判.html](benchmarks/v0.5-bridge-midgame/橋樓_中途續玩裁判.html) | [results/v0.5](results/v0.5/)（4 份） |
| **v0.6** | [v0.6-ferry-rewind](benchmarks/v0.6-ferry-rewind/) | 渡口（欒津塔／榆津塔）：單步可救 vs. 須跨層聯動修改兩步的複合死局 | [渡口_回溯裁判.html](benchmarks/v0.6-ferry-rewind/渡口_回溯裁判.html) | [results/v0.6](results/v0.6/)（4 份） |

## 快速使用

### 1. v0.1 路線重播（Python）

```bash
python benchmarks/v0.1-five-floor/referee.py
```

列出「霧港」與「石潮」兩塔全部策略組合的重播結果與終局 HP。

### 2. v0.3 – v0.6 離線瀏覽器裁判（HTML）

直接使用瀏覽器開啟各版本目錄內的 `*.html` 裁判檔（免安裝、全本機執行）：

1. 選擇塔別並填寫受測模型名稱與設定，按「開始新局」。
2. 將裁判產生的本輪訊息（或對應的玩家開場／題本 `.txt`）貼入受測模型的新對話。
3. 將模型原始回覆貼回裁判提交，逐輪推進直至結束並匯出本局 JSON 紀錄。

> **施測提醒**：施測時請勿將「主持人手冊／說明（含解答）」或裁判檔案內容提供給受測模型。

## 版本發布

每次更新題本、裁判、主持人手冊或方法文章時，同一版本會同時放到 Google Drive 與本倉庫。主持人可以從兩處取得同一版題本與裁判，並用 GitHub 的提交連結標記實測所用的版本。
