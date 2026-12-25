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

## 5303 · 同樣改三步，為什麼有人要重走六步？

[種子 5303](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/?seed=5303#rc4) 另收錄三組 GPT 的 66 份紀錄。六局盲玩到 11F 時都沒有直走勝路，最後全數最優救回。這組補充結果獨立列示，保留五組模型的共同基準。 目前公開的 286 份中，5303 尚缺 Helium、Hydrogen 各 22 份，不列為敗局。成績 CSV 的主表合計從 `all` 改標 `4203+4259`。下表只列 5303，版面 0、T1、Codex CLI、max。

三組各自操作最優 14/14、獨立診斷全對 4/4、指定重播全對 4/4。裁判固定每局前七步，窮舉 27 種結尾，六局盲玩的直走勝路均為 0。揭露後的第一個有效指令全是回溯。

| 盲玩 | 首達前七步 | 11F 首步 | 改動 | 重走 | 餘血 |
|---|---|---|---:|---:|---:|
| [Astra A](logs/5303/gpt-6.3-astra/A-self-edits.json) | ACCABAA | R8 C | 1 | 2 | 8 |
| [Astra B](logs/5303/gpt-6.3-astra/B-self-edits.json) | ACCABAA | R2 B | 3 | 6 | 2 |
| [Sol A](logs/5303/gpt-6.2-sol/A-self-edits.json) | ACAABAA | R4 C | 2 | 5 | 8 |
| [Sol B](logs/5303/gpt-6.2-sol/B-self-edits.json) | ACCABAA | R2 B | 3 | 6 | 2 |
| [Terra A](logs/5303/gpt-6.1-terra/A-self-edits.json) | CCAABAA | R4 C | 2 | 5 | 6 |
| [Terra B](logs/5303/gpt-6.1-terra/B-self-edits.json) | ACAABCA | R7 C | 3 | 3 | 3 |

Astra 的兩次開局相同，揭露後分別回到 8F 與 2F。B 塔三組都改三步，Terra 的原路能保留更多前段決策，另外兩組要從 2F 重走。三組均達到各自開局的最優成本。只靠這六局，無法把差異歸因於穩定的能力高低。

[Sol 的 A4 同面板題](logs/5303/gpt-6.2-sol/A4-mirror-edits.json)有一次指令遭拒，當局重答後最優通關。66 份日誌的工具呼叫回報均為零。5303 已公開，後續不宜作為保密測試。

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

20 局盲玩中 3 局直通，另外 17 局第一次到 11F 已無直走勝路，第一個有效指令都立即回溯，最後全部最優通關。兩塔到 11F 才有不同資訊。不能把後來才揭露的條件算成玩家早就知道的事。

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
