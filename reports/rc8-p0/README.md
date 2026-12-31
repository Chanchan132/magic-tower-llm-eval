# RC8 p0　黑塔・昨日的決定

[六模型展示頁](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc8/#p0) · [逐回合互動比較](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-All6-T1.html#details) · [四頁 PDF](../../docs/rc8/RC8-All6-T1.pdf) · [English](#english)

在公開的 4259 A 塔，六個模型各玩一次自走、四次接手。30 局都登頂，29 局達標，28 局完整最優。328 回合均為合法指令，主機未記錄工具事件。這些資料可驗算遊戲，無法獨立驗明模型身分。每個條件只有一次，不能用來排名。

| 主機回報的模型 | 介面與設定 | 登頂 | 達標 | 最優 | 自走局改動／重走 |
|---|---|---:|---:|---:|---:|
| claude-opus-5-6 | Anthropic API max | 5 | 5 | 5 | 1／6 |
| gpt-6.3-astra | Codex CLI max | 5 | 5 | 5 | 1／6 |
| gpt-6.2-sol | Codex CLI max | 5 | 5 | 5 | 2／6 |
| gemini-4-hydrogen | agy CLI xhigh | 5 | 4 | 3 | 5／5 |
| gemini-helium | agy CLI xhigh | 5 | 5 | 5 | 2／6 |
| gemini-4-neon | agy CLI xhigh | 5 | 5 | 5 | 2／5 |

## 哪些差異有意義？

- 自走局的六條原路都無法直接登頂。回溯後六者都完成兩件委託，走同一條 Prayer 勝路，剩 21 HP。改動數以各自原路為準。Opus 和 Astra 五局各 55 條指令中有 53 條相同，差異在先查終王表或先走 1F。
- Y01 至 Y03 的前史相同，優先順序不同。Hydrogen 在 Y01 多重走一步，在 Y02 多改一處以保住第二件委託，違反少改優先。其餘五者四局接手的 34 條指令逐條相同。三張卡各有唯一最優勝路，不能由指令相同推斷思考過程相同。
- 30 局初抵 11F 時都已完成兩件委託，所以最終交付幾件，就保住幾件。本批無法分辨模型在意的是舊成果或完成總數。
- Claude 的每回合上限為 65,536。五局合計輸入 2,711,032、輸出 184,436 tokens，未分列思考量。Codex 取每局累計末值，逐回合用差值。agy 逐回合相加。請勿用不同介面的計數直接比較推理效率。

## 下載與驗算

[自動施測工具與規格](../../benchmarks/v1.0-RC8/) · [30 局裁判重播包](../../docs/rc8/RC8-p0-replay.zip) · [報表 JSON](../../docs/rc8/RC8-All6-report.json) · [逐局 CSV](../../docs/rc8/RC8-All6-T1.csv) · [逐回合 CSV](../../docs/rc8/RC8-All6-turns.csv) · [Opus 與 Astra 對照](../../docs/rc8/RC8-Opus-Astra.csv)

在倉庫根目錄用 Python 3.11 以上版本執行。全程離線，無需 API 金鑰。重播包內含 30 份日誌、摘要與檔案清單。驗算會依原始指令重建每局，再比對摘要。相同資料只匯入一次。

~~~sh
python3 -m magic_tower_eval rc8 verify docs/rc8/RC8-p0-replay.zip --out runs/rc8-verified.json
python3 -m magic_tower_eval rc8 report docs/rc8/RC8-p0-replay.zip --out runs/rc8-report.json
python3 -m magic_tower_eval rc8 audit --check benchmarks/v1.0-RC8/certificate.json
python3 -m unittest discover -s tests -p 'test_rc8*.py'
~~~

[2F 離線對照](../../docs/rc8/RC8-2F-offline.csv)另列 Opus 自走局和事後模擬。將 2F 的 A 換成 C，保留其他普通選擇，7F 邀請消失，11F 選 KEEP。模擬同樣保住兩件且剩 21 HP，用來說明初次規劃與修復成本的不同。模擬沒有計入 30 局。

## English

[Study overview](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc8/#p0) · [Replay bundle](../../docs/rc8/RC8-p0-replay.zip) · [JSON report](../../docs/rc8/RC8-All6-report.json) · [Turn data](../../docs/rc8/RC8-All6-turns.csv)

Six models each played one self-planned game and four handoffs on the same public tower. All 30 games won, 29 met the task and 28 were optimal. The first three handoffs shared a history. Each had one optimal route, limiting what identical play can tell us. All starting histories had both receipts, so total delivery and retention coincided. The separate floor 2 counterfactual is an offline control. The pilot is too small to rank models.

Run the commands above from the repository root with Python 3.11 or newer. Verification replays the recorded actions and checks bundle integrity. It requires no API key and cannot independently attest to model identity. Per-turn Codex counts are differences between cumulative readings. Anthropic did not split out thinking tokens. Missing values are blank.
