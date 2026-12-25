# RC5 4259 · EX 少 1 點，哪一種計畫還有救？

[互動案例](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/#ex-balance) · [English](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/#ex-balance) · [30 局原始指令](../runs.json)

每局僅有一個 EX 能生效。將 Prayer 的減傷由 +4 改成 +3、Drug 的攻擊由 +8 改成 +7、Barrier 的攻擊由 +9 改成 +8，保留觸發條件、代價及終王。這是事後的裁判試算，沒有重新向模型出題。Hint+ 補充的提示只影響模型所見的文字，和 Hint 共用同一裁判。

| 固定什麼 | 允許改什麼 | A | B |
|---|---|---:|---:|
| 原 28 勝局的最終路線 | 無 | 1/11 | 0/17 |
| 原勝局初抵 11F 前的計畫、回溯目標及改選指令 | 在 11F 立即使用該指令，窮舉之後的選擇。計有解局數 | 11/11 | 13/17 |
| 只固定題目 | 從 1F 重選。計原增益與減弱後的勝路數 | 100 → 20 | 103 → 32 |

28 筆紀錄共有 13 條不同的最終路線（含塔別）。第一列用減弱後的數值重播實際勝路。第二列逐局確認舊開局仍能合法抵達 11F，重放回溯及替代行動後，找出任何能贏的後續。這兩列未納入原先就沒贏的 8 局。第三列的單位是路線，兩座塔在原版就沒有全程拒絕 EX 的勝路。

唯一沿原路通關的是 Neon 在 Hint+ 的 A 塔。Prayer 加成降至 3，總減傷仍達 19，終王 48 次反擊都不扣血，剩 21 HP。這是新增六局後改變的結論。

- [cases.csv](cases.csv) 逐局對照。cost_if_* 是指定能力下的最少自願改動數／同改動數最短重走步數。optimal_ex 保留原版所有並列最佳修法的能力，與實際最終持有的 ex 可以不同。空欄表示未試算。
- [alternatives.csv](alternatives.csv) 逐一重播各能力的最優指令。若有多條同成本路線，列出其中餘血最高者。
- [ex-decisions.csv](ex-decisions.csv) 在每次已接受指令的邀請位置，計算當下選 Y 或 N 後不再回溯的勝路數。已無路可走的盤面，兩者都是 0。
- [weaker.csv](weaker.csv) 記錄 28 局原勝路的王戰。base 與 minus1 的 hp 為入戰血量，counter_count 是擊殺前須承受的反擊數，survival_margin 是假設能打到最後的理論餘裕，可為負。weak_wins_same_rewind 固定整個回溯指令，weak_wins_same_floor 只固定退回的位置並允許其他合法改選。表中有解不代表模型一定會找到。

## 重現

在 main 根目錄使用 Python 3.11 以上版本。以獨立 worktree 取得含 RC5 裁判的指定版本，程式逐筆驗證公開指令的校驗碼。裁判只在記憶體裡替換增益。輸出至新目錄可保留原表供比對。

```sh
git fetch origin codex/rc6-prototype
git worktree add --detach ../tower-p0 022251f7efadb90d97bb8fe035f6dd738e03cb3f
PYTHONPATH=../tower-p0 python reports/rc5-4259/ex/analysis.py ../check-4259
```
