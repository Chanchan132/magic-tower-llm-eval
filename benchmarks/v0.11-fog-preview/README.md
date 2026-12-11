# 魔塔 v0.11 迷霧評測｜Preview

這是**實驗性原型，不是正式排行榜**。v0.10 從開局公開全塔；v0.11 先公開 1–5F，進入 6F、11F 才安全揭露新區塊。回溯還原盤面，但保留已揭露資訊，戰敗後也不能回溯。本版考的是看到新證據後能否修正，不是單純把塔蓋高。

## 同一個開局，為什麼一座塔回頭兩次？

GPT‑6.2 Sol max 與 GPT‑6.2 Astra max 在這組配對中走出相同的動作序列。兩塔在前三回合的公開觀測與雜湊一致；抵達 6F 時**資源盤面**仍相同，中段揭露後的觀測才分岔。

| 階段 | 鐵脊塔 | 鎖匣塔 |
| --- | --- | --- |
| 1–5F | `A → B → B`，減傷 +4、攻擊 +2 | 同左 |
| 6F 揭露 | 減傷開局可撐過 10F 關衛，不回溯；選 `6F B → 7F B → 9F B`。 | 10F 要兩把鑰匙，但當前盤面往前最多只能拿一把；立刻 `R1 B` 改拿兩把。重走在 7F 選 B 加攻，進 11F 仍只有兩把。 |
| 11F 揭露 | 攻擊已達 15F 的門檻（≥9），直接補血。 | 終門要第三把鑰匙，立刻 `R7 C` 補鑰匙。這不是唯一救法，但 7F 是仍能一次救回的最晚樓層。 |
| 結果（兩模型相同） | 0 次回溯、9 回合、17 HP | 2 次回溯、14 回合、31 HP |

[六份先導日誌](pilot/)均通關、驗算通過，沒有無效指令。另附雙鑰塔：兩模型都在 6F 用 `R1 B`，Sol 以 24 HP、Astra 以 28 HP 登頂。這批每個模型設定、每座塔只有一局，不推論模型排名、內部推理方式或能力上限。

## 離線重現

使用 Python 3.11，在儲存庫根目錄執行，不需要 API 金鑰：

```bash
python -m unittest discover -s tests
python -m magic_tower_eval verify results/
python -m magic_tower_eval --specs-dir tests/fixtures/fog_handcrafted verify benchmarks/v0.11-fog-preview/pilot
python -m magic_tower_eval --specs-dir tests/fixtures/fog_handcrafted fog-bots --suite fog-handcrafted --out runs/fog-handcrafted
python -m magic_tower_eval --specs-dir tests/fixtures/fog_handcrafted verify runs/fog-handcrafted
```

[觀測與日誌契約](../../docs/v0.11-observation-contract.md) · [四座公開示範塔與審計](../../docs/v0.11-handcrafted-audit.md) · [公開題本規格（有劇透）](../../tests/fixtures/fog_handcrafted/suite.json)

三隻 Bot 是診斷基準，不是挑選正式題目的通過條件。公開示範塔今後不當成未曝光的盲測題；開發題池、種子、私有題本與報表不隨這個 Preview 發布。

先導模型使用 Codex CLI。`v0.11-p1` 每回合重送完整的歷史觀測快照，回合多時輸入會膨脹。`verify` 核對本地轉接器收到的提示與裁判重播一致性，不是遠端供應商的工具隔離或請求證明。
