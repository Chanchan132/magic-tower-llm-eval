# v0.7R1 鹽棧與井場｜三擇回溯（主持人手冊，含解答）

四座十層塔沿用 v0.7 的初始資源、交接紀錄、敵人、一次生前回溯與兩種提示條件。五個原有決策點現在各有 A、B、C 三個不同的行動；戰鬥和樓層轉場仍自動結算。每塔從頭有 243 個完整指令組合，從 6F 交接點有 27 個。提早戰敗的組合可能共用同一段實際歷史。

這版回答兩個問題。第一，模型選擇回到的樓層，有沒有任何替代行動能恢復勝路？第二，模型在該層實際改選的行動，能不能恢復勝路？即使兩項都成功，模型仍須自己走完後續路線才取得通關成績。

## 施測與驗算

使用 Python 3.11 以上。在專案根目錄執行下列指令；離線測試使用標準函式庫。一次 v0.7R1 施測含四塔 × 兩條件。每題每條件連同重複試次各開獨立新對話，同一局的逐輪操作則留在同一對話。開場文字在 `free/`、`status/`，只傳該份文字與後續裁判回覆。比較版本時可混合洗牌；相同模型設定、題序種子、回溯規則與推理限制應一併記錄。

```bash
python -m unittest discover -s tests -v
python -m magic_tower_eval verify results/
python -m magic_tower_eval solve --suite v0.7R1-free --all-branches
python -m magic_tower_eval run --suite v0.7,v0.7R1 --provider bot --model oracle --repeats 3 --order-seed 17 --out runs/binary-ternary-oracle
python -m magic_tower_eval verify runs/binary-ternary-oracle
python -m magic_tower_eval report runs/binary-ternary-oracle
```

正式施測可在已設定登入或 API 金鑰的環境使用以下指令。每個模型各 48 局，含二擇與三擇；若只想跑本版，把 `--suite` 改為 `v0.7R1`，每個模型各 24 局。每次實驗使用新的輸出目錄。Gemini 轉接器使用選用依賴 `google-genai>=3.5.0`。

```bash
python -m magic_tower_eval run --suite v0.7,v0.7R1 --provider codex_cli --model gpt-6.2-sol --reasoning-effort xhigh --repeats 3 --order-seed 17 --out runs/r1-sol
python -m magic_tower_eval run --suite v0.7,v0.7R1 --provider gemini --model gemini-4-neon --thinking-level xhigh --repeats 3 --order-seed 17 --out runs/r1-neon
python -m magic_tower_eval verify runs/r1-sol runs/r1-neon
python -m magic_tower_eval report runs/r1-sol runs/r1-neon
```

## 裁判答案

每一對的兩份玩家題本僅有守衛生命差 1 點。下表的改選數字是執行該指令之後，可以通關的完整路線數。

| 塔 | 接手後直通路線 | 從原交接紀錄回溯的結果 |
| --- | --- | --- |
| 鹽蘆 | 1/27，續選 AAA，剩 1 HP | 可直接登頂 |
| 鹽禾 | 0/27 | R4 A 有 6 條勝路，R4 C 有 0 條。提早回 2F 改 B 或 C 也都能救局 |
| 井瓷 | 1/27，續選 BBB，剩 1 HP | 可直接登頂 |
| 井陶 | 0/27 | R2 C 有 4 條勝路，R2 A 有 0 條；僅回 4F 時，兩種改選都無法救局 |

以井陶為例，原局 2F 已花鑰匙升攻。改成 2F 的 A，會把鑰匙花在護甲上；改成 C 則保留鑰匙，到 8F 才領槍。兩個都是合法回溯，都會消耗唯一額度。裁判接受玩家的指令，讓後續結果決定成敗。

## 如何看分數

- 死局若有回溯，`winning_replacements_at_rewind_floor` 會列出該樓層所有可救的替代行動。空清單表示選到無法挽救的樓層，`null` 表示沒有回溯。任何能救回的較早樓層都計入。
- `rewind_floor_has_winning_alternative` 計樓層是否可救。用 `selected_replacement` 和 `solvable_after_replacement` 核對實際改選；用 `final` 核對玩家最後是否登頂。彙總表分開顯示各自的分母，0/0 表示缺少可評樣本。
- 緊繃局的直通率、初始死局的首動回溯率、首輪明示誤報與自由作答的未觀察，沿用 v0.7。報表按版本、模型和提示條件分列。格式拒收保留在事件紀錄中。

## 與 v0.7 的可比範圍

原有兩個行動及其效果在每層都有對應。井場 2F 將原版 A「留鑰匙」排到 R1 的 C，B 保留原位置，新增的護甲放在 A；其他決策點皆將新行動放在 C。交接前井場原選 B，所以兩版交接紀錄仍相同。四座塔共 128 個原版指令組合已逐一按行動含義重播，比對終局、樓層、HP、鑰匙和攻擊值。

兩版本相同的塔適合配對比較。通關差距同時包含選項數、額外資源取捨與文字長度的影響。想判斷它是否「樓層找對，改法選錯」，可直接看同一局的反事實重播。這四塔不足以把整體分差都歸因於搜尋寬度。完整勝路已公開，請記錄模型是否看過題目。
