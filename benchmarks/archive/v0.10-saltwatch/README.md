# v0.10 鹽望塔｜25 層單局盲測

本週的正式題只有[玩家題本](player/tower.txt)這一份。從 1F 到 25F 有 20 次三選一、5 場自動戰鬥、一瓶可保留的紅水，以及一次存活時可用的回溯。全塔數值開局公開。同一局在同一個新對話逐輪進行，首輪登頂按勝利記分，剩餘 HP 另記。

## 只跑這一局

需要 Python 3.11 以上。在倉庫或主持人裁判包的根目錄執行。手動施測可搭配任一聊天介面，只把開場題本和每輪裁判回覆交給模型。

```sh
python -m magic_tower_eval play --tower v010_20261210_primary --model "模型與設定" --out runs/saltwatch-01.json
```

將裁判開場完整貼進新對話。模型每次答覆後，把原文貼回裁判，另起一行只輸入 `.` 送出，再貼回新盤面。一次盲測是一局多輪對話。自動施測時，將既有的 `run` 命令指定為 `--suite v0.10 --repeats 1`，只會選中這一座塔。手動與自動方式擇一即可。

結束後可離線驗證保存的回答、每步盤面、回溯與終局。

```sh
python -m magic_tower_eval verify runs/saltwatch-01.json
python -m magic_tower_eval report runs/saltwatch-01.json
```

`first_attempt` 和 `final` 分別記錄首輪及最終結果。`first_attempt_first_unsolvable_action_floor` 是首次選完就再無直走勝路的樓層。`first_attempt_visible_failure_floor` 是首輪實際觸發戰敗或通行失敗的樓層，提前回溯時留空。`rewind_from_floor`、`rewind_floor` 與 `solvable_after_replacement` 分別記錄發動處、返回處及改選後是否仍有勝路。這些欄位由裁判重播行動計算。

## 之後生成匹配塔

正式種子為 `20261210`。兩端共用房間、選項順序、紅水、初始狀態及戰鬥數值，只有一項公開的後段通行條件不同。生成器先在本機驗證配對，再只輸出指令指定的一端。主持人證明預先封存匹配端的 SHA-256 指紋。日後生成該端時，可將其證明的 `tower_sha256` 和本週證明的 `counterpart_sha256` 比對。生成本身只用 Python 標準函式庫。

```sh
python benchmarks/archive/v0.10-saltwatch/generate.py --seed 20261210 --side matched --out trials/v010-matched
```

輸出目錄需為新目錄。新包的 `player/tower.txt` 是匹配端的獨立題本。要實際施測時，使用新對話及該包的規格。

```sh
python -m magic_tower_eval --specs-dir trials/v010-matched/specs play --tower v010_20261210_matched --model "模型與設定" --out runs/saltwatch-matched-01.json
python -m magic_tower_eval --specs-dir trials/v010-matched/specs verify runs/saltwatch-matched-01.json
```

省略 `--side` 會生成主塔。換種子會重抽選項排列、喝藥房間、藥效與敵人數值，並重新校準初始 HP。超過候選搜尋上限時，程式會報錯。每端單獨生成，題本不含分岔提示。單塔首輪表現和配對兩端是否都能通關，應在報告中分開記錄。

## 主持人驗證（含解答）

[主塔證明](host/proof.json)收錄可重播的通關路線、終局最大 HP，以及能把早期錯誤延後到後段才顯現的失敗路線。兩端有相同的可勝開局前綴，但一個早期事件的所有可勝選項互斥。證明檔、規格和生成器只供主持人使用。

每塔有 3,486,784,401 條完整動作序列。反向求解器計算每個樓層與各組攻擊、減傷、鑰匙、瓶數所需的最低 HP，再交由逐擊引擎重播可勝分支。另一個正向求解器固定早期選項，在相同資源組合中保留最高 HP，獨立核對三個選項各自能否登頂以及最高餘血。所有正常結算對當前 HP 均單調，百分比入場扣血使用整數運算。

```sh
python -m magic_tower_eval solve --suite v0.10
python -m unittest discover -s tests -p test_v010_saltwatch.py
```
