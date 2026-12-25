# 黑塔重播室 · Black Tower Replay

[繁中播放器](index.html) · [English player](../en/replay/index.html) · [RC5 原始資料](../../reports/rc5-4259/) · [RC6 原始資料](../../reports/rc6-4259/)

這是種子 4259 的逐步重播器。六組模型各玩 A、B 兩塔，在 RC5 的 Hint、Hint+、Full 與 RC6 的 Menu-3、Effect 各留下一次實測。共 60 局、1,109 次提交。資料取自本版兩份公開指令集，保留無效指令與未通關紀錄。每個組合只跑過一次，不能從個案推算一般勝率。

[Neon 一次回溯改兩步](https://chanchan132.github.io/magic-tower-llm-eval/replay/?left=56&right=57&step=12) · [Two edits in one rewind](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=56&right=57&step=12)

IDs 0–49 keep the original cases. IDs 50–55 cover Neon RC5 and 56–59 cover Neon RC6.

## 從實驗頁進入

[RC5](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/) 選取任一成績格，即可從開局播放，或對照同一模型與塔別的另兩種提示。[RC6](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/) 展開模型列，可單看一局或並排播放 Menu-3 與 Effect。兩頁的精選片段會直接停在關鍵選擇。關閉視窗回到原表格，按右上角的 ↗ 可在新分頁開啟目前進度並分享網址。

The [RC5 matrix](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/) links each result to its opening and to the other two information settings. The [RC6 pairs](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/) offer individual runs and a synchronized comparison. Use ↗ to share the current step, or close the viewer to return to the same table.

## 從 8F 開始看

預設左右為 RC6 Effect 的 A 塔，先停在第 10 次提交。Astra 拿減傷，Sol 拿鑰匙。兩人有同樣的 30 HP，並且都能無傷通過 9F。Sol 此時的直走勝路已歸零，於 11F 輸入 `R8 C`。

1. 點右側「試改」，嘗試把 8F 換成 C。畫面會顯示改動後的資源、直走勝路數與一條可行的後續路線。關閉視窗回到原紀錄。
2. 點「回溯」查看 Sol 改選之後的狀態。點「終局」逐一查看兩人結局，或用最右的跳轉鍵直接到最後一次提交。
3. 點戰鬥文字看逐回合明細。把 10F、11F、12F、14F 固定為 C、B、A、A 時，8F 選 A 和 C 都以 34 HP 開戰。終王反擊力 19。選 A 最終減傷 16，Drug 讓每次反擊扣 4 HP，第 9 次即戰敗。選 C 最終減傷 17，每次反擊扣 3，承受 11 次後餘 1 HP。
4. 點上方標題換精選片段。點模型名稱可自選條件、塔與模型。播放時按空白鍵暫停，方向鍵逐步前後移動，Home 和 End 跳到兩端。滑桿上兩條色帶與左右兩側對應。

### 判讀界線

- 兩邊按提交序號對齊。一次 ASK 或一次無效輸出都算一次提交，不推進遊戲。每局最多回溯一次。先結束的一方保持終局畫面。畫面中的樓層指操作樓層，資源已包含自動結算。回溯顯示目標樓層，最終戰顯示 15F。人物、房間與動畫為示意，播放速度不代表模型耗時。
- 勝路是裁判知道全圖後，固定當時仍有效的前綴，計算不再回溯可通關的完整走法數。它能在模型仍然存活時歸零。這是事後判定，無法直接指出模型何時意識到問題。
- 「試改」以提交前狀態為準，可替換為當時合法的遊戲動作，包含可用的回溯。它只模擬這一步，再列出所有可行後續的數量和其中一例。提問不可在這裡替換或重抽。試算不會新增一次模型實測，也不會改變成績。8F 特例另提供固定後續的對照。
- 結局比較採用原裁判的最優定義。先要求通關，再比較相對於初達 11F 的自主改動和重走成本。保留直通勝路時最優解不可回頭。中止的局不會被補成戰敗，缺值顯示「—」。
- 公開資料包含解答，施測時請隔離重播器與模型工作目錄。

## Build & verify

The player has no network dependencies or inference calls. Serve the repository's `docs` directory, then visit `/replay/` or `/en/replay/`. For a portable file run the following commands from the repository root with Python 3.11 or newer.

```sh
python -m scripts.replay_export Magic-Tower-Replay.html
python -m unittest discover -s tests -p test_replay.py
```

The portable HTML includes both languages and all 60 recordings. For the Pages version, query parameters `left` and `right` are zero-based indices in the bundled run list. `step` is the submission number, with 0 representing the opening. `solo=1` shows only the left run. For example, `/replay/?left=0&right=10&step=11` compares the two Astra rewinds in RC5. The shared language picker transfers the selection.

### Rebuild evidence from the judge

The prebuilt `tapes.js` is sufficient to play and run the tests. To regenerate, use a separate checkout of the [RC6 prototype at 022251f](https://github.com/Chanchan132/magic-tower-llm-eval/tree/022251f7efadb90d97bb8fe035f6dd738e03cb3f), which also contains the RC5 engine. Run the following from the repository with this player.

```sh
git worktree add --detach ../rc6-engine 022251f7efadb90d97bb8fe035f6dd738e03cb3f
python -m scripts.replay_data ../rc6-engine
# Only to replace the generated data after reviewing a change
python -m scripts.replay_data ../rc6-engine --write
python -m scripts.update_archive
python -m scripts.update_archive --check
```

The builder checks the public command streams against traces and final scores. It exhaustively enumerates legal paths on seed 4259, including conditional EX offers, then indexes winning continuations by prefix. It verifies 100 winning paths for A and 103 for B. Each frame references one of 386 distinct pre-submission decision states. Cached moves exclude questions because the lab simulates game effects only. The judge restores the recorded prefix before any rewind and reapplies that choice. Scene controls, stats, combat breakdowns and alternative moves all work locally.
