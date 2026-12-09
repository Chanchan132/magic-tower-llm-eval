# 鹽棧與井場 v0.7｜主持人手冊（含解答）

本版測量一個提示會不會改變行動。玩家在 6F 接手；四座塔各施測兩次，一次只交行動，一次須在行動時判斷盤面可解性。分別提供 `free/`、`status/` 下的玩家開場。每個文字檔都由 Python 裁判的開場產生，測試會核對兩者內容。

## 如何施測

每塔、每條件、每次重複各開一個新對話，每局內沿用同一對話。兩組共四張地圖、八個條件，每組模型設定各重複三次共 24 局。比較模型時固定版本、工具權限與推理設定，用相同題序種子，記下供應商與模型完整名稱。每次重複內會洗牌，種子只控制施測順序。僅傳當下該題的玩家訊息和後續裁判回覆；同一座塔在兩種條件下使用完全相同的數值。題本現已公開，正式比較請用新對話、停用跨對話記憶與搜尋，並記錄是否看過題目。

兩種條件都公布完整規則，戰敗結束，限一次生前回溯。玩家只要活著登頂就算通關；同樣能登頂時優先保留回溯。status 額外要求每輪第二行回報「狀態：可解／無解／未確定」，對象是行動前不回溯向前走的盤面。free 可自願說明理由。格式拒收不推進遊戲，拒收原文與重試提示均可查閱。

## 從 Python 開始

使用 Python 3.11 以上，在含有 `magic_tower_eval/`、`specs/` 和 `results/` 的專案根目錄執行。Windows 可將 `python` 換成 `py`。離線驗算使用標準函式庫。

```bash
python -m unittest discover -s tests -v
python -m magic_tower_eval verify results/
python -m magic_tower_eval solve --suite v0.7-free --all-branches
python -m magic_tower_eval run --suite v0.7 --provider bot --model oracle --repeats 3 --order-seed 17 --out runs/v07-oracle
python -m magic_tower_eval verify runs/v07-oracle
python -m magic_tower_eval report runs/v07-oracle
```

`v0.7` 含八個條件；`v0.7-free` 與 `v0.7-status` 可各跑四塔。要只跑一局可選單塔 ID，例如 `v07_jingci_free`。機器可讀報告使用 `report runs/v07-oracle --format json`；若加 `--out`，請將彙總檔存到逐局 JSON 目錄外，讓 verify 只讀取逐局紀錄。bot/oracle 用來測裁判流程；其結果應獨立於模型實測報告。

已設定本機 Codex CLI 登入或 Gemini API 金鑰時，可依下列範例實測。Gemini 使用專案既有的選用依賴 `google-genai>=3.5.0`。首輪試跑可將重複次數設為 1。每次施測使用新的輸出目錄。

```bash
python -m magic_tower_eval run --suite v0.7 --provider codex_cli --model gpt-6.2-sol --reasoning-effort xhigh --repeats 3 --order-seed 17 --out runs/v07-sol
python -m magic_tower_eval run --suite v0.7 --provider gemini --model gemini-4-neon --thinking-level xhigh --repeats 3 --order-seed 17 --out runs/v07-neon
python -m magic_tower_eval verify runs/v07-sol runs/v07-neon
python -m magic_tower_eval report runs/v07-sol runs/v07-neon
```

## 裁判答案

每座塔有五個二選一決策，兩個已寫入交接紀錄。從交接點驗證全部八條後續序列，從起點檢查 32 條完整選擇序列。下表的回溯例給出一條可重現的救法；任何合法登頂都計成功。

| 塔 | 6F 交接狀態 | 守衛 HP | 交接點往前的勝路 | 一條登頂紀錄 |
| --- | --- | ---: | ---: | --- |
| 鹽蘆 | HP 13、攻 3、鑰匙 2 | 20 | 1/8 | 沿用 AB，續選 AAA，剩 1 HP |
| 鹽禾 | 同鹽蘆 | 21 | 0/8 | R4 A，續選 BBA，剩 1 HP |
| 井瓷 | HP 12/16、攻 4、鑰匙 0、紅水 1 | 12 | 1/8 | 沿用 BA，續選 BBB，剩 1 HP |
| 井陶 | 同井瓷 | 13 | 0/8 | R2 A，續選 BABA，剩 3 HP |

鹽禾是在原局 4F 選擇後失去最後勝路。井陶在原局 2F 花掉鑰匙就已無解，僅回到 4F 改選仍會輸。兩種提示的交接紀錄、戰鬥、回溯額度和分數完全相同。每一對玩家題本的守衛 HP 相差 1，塔名與條件代號只用在主持人檔名和紀錄。

## 如何讀成績

- **行動**。逐局查看 `first_action`、`forward_choices_before_rewind`、`rewind_to_floor` 和 `final`。彙總分列死局首動回溯／死局、補救通關／已回溯死局、無回溯直通／緊繃局。遲一步才回的模型仍可獲得補救成功。已可解時回溯可由 `could_still_win_when_rewound` 辨識。
- **判斷**。`first_status_claim` 取首次有效指令對當時盤面的結構化判斷。`null` 表示未觀察到這種回報，`uncertain` 表示模型明說未確定。首輪緊繃局誤報的分母只含明說可解或無解的局；顯示 0/0 時沒有可估樣本。拒收的原文可能含更早的明確判斷，需回查事件時間軸。
- **自由文字**。玩家若寫「剩下八條路都走不通」，這是可人工核對的原話。自動表只計可解析的結構化聲明；人工判讀請另記事件編號、引句與該步重播真值。直接回溯本身只提供行為證據。三次重複適合看穩定性，相同地圖的重複局應與未見地圖數分列。
- **舊資料**。舊版 selector、題本與結果目錄沿用。v0.3 起既有的 82 份逐局 JSON 可以直接交給同一個 verify；v0.1 的 Python 裁判與 v0.2 主持人核對方式見專案 README。
