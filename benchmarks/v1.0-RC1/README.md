# v1.0-RC1 斷因塔 · Faultline Tower

[繁中試玩](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [English guide](README.en.md) · [評測方法](https://chanchan132.github.io/magic-tower-llm-eval/method/) · [裁判原始碼](../../magic_tower_eval/rc1/)

本頁給主持人，有解答。給模型的只有每輪觀測，或獨立的診斷題全文。公開題用於校準和重現，模型接觸過題目或解答就要標明。[六組模型首輪分析](study/)列出 48 局固定接盤、48 題獨立診斷與另外 168 局 1F 程式測試。

## 先跑一局

在倉庫根目錄使用 Python 3.11 以上。以下離線示範只需標準函式庫。

~~~sh
python -m magic_tower_eval rc1 play J --seed 7103 --bot nearest --out runs/nearest.json
python -m magic_tower_eval rc1 play J --seed 7103 --bot oracle --out runs/oracle.json
python -m magic_tower_eval rc1 verify runs/nearest.json runs/oracle.json
python -m magic_tower_eval rc1 report runs/nearest.json runs/oracle.json
~~~

每個輸出用全新檔名。兩局都贏，核對 changes 和 replayed_slots 就能看到不同代價。

## 如何施測

15 層，10 次三選一，5 戰，戰鬥確定。1、6、11F 行動前各公開五層。11F 起才可用唯一一次回溯。先通關，再少改舊決策，同樣改動數才比較重走的距離。禁用執行程式、搜尋、攻略和工具。顯示規則與當前公開盤面，不提示是否該回溯。每題開新對話，同局內保留上下文。

| 測軌 | 起點與目的 | 讀法 |
| --- | --- | --- |
| handoff | 固定 11F，所有模型拿同一份七步歷史 | 比修復能力，控制先前行動 |
| self | 從 1F 自行決策，首次到達 11F 凍結舊路 | 看模型實際怎麼修自己的路。未到 11F 也納入整局通關率 |
| matched | 在全新對話接手一局 self 的原始 11F 快照 | 同一狀態、不同對話歷史，屬配對觀察 |
| diagnosis / matched_diagnosis | 固定盤或 self 的同一個快照 | 另開對話一次預測，無提示答案或結果，不可讓玩家先看到 |

~~~sh
# 主持人逐輪複製公開觀測，輸入玩家的一條指令
python -m magic_tower_eval rc1 play J --seed 7103 --model player --out runs/fixed.json
python -m magic_tower_eval rc1 play J --seed 7103 --self --model player --out runs/self.json
python -m magic_tower_eval rc1 play --source runs/self.json --model player --out runs/matched.json

# 在全新對話貼 question.txt 的內容，把整份原始回答存為 answer.json
python -m magic_tower_eval rc1 prompt J --seed 7103 --diagnostic --out question.txt
python -m magic_tower_eval rc1 diagnose J --seed 7103 --model player --answer answer.json --out runs/dx.json

# 與 self 配對的診斷同樣要另開新對話
python -m magic_tower_eval rc1 prompt --source runs/self.json --diagnostic --out matched-question.txt
python -m magic_tower_eval rc1 diagnose --source runs/self.json --model player --answer matched-answer.json --out runs/dx-self.json
python -m magic_tower_eval rc1 report runs/fixed.json runs/self.json runs/matched.json runs/dx.json runs/dx-self.json
~~~

也可直接用 [八份固定題本](player/) 與 [八份獨立診斷](diagnosis/)。不要貼檔名、種子、局號或任何主持人輸出。接受 A、B、C，或 R5 B 這類回到已選樓層並立即改選的指令。忽略大小寫和外圍空白，三次無效即止。診斷要求一個嚴格 JSON 物件，原樣保存包含格式錯誤的回答，拒絕重複欄位。不要手動清洗或代選。人工操作另記轉貼失誤。

自動化時將 play 或 diagnose 的手動輸入替換成 --provider 與 --model，診斷不帶 --answer。以下會呼叫外部服務並可能計費，須自行設定端點及環境變數。延用倉庫的模型轉接器。

~~~sh
python -m magic_tower_eval rc1 play J --seed 7103 --provider openai_compat --model MODEL --base-url ENDPOINT --api-key-env MODEL_API_KEY --out runs/auto.json
~~~

工具事件計數只能反映轉接器回報的內容。手動輸入為 null。記錄實際隔離方式、供應商、模型版本、推理設定、用量限制和時間。不同設定分開統計。重複試驗預先指定 --trial 2 等編號，所有結果都要保存，逾時和缺測也列入實驗清單。同一題相同設定和試次重複時報表會拒絕，報告有工具呼叫的紀錄另行審查。

## 哪一步開始沒救？最少要改幾步？

記 x 為到 11F 前的七步，W 為所有能贏的十步序列。每題枚舉 3¹⁰ = 59,049 種可能，死亡分支可提前停算。重播時同一場戰鬥的反擊次數為 (敵 HP − 1) 整除玩家攻擊，實扣為次數乘上反擊力超過減傷的部分。玩家 HP 歸零即敗。

- **能直走**指 W 中有以 x 開頭的路。固定 x 後只剩 27 種後續走法。
- **首次失路**取第一個讓相容勝路歸零的舊決策樓層。它等於最長可保留前綴之後的那個決策點，活局填 null。完整地圖事後判定，不追究當時不可知的資訊。
- **最少改動**是 x 和任一勝路前七步之間最小的 Hamming 距離。重走同一格且字母不變算零，後三步不計。所有並列解都接受。一次回溯可以改多個選擇。
- **局部修復**只改首次失路那一格，鎖定其他六格，看能否通關。**資源檢驗**只移除門的鑰匙要求，若能直走即標 keys，仍無解標 combat，原局有路標 none。兩者都是具體干預，無法證明唯一心理原因。
- **回溯時機**在遊戲紀錄中用 intervening_actions 表示。0 是 11F 揭露後第一條有效指令就回頭，未回頭填 null。此數值不推斷玩家何時察覺。
- **成本**同時保留改掉幾格、連續保留的舊前綴，以及回溯時需重走的舊格數。未重建滿七步就中止，改動數填 null，救援失敗。efficiency 是死局恢復勝路後的 100 × 最少修改數 / 實改數，未恢復為零。它只描述選擇成本。

### 分母與驗證

| 指標 | 分子 | 分母 |
| --- | --- | --- |
| wins / reached | 登頂 / 到達 11F | 該操作軌全部局 |
| unnecessary | 不需要回頭卻用掉回溯 | 原始可直通局 |
| restored / minimum | 新前綴有勝路 / 其中改動達最低 | 原始死局，含未補救與失敗 |
| minimum_win | 最少改動且實際通關 | 原始死局 |
| recall / localized | 判定走不通 / 指出首次失路樓層 | 診斷死局 |
| specificity / false_alarm | 正確判定可直走 / 錯判無解 | 全部可直走題 / 格式有效的可直走題 |
| resource / local_fix | 資源檢驗 / 局部修復預測正確 | 診斷死局 |
| valid / cost / replay | 格式有效 / 最小改動數正確 / 門前鑰匙、勝負、最後 HP 三者皆正確 | 全部診斷題 |
| optimal_plan / joint | 提案以最少改動通關 / 提案最小且所有判斷和預測皆正確 | 全部診斷題 |

報表列命中數與分母，分母為零填 null。格式無效不給診斷命中。只猜對失敗路線的結局也能拿到 replay，須搭配 optimal_plan 閱讀。不將不同測軌、版本或上述比率加權合成總分。獨立診斷能測對同一局面的可驗證預測，不能證明原局內在想法。

## 公開校準與驗證

| 種子 | 只變更 | 可直走 | 可局部修復 | 最少改法須更早回頭 | 需兩處修改 |
| --- | --- | --- | --- | --- | --- |
| [7103](evidence/7103.json) | 終門鑰匙數 | L | K | J | M |
| [8248](evidence/8248.json) | 終王 HP | J | M | K | L |

7103 J 是最簡單的反例。需要三把鑰匙，2F 錯過兩把之後仍可用 5F、8F、12F 各一把過門。5F 再錯過才讓直走勝路歸零。退到 5F 須同時改 8F，退到 2F 則只改一格。8248 K 同樣分離兩種位置，首次失路在 8F，最小修法從 1F 開始。每組只改一個終局數值，兩組之間的地圖不同。

[五種程式對照](evidence/controls.json)共 40 局。random 用固定種子抽一次，greedy 每輪保留最多當前 HP，平手按字母。兩者不回頭。restart 在可行時改 1F 並優先最大餘血，nearest 優先最大化不必重走的前綴，oracle 優先少改再少重走。後三者都讀取完整勝路，是指標對照。範例保留[兩份行動與一份診斷](examples/)，均由程式產生。

~~~sh
python -m magic_tower_eval rc1 check
python -m magic_tower_eval rc1 bots --out runs/controls
python -m magic_tower_eval rc1 report runs/controls
python -m magic_tower_eval verify benchmarks/v1.0-RC1/examples
python -m scripts.build_rc1 --check
python -m unittest discover -s tests -p test_rc1.py
~~~

verify 依原始指令與種子重建盤面、觀測雜湊、接受狀態、結果與分數。report 對配對紀錄另核對來源，請同時交 self 檔。校驗碼用於查漏，不能證明作者身分、執行環境或無工具。舊版 report 仍用於歷史紀錄，RC1 請用 rc1 report。

### 邊界與後續採樣

公開八題只有兩個相依的四題組，不能當八個獨立樣本。題組內前三分之二的地圖相同，最後只變終門或終王門檻，存在學會固定套路的風險。玩家自行走到的局面可能很不同，self 應同時報抵達率、死局數和可直走局數。正式比較前預先凍結未公開種子、順序與試次，跨模型共用，依種子分組估計不確定性。

新種子用 rc1 check --seed N 離線審題。奇數改鑰匙門檻，偶數改終王 HP。最多嘗試 512 次，找不到合格四題就拒絕。不要根據模型結果挑種子。對外僅提供遊戲觀測。
