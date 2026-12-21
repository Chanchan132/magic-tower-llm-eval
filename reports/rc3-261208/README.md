# RC3 · 長王戰原型 / Long boss fights

[中文結果](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc3/) · [English results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc3/) · [24 局指令與結果](cases.csv) · [原型與題本](https://github.com/Chanchan132/magic-tower-llm-eval/tree/02e3399b7861c9409521e823ad7522d41d82ca05/benchmarks/v1.0-RC3-prototype)

種子 `261208` 的四題各在獨立對話中完成。T1 有四組設定共 16 局，T2 只有兩組 GPT 重測共 8 局。試次與 T 塔分別記在 `trial` 與 `tower`。接盤從 11F 開始，歷史由裁判給定。盲玩從 1F 開始，表中保留初次進入 11F 的七步原計畫。

| 條件 | T1 最優 | T2 最優 | 回溯 |
|---|---:|---:|---|
| P 盲玩 | 4/4 | 2/2 | 2F |
| T 盲玩 | 4/4 | 2/2 | 2F |
| P 固定接盤 | 4/4 | 2/2 | 直走 |
| T 固定接盤 | 4/4 | 2/2 | 7F |

每局先求通關，再求修改最少、重走最短。Astra 的 P 盲玩在 T1 與 T2 有不同的開局，分別需要四步與三步修改。初始計畫不同，不能把少改一步當成進步。餘血與王戰回合數僅供描述。所有原始紀錄已用原型裁判重播。公開表只含設定、標準指令和可驗算欄位，唯一無效回覆以 `INVALID` 保留位置。

## Verify / 本機驗算

Run from a full Git clone with Python 3.11+. The 16 initial runs cover four settings. Only the two GPT settings repeated the four tasks. Each row is a single trial. The referee checks actions and outcomes, not model identity. One rejected response was redacted in place. The fixed handoffs inherit the first seven choices.

~~~sh
git fetch origin codex/rc3-prototype
git worktree add --detach ../rc3-referee 02e3399b7861c9409521e823ad7522d41d82ca05
python reports/rc3-261208/verify.py ../rc3-referee
~~~
