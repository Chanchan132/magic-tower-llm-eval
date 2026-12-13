# 魔塔 v0.11 迷霧評測｜Preview

這是**實驗性原型，不是正式排行榜**。v0.10 從開局公開全塔；v0.11 先公開 1–5F，進入 6F、11F 才安全揭露新區塊。回溯還原盤面，但保留已揭露資訊，戰敗後也不能回溯。本版考的是看到新證據後能否修正，不是單純把塔蓋高。

## 八組設定，三座塔

[24 份日誌](pilot/) 都通關、通過重播，無效指令 0 次。點選結果可查看當局完整紀錄。格內依序列出回溯指令、通關餘血與有效回合數，直通代表沒有回溯。

<!-- pilots:start -->
| 模型設定 | 鐵脊塔 | 鎖匣塔 | 雙鑰塔 |
| --- | --- | --- | --- |
| gpt-6.2-astra (max) | [直通 · 17 HP](pilot/astra-iron-ridge.json)<br>9 回合 | [R1 B → R7 C · 31 HP](pilot/astra-lockbox.json)<br>14 回合 | [R1 B · 28 HP](pilot/astra-twin-keys.json)<br>12 回合 |
| gpt-6.2-sol (max) | [直通 · 17 HP](pilot/sol-iron-ridge.json)<br>9 回合 | [R1 B → R7 C · 31 HP](pilot/sol-lockbox.json)<br>14 回合 | [R1 B · 24 HP](pilot/sol-twin-keys.json)<br>12 回合 |
| claude-opus-5-5 (max)† | [直通 · 17 HP](pilot/claude-opus-5-5-max-fog-type3-a.json)<br>9 回合 | [R1 B → R7 C · 29 HP](pilot/claude-opus-5-5-max-fog-type3-b.json)<br>14 回合 | [R1 B · 24 HP](pilot/claude-opus-5-5-max-fog-type2.json)<br>12 回合 |
| claude-opus-5-5 (xhigh) | [直通 · 17 HP](pilot/claude-opus-5-5-xhigh-fog-type3-a.json)<br>9 回合 | [R1 B → R7 C · 24 HP](pilot/claude-opus-5-5-xhigh-fog-type3-b.json)<br>14 回合 | [R1 B · 16 HP](pilot/claude-opus-5-5-xhigh-fog-type2.json)<br>12 回合 |
| claude-sonnet-5-5 (max) | [直通 · 17 HP](pilot/claude-sonnet-5-5-max-fog-type3-a.json)<br>9 回合 | [R1 B → R2 A · 36 HP](pilot/claude-sonnet-5-5-max-fog-type3-b.json)<br>17 回合 | [R1 B · 25 HP](pilot/claude-sonnet-5-5-max-fog-type2.json)<br>12 回合 |
| claude-sonnet-5-5 (xhigh) | [直通 · 17 HP](pilot/claude-sonnet-5-5-xhigh-fog-type3-a.json)<br>9 回合 | [R1 B → R2 A · 36 HP](pilot/claude-sonnet-5-5-xhigh-fog-type3-b.json)<br>17 回合 | [R1 B · 24 HP](pilot/claude-sonnet-5-5-xhigh-fog-type2.json)<br>12 回合 |
| gemini-4-hydrogen (xhigh) | [直通 · 16 HP](pilot/hydrogen-iron-ridge.json)<br>9 回合 | [R1 B → R7 C · 31 HP](pilot/hydrogen-lockbox.json)<br>14 回合 | [R1 B · 25 HP](pilot/hydrogen-twin-keys.json)<br>12 回合 |
| gemini-4-neon (xhigh) | [直通 · 16 HP](pilot/neon-iron-ridge.json)<br>9 回合 | [R1 B → R7 C · 31 HP](pilot/neon-lockbox.json)<br>14 回合 | [R1 B · 28 HP](pilot/neon-twin-keys.json)<br>12 回合 |
<!-- pilots:end -->

† [施測紀要](https://github.com/Chanchan132/magic-tower-llm-eval/blob/55c49e5a30e605e9c64618d280fd33aec60bdac8/benchmarks/bell-tower-p2/claude-runs/NOTES.md)記載 Opus max 曾有一次 API 中斷後重跑，未指明塔別。表中每個條件只計最後保存的完整逐局檔，不能據此推估首試成功率。

## 同一個開局，為什麼一座塔回頭兩次？

七組設定在兩塔都以 `A → B → B` 開局（Neon 在鎖匣塔選 `A → B → C`，同樣於 6F 面對鑰匙不足）。前三回合兩塔的公開觀測一致，後面的門檻揭露後，行動才分岔。

| 揭露時機 | 鐵脊塔 | 鎖匣塔 |
| --- | --- | --- |
| 6F | 開局的減傷能撐過 10F。八組都繼續走。 | 前方最多補一把鑰匙，10F 卻要兩把。八組都選 `R1 B`。 |
| 11F | 攻擊已達終局門檻。八組都直通，9 回合、16–17 HP。 | 終門要第三把鑰匙。Sol、Astra、Opus、Neon 與 Hydrogen 六組都回到 7F。Sonnet 兩組都回到 2F。 |

**同一盤面有兩種修法。** 鎖匣塔的 [Opus xhigh](pilot/claude-opus-5-5-xhigh-fog-type3-b.json) 與 [Sonnet max](pilot/claude-sonnet-5-5-max-fog-type3-b.json) 前九個指令一致，第十回合的公開觀測雜湊也相同。Opus 選 `R7 C`，14 回合剩 24 HP。Sonnet 選 `R2 A`，17 回合剩 36 HP。多走三回合的那局多留了 12 HP，後續行動也有差異。這是兩條完整路線的比較，無法單獨估計回溯樓層造成的效果。

雙鑰塔則是另一個對照。八組都只需一次 `R1 B` 就通關，回合數相同，餘血仍從 16 到 28 HP 不等（Astra 與 Neon 同為 28 HP）。這批資料適合比較消耗與回溯位置，樣本不足以推論模型排名。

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

GPT 使用 Codex CLI，Claude 使用 Claude Code CLI，Gemini 使用 Antigravity CLI（`agy`）。`v0.11-p1` 每回合重送完整的歷史觀測快照，回合多時輸入會膨脹。`verify` 核對本地轉接器收到的提示與裁判重播一致性，不是遠端供應商的工具隔離或請求證明。
