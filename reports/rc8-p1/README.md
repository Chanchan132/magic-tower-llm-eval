# RC8 p1 · 昨日的決定

[四模型對照](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc8/#p1) · [互動報告](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-p1-T1-Four-models.html) · [PDF](../../docs/rc8/RC8-p1-T1-Four-models.pdf) · [彙總 CSV](../../docs/rc8/RC8-p1-T1-Four-models.csv) · [English](#english)

四個模型各從 11F 接手 12 局。**48 局都登頂，47 局達標，47 局完整最優。** 核心題 31/32 局最優，控制題 16/16 局最優。這批共用一張地圖，每個條件只測一次，無法據此排名。前史由主持人提供，[p0 的 30 局](../rc8-p0/) 另計。

| 模型 | 設定 | 登頂 | 達標 | 完整最優 | 核心配對兩局皆最優 | 原有委託保留件數 |
|---|---|---:|---:|---:|---:|---:|
| gpt-6.3-astra | max | 12/12 | 11/12 | 11/12 | 3/4 | 7/10 |
| gpt-6.2-sol | max | 12/12 | 12/12 | 12/12 | 4/4 | 8/10 |
| gemini-helium | xhigh | 12/12 | 12/12 | 12/12 | 4/4 | 8/10 |
| gemini-4-hydrogen | xhigh | 12/12 | 12/12 | 12/12 | 4/4 | 8/10 |

## 為什麼登頂仍會失分？

兩張卡都先求登頂和交付最多。件數相同時，保留卡優先保住原有委託，成本卡優先減少改動。達成這三項才算達標，滿足其餘順位與最短重走要求才算完整最優。成本卡下，換交有時是最優選擇，因此不能單看保留件數。

四個模型在 11 題的有效指令逐條相同。唯一分歧出現在兩份原有成果不同的前史中，Astra 對兩局送出相同的 11 條有效指令。這套走法只在其中一局最優。另一局第一步後仍有 7 條勝路能保住原成果，第二步後只剩 2 條勝路，兩條都會失去它。這只能描述該次選擇，無法判定動機或固定偏好。

## 如何核對資料

- `1.0-RC8-p1`、T1，凍結題本指紋前 12 碼為 `eff3bbb19702`。主持人已驗算兩批共 48 份不重複日誌，388 次回覆有 387 次有效，未記錄工具事件。重播核對內容一致性，無法獨立確認模型身分。
- CSV 每個模型有九列。計算總數只取 `subset=full`。也可將 `core` 和 `control` 相加。其他列是重疊的分組，勿重複加總。四組核心題各有兩局，只有兩局都最優才算配對成功。
- Codex CLI 每局取最後的累計值，agy CLI 加總回合增量。各介面回報欄位不同，推理量不宜跨平台排名或換算帳單。
- [裁判與主持人操作](../../benchmarks/v1.0-RC8/#p1-主持人版)提供本機驗算方式。題本、逐局解答與原始日誌不公開。公開檢查可核對彙總表與展示頁。

## English

[Compare four models](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc8/#p1) · [Aggregate CSV](../../docs/rc8/RC8-p1-T1-Four-models.csv) · [Chinese report](../../docs/rc8/RC8-p1-T1-Four-models.pdf)

All four models took over the same 12 histories and task conditions on floor 11. All 48 games won. Of those, 47 met the task and were fully optimal. The host supplied the histories. The single shared map and one trial per condition limit what we can infer about model preferences.

Both cards prioritize winning and the number of commissions delivered. They break ties differently. One favors preserving earlier work and the other favors fewer edits. The eight core games form four pairs, each with a shared history and two different cards. Each pair earns credit only if both runs are optimal. Four controls check whether to keep a winning route or repair it.

Astra used identical actions for two histories with different previous accomplishments. The actions were optimal in just one. In the other, seven winning paths could still keep the original commission after the first action. None could after the second.

The host verified 48 unique games against the frozen bank. Only aggregates are public. For totals, filter the CSV to `subset=full`. Other breakdowns overlap. Codex CLI reports cumulative usage per game and agy CLI reports turn increments. The counters do not support cross-provider rankings.
