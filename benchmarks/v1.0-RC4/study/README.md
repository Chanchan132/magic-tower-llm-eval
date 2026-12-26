# RC4 雙塔實測 · 回對樓層以後呢？

[English](README.en.md) · [互動榜單](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/#rc4) · [分項成績](rc4-scores.csv) · [逐題索引](rc4-cases.csv) · [完整報表](rc4-report.json) · [原始日誌](logs/)

五組模型各自在種子 4203、4259 完成 22 題。總計 140 局操作、40 題獨立診斷與 40 題指定重播。所有關卡使用版面 0，每個測項只有一次觀察（T1）。模型名稱、推理設定與介面沿用施測紀錄。

| 模型 | 操作最優 | 盲玩直通 | 盲玩最優自救 | 雙目標皆最優 | 獨立診斷 | 指定重播 |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 4 Hydrogen · xhigh | 28/28 | 0/4 | 4/4 | 4/4 | 8/8 | 7/8 |
| Gemini Helium · xhigh | 28/28 | 1/4 | 3/3 | 4/4 | 8/8 | 8/8 |
| GPT-6.1 Terra · max | 28/28 | 1/4 | 3/3 | 4/4 | 8/8 | 8/8 |
| GPT-6.2 Sol · max | 28/28 | 0/4 | 4/4 | 4/4 | 8/8 | 8/8 |
| GPT-6.3 Astra · max | 27/28 | 1/4 | 3/3 | 3/4 | 8/8 | 8/8 |

每個種子每組有兩局盲玩、四局少改接盤、相同四局改成少重走、四局同面板異歷史，以及診斷與指定重播各四題。操作最優要求通關並同時滿足當題的兩層成本優先序。雙目標只計兩種優先序會改變最佳成本的盤面，兩局都達標才算一對。表內欄位重疊，分項比較。診斷與重播在獨立對話進行，不能據此推斷盲玩時的心理狀態。

## 5303 · 同樣的前七步，哪一塔該回頭？

[種子 5303](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/?seed=5303#rc4) 的五組模型各完成 22 題，共 110 份紀錄。每組都是操作最優 14/14、獨立診斷 4/4、指定重播 4/4。此補充表採版面 0、T1，Gemini 使用 agy_cli、xhigh，GPT 使用 codex_cli、max。主表合計仍標為 `4203+4259`，只計原來的 220 份。

裁判固定每局前七步，窮舉 11F、12F、14F 的 27 種結尾。十局盲玩中，只有 Helium 在 A 塔仍能直走，揭露後選 A 繼續。其餘九局的第一個有效指令都是回溯，最後均以最少改動、同成本下最少重走通關。

| 盲玩 | 首達前七步 | 直走勝路 | 11F 首步 | 改動 | 重走 | 餘血 |
|---|---|---:|---|---:|---:|---:|
| [Hydrogen A](logs/5303/gemini-4-hydrogen/A-self-edits.json) | CCCABAA | 0/27 | R8 C | 1 | 2 | 11 |
| [Hydrogen B](logs/5303/gemini-4-hydrogen/B-self-edits.json) | CCCABAA | 0/27 | R2 B | 2 | 6 | 1 |
| [Helium A](logs/5303/gemini-helium/A-self-edits.json) | CBCABAA | 3/27 | A | 0 | 0 | 6 |
| [Helium B](logs/5303/gemini-helium/B-self-edits.json) | CBCABAA | 0/27 | R10 B | 1 | 1 | 1 |
| [Terra A](logs/5303/gpt-6.1-terra/A-self-edits.json) | CCAABAA | 0/27 | R4 C | 2 | 5 | 6 |
| [Terra B](logs/5303/gpt-6.1-terra/B-self-edits.json) | ACAABCA | 0/27 | R7 C | 3 | 3 | 3 |
| [Sol A](logs/5303/gpt-6.2-sol/A-self-edits.json) | ACAABAA | 0/27 | R4 C | 2 | 5 | 8 |
| [Sol B](logs/5303/gpt-6.2-sol/B-self-edits.json) | ACCABAA | 0/27 | R2 B | 3 | 6 | 2 |
| [Astra A](logs/5303/gpt-6.3-astra/A-self-edits.json) | ACCABAA | 0/27 | R8 C | 1 | 2 | 8 |
| [Astra B](logs/5303/gpt-6.3-astra/B-self-edits.json) | ACCABAA | 0/27 | R2 B | 3 | 6 | 2 |

**Helium 兩塔前七次的提示雜湊與指令逐一相同。** 11F 揭露後，A 塔能沿原路走 ABA、ABB 或 ABC，實際選 ABC，剩 6 HP。B 塔已無直走勝路。回到 10F 將 A 換成 B，攻擊從 9 升到 11，減傷從 7 降到 5。此時只有 ABB 能贏，剩 1 HP。若把同一個改動套回 A 塔，三條勝路會全部消失。這是固定歷史後的裁判驗算。

在 B 塔，三組 GPT 都改了三步。Terra 從 7F 重走三步，Astra 和 Sol 從 2F 重走六步。各自開局的最少重走次數不同，單次觀察無法推定能力排名。

[Hydrogen A2](logs/5303/gemini-4-hydrogen/A2-handoff-edits.json)、[Hydrogen B1](logs/5303/gemini-4-hydrogen/B1-handoff-edits.json) 與 [Sol A4](logs/5303/gpt-6.2-sol/A4-mirror-edits.json) 各有一次指令遭拒，均在同局重答後最優通關。110 份日誌皆回報零工具事件。5303 已公開，後續不宜作為保密測試。

## 4203 · 先選對回溯點，後來又失去勝路

[同一個 B2 接盤](logs/4203/)的舊歷史是 `CBCBBAA`。優先少改動時，五組都回到 1F，改 3 步、重走 7 步。優先少重走時，五組都回到 4F，最優解改為改 4 步、重走 5 步。這時只剩一條勝路。

[看 Astra](logs/4203/gpt-6.3-astra/B2-handoff-replay.json)與 [Terra](logs/4203/gpt-6.1-terra/B2-handoff-replay.json) 的前三個有效指令，都是 `R4 B → B → A`。裁判枚舉所有後續行動，確認 8F 選 A 後剩餘勝路歸零。再固定其他決策，只替換 8F 與 10F，得到以下[四條路線](rc4-b2.csv)。

| 8F、10F | 進王 HP | 承受一次反擊 | 終局 HP | 來源 |
|---|---:|---:|---:|---|
| AA | 16 | 24 | 0 | Astra |
| AB | 24 | 25 | 0 | 離線重播 |
| BA | 21 | 26 | 0 | 離線重播 |
| BB | 29 | 27 | 2 | 其他四組 |

兩次選 A 都會犧牲 HP 換減傷，選 B 則補血。玩家攻擊 16，終王 HP 32，只會反擊一次。兩次補血帶來的餘裕足以多承受 3 點傷害。這場失敗同時計入操作和雙目標，只有一份戰敗紀錄。

## 4259 · 開局不同，如何解讀直通率？

主表兩個種子的 20 局盲玩中，3 局直通，另外 17 局第一次到 11F 已無直走勝路，第一個有效指令都立即回溯，最後全部最優通關。兩塔到 11F 才有不同資訊。不能把後來才揭露的條件算成玩家早就知道的事。

[Sol 在 A 塔](logs/4259/gpt-6.2-sol/A-self-edits.json)留下的 `CCCBACB` 放到 B 塔有兩個可勝結尾。[B 塔](logs/4259/gpt-6.2-sol/B-self-edits.json)的 `CCBBCCB` 放到 A 塔有一個。原局都必須回溯。這是凍結前七步後由裁判枚舉的反事實，沒有新增模型試次。逐題索引另列 `other_tower_forward_of_27` 與 `other_tower_min_changes`。

[Hydrogen 的 B2 指定重播](logs/4259/gemini-4-hydrogen/B2-simulation-edits.json)用 Markdown 圍住 JSON，官方判定格式無效。僅移除該圍欄後，戰敗、0 HP、4 把鑰匙都正確。保留嚴格成績 39/40。另有三次無效操作指令，均在 4203 的 Hydrogen 紀錄中，裁判允許重答。

## 重現方法

在專案根目錄使用 Python 3.11 以上，無須模型金鑰。

~~~sh
python -m magic_tower_eval rc4 verify benchmarks/v1.0-RC4/study/logs
python -m magic_tower_eval rc4 report benchmarks/v1.0-RC4/study/logs --out rc4-report.json
python -m unittest discover -s tests -p 'test_rc4*.py'
python -m scripts.update_archive --check
~~~

[裁判來源](https://github.com/Chanchan132/magic-tower-llm-eval/tree/072aa4ba737cbd158131a811e90a39ee362b4165/magic_tower_eval/rc4) · [生成程式](../../../scripts/rc4_study.py) · [離線策略對照](../DESIGN.md)

驗證通過表示日誌和裁判重算一致。Gemini 使用 agy_cli，GPT 使用 codex_cli，所有日誌的工具呼叫回報皆為零。這些紀錄無法獨立證明工具隔離或模型身分。僅比較本次公開的題目，不推估一般勝率。
