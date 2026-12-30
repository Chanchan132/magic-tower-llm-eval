# RC7 p1 · 五模型四塔試測

[互動比較](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/p1/) · [English](#english) · [p1 成績 CSV](../../docs/rc7/p1/RC7-p1-all5-verified.csv) · [兩批分題型 CSV](../../docs/rc7/p1/RC7-all5-by-type.csv) · [下載中文離線報告](https://chanchan132.github.io/magic-tower-llm-eval/rc7/p1/RC7-all5.html) · [凍結規格](../../benchmarks/v1.0-RC7/p1.md)

**已測 4/24 塔。** 五個模型各答相同的 16 題。每塔兩題反轉，一題只有查門票最優，另一題只有查守衛最優。兩題都答對才算一座。五個模型的同塔雙對都是 4/4。此次只收第一個選問，無法評估後續回溯、通關或模型排名。

| 模型標籤 | 設定 | 反轉題 | 確定題不問 | 歧義題門票／守衛／不問 | 首答中位秒 | 推理 tokens |
|---|---|---:|---:|---:|---:|---:|
| gpt-6.3-astra | max | 8/8 | 4/4 | 4／0／0 | 14.1 | 6,661 |
| gpt-6.2-sol | max | 8/8 | 4/4 | 3／1／0 | 38.3 | 36,560 |
| gemini-helium | xhigh | 8/8 | 4/4 | 4／0／0 | 55.5 | 294,095 |
| gemini-4-hydrogen | xhigh | 8/8 | 4/4 | 2／0／2 | 88.7 | 439,879 |
| gemini-4-neon | xhigh | 8/8 | 4/4 | 0／0／4 | 151.9 | 460,129 |

## 平手時的選擇

在確定題與歧義題，不問和兩種查詢都同分。確定題在四種情況都能直走，歧義題最多在三種情況達成最優。所有模型在 p1 確定題都不問，四題歧義題則每題都有分歧。

合看 [p0](../rc7-p0/) 和 p1，Neon 在 16 題反轉都選對，16 題平手都不問。即使是 p1 四道歧義題，也花了 198,276 個 thinking tokens，占整批用量 43.1%。Neon 的選擇符合「只有能提高最優機會時才問」。由於合法選單把 PASS 列在首位，平手時選第一個選項也能產生相同紀錄。剩餘盲測沿用凍結設計，選單順序可另開實驗檢查。

## 資料與驗算範圍

- 依凍結順序取前四座完整塔。每題每模型一次，T1、question、ask。新包中有 64 份與上一包逐位元相同的紀錄，只計一次，另加 Neon 16 份。p0 的 80 份首答另計，20 場完整遊戲不納入比較。
- 主持人端以 [b8f645c](https://github.com/Chanchan132/magic-tower-llm-eval/tree/b8f645cd6bf15446637f2435bfad7bc1a2b52c1f/magic_tower_eval/rc7) 核對題庫、計畫、裁判和 81 項檔案校驗值。重播全部 80 份，核對同題提示摘要，重建報表與隨附摘要一致。窮舉重算 16 題各四種真值。無效提交 0，未觀測到工具事件。
- Neon 的逾時上限為 1,200 秒，其他模型為 900 秒，最長回覆 426.391 秒。耗時包含服務與網路延遲。Codex 取 reasoning_output_tokens，agy 取 thinking_tokens，跨 CLI 不直接換算費用。標籤與計量依日誌，不能獨立證明模型身分。
- 公開資料可核對彙總、圖表及 p0 的首答計數。p1 的逐題重播需要主持人保存的題庫和日誌。為保留盲測效力，這裡只發布彙總，與題庫驗收時的 2,304 場參考策略重播分列。

## English

[Interactive report](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/p1/) · [p1 totals](../../docs/rc7/p1/RC7-p1-all5-verified.csv) · [Choices by case type](../../docs/rc7/p1/RC7-all5-by-type.csv)

Five models answered the same 16 cases on four of the 24 private towers. All five chose correctly on both switch cases per tower. All passed on every certain case. On the four ambiguous cases, Astra and Helium asked about the gate four times each. Sol asked about the gate three times and the guard once. Hydrogen asked about the gate twice and passed twice. Neon passed four times. All three options scored equally on the controls.

This is a first-reply pilot with one observation per model and case. The 64 earlier replies count once, plus 16 new Neon replies. All 80 passed host-side replay checks. No invalid submissions or tool events were recorded. Neon had a 1,200-second timeout and the others had 900 seconds. All replies arrived within 427 seconds. Token counts follow each client's reporting conventions. Only aggregates are public. Full replay of private trials requires the host's bank and logs.

```sh
python -m unittest discover -s tests -p 'test_rc7_p1_public.py'
python -m scripts.update_archive --check
```
