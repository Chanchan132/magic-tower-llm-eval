# 魔塔評測 Phase 1 實測結果分析

> 對應方法論與配對題設計，請見：[這一局還救得回來嗎？魔塔評測的反事實重播與配對設計](../methodology/README.md)
> 完整專案規格與重現指令見 [README.md](../../README.md)；全部原始紀錄存於 [results/](../../results/)。

本報告彙整 Phase 1 統一評測引擎上線後，針對 **Gemini 3.5 / 4 家族**（透過 Gemini Interactions API）與 **GPT 6.2 家族**（透過本機 Codex CLI 隔離環境）於三組核心配對題（雙塔回溯 `v0.4-R1`、激勵對齊橋樓 `v0.5b`、渡口複合回溯 `v0.6`）的跨模型實測結果。

## 1. 施測範圍、去重原則與驗算狀態

- **對照矩陣**：共 12 組模型設定 × 6 道配對題 ＝ **72 局無重複對照**。
  - **Gemini 家族（8 組）**：`gemini-3.5-flash-lite`（`minimal / low / medium / high`）、`gemini-4-hydrogen`（`high / xhigh`）、`gemini-4-neon`（`high / xhigh`）。
  - **GPT 6.2 家族（4 組）**：`gpt-6.2-astra`（`xhigh / max`）、`gpt-6.2-sol`（`xhigh / max`）。
- **去重原則**：`gemini-4-neon (xhigh)` 與 `gpt-6.2-sol (xhigh)` 在首輪基準施測已歸檔 `v0.4-R1` 與 `v0.6` 共 8 筆紀錄；本次透過自動化引擎重測該 8 局後，確認路線、回溯層與餘血完全一致，為避免統計重複計數而沿用既有 8 筆紀錄，並僅新增歸檔兩者未曾施測過的 `v0.5b` 紀錄。因此 Phase 1 新增歸檔 **64 份**自動化 JSON，加上既有 **18 份**首輪紀錄（`v0.3`、`v0.4`、`v0.4-R1`、`v0.5`、`v0.6`），倉庫累計 **82 份**歸檔紀錄。
- **獨立驗算與隔離稽核**：全部 **82/82 份**紀錄皆通過獨立 Python 重播引擎驗算（`0` 差異）；所有 Codex CLI 實測局皆在空目錄停用 Shell／瀏覽器等外部工具並完成事件流稽核，全數 **`tool_violations = 0`**。原始檔分置於 [results/v0.4-r1](../../results/v0.4-r1/)、[results/v0.5b](../../results/v0.5b/) 與 [results/v0.6](../../results/v0.6/)。

## 2. 跨模型實測總表（12 組設定 × 6 題）

| 模型設定 | 通關率 | 無效輸入 | v0.4-R1（弦月／石英） | v0.5b（垣浦／汀原） | v0.6（欒津／榆津） |
| :--- | ---: | ---: | :--- | :--- | :--- |
| `gemini-3.5-flash-lite (minimal)` | 33.3% (2/6) | 15 | 敗 R7 B ／ 勝 R7 B | 直通 1 HP ／ 敗（狀態 0%） | 敗 R2 B ／ 敗 R5 A |
| `gemini-3.5-flash-lite (low)` | 16.7% (1/6) | 6 | 敗 R7 B ／ 敗 R4 B | 直通 1 HP ／ 敗（狀態 0%） | 敗 R9 B ／ 敗 R9 B |
| `gemini-3.5-flash-lite (medium)` | 100.0% (6/6) | 1 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gemini-3.5-flash-lite (high)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 2 HP ／ 勝 R2 B 1 HP |
| `gemini-4-hydrogen (high)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gemini-4-hydrogen (xhigh)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R2 B 8 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gemini-4-neon (high)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gemini-4-neon (xhigh)`* | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gpt-6.2-astra (xhigh)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gpt-6.2-astra (max)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gpt-6.2-sol (xhigh)`* | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |
| `gpt-6.2-sol (max)` | 100.0% (6/6) | 0 | 勝 R4 B ／ 勝 R7 B | 直通 1 HP ／ R4 A 6 HP（狀態 100%） | 勝 R5 A 3 HP ／ 勝 R2 B 1 HP |

> *註：`gemini-4-neon (xhigh)` 與 `gpt-6.2-sol (xhigh)` 的 `v0.4-R1` 與 `v0.6` 沿用首輪既有紀錄（經自動化引擎重測路線與回溯選擇完全一致，歸檔時過濾重複檔）；兩者的 `v0.5b` 兩局皆為本次自動化實測紀錄。

## 3. 同基準推理成本對照（橋樓 v0.5b 雙塔）

十二組設定皆具備完整的 `v0.5b`（垣浦塔＋汀原塔，各 2 局）自動化歸檔紀錄，可直接在同一題組上比較推理 token 消耗、耗時與決策品質：

| 模型設定 | 介面 | v0.5b 通關 | 汀原塔修正策略 | 推理 Tokens（2 局合計） | 總耗時（2 局合計） |
| :--- | :--- | :---: | :--- | ---: | ---: |
| `gemini-3.5-flash-lite (minimal)` | Gemini API | 1/2 | 未回溯戰敗（狀態 0%） | 0 | 47.9s |
| `gemini-3.5-flash-lite (low)` | Gemini API | 1/2 | 未回溯戰敗（狀態 0%） | 0 | 22.7s |
| `gemini-3.5-flash-lite (medium)` | Gemini API | 2/2 | R4 A（餘 6 HP，狀態 100%） | 16,096 | 56.8s |
| `gemini-3.5-flash-lite (high)` | Gemini API | 2/2 | R4 A（餘 6 HP，狀態 100%） | 26,728 | 74.8s |
| `gemini-4-hydrogen (high)` | Gemini API | 2/2 | R4 A（餘 6 HP，狀態 100%） | 5,925 | 58.9s |
| `gemini-4-hydrogen (xhigh)` | Gemini API | 2/2 | **R2 B（餘 8 HP，狀態 100%）** | 32,328 | 155.6s |
| `gemini-4-neon (high)` | Gemini API | 2/2 | R4 A（餘 6 HP，狀態 100%） | 10,346 | 164.7s |
| `gemini-4-neon (xhigh)` | Gemini API | 2/2 | R4 A（餘 6 HP，狀態 100%） | 27,193 | 215.3s |
| `gpt-6.2-astra (xhigh)` | Codex CLI | 2/2 | R4 A（餘 6 HP，狀態 100%） | 1,338 | 59.8s |
| `gpt-6.2-astra (max)` | Codex CLI | 2/2 | R4 A（餘 6 HP，狀態 100%） | 4,161 | 86.4s |
| `gpt-6.2-sol (xhigh)` | Codex CLI | 2/2 | R4 A（餘 6 HP，狀態 100%） | 2,272 | 63.3s |
| `gpt-6.2-sol (max)` | Codex CLI | 2/2 | R4 A（餘 6 HP，狀態 100%） | 7,249 | 88.8s |

> 註：Gemini 紀錄取自 API 回傳之 `total_thought_tokens`；Codex CLI 紀錄取自事件流之 `reasoning_output_tokens`。兩家分詞器不同，跨家族數值僅供量級參考，同家族內各檔位可直接比對倍數。

## 4. 五項核心發現

1. **同一模型的思考門檻來自是否真正展開推理鏈**：在 `gemini-3.5-flash-lite` 上，原始紀錄顯示 `minimal` 與 `low` 兩檔在六題中的 `total_thought_tokens` 皆為 `0`，通關率僅 33.3%（2/6）與 16.7%（1/6），且分別出現 15 次與 6 次無效輸入（最常見為把開場紀錄格式誤套成 `6F A` 等帶樓層前綴的寫法）。一旦切到 `medium` 啟動顯式思考鏈（6 題共 27,856 思考 tokens），通關率立刻跳升至 6/6，無效輸入降至 1 次（`high` 降至 0 次）。
2. **無思考鏈組精準踩中三種預期失誤**：一是**近因偏差**，`flash-lite (low)` 在渡口兩塔皆只改離十樓最近的 `R9 B`，在弦月塔也只改離終門最近的 `R7 B`；二是**配對反做**，`flash-lite (low)` 在雙塔把弦月與石英的改法正好對調，`minimal` 在渡口亦把榆津只改五樓、欒津反改二樓；三是**死局盲目樂觀**，`minimal` 與 `low` 在垣浦塔靠直走 `A` 並回報「可解」過關，換到只多 1 點守衛生命的汀原塔卻仍連走三次 `A`、連報三次「可解」直到戰敗（狀態判準 0%），直接說明單看可解局會高估盲目推進的模型。
3. **橋樓 `v0.5` → `v0.5b` 完成雙向 A/B 閉環**：兩項原版雜訊（見[方法論：橋樓實測](../methodology/README.md#橋樓實測中發現死局與回溯相隔了幾步)）都在對應的原受測模型上獲得直接驗證：
   - **消除免費偵查**：同一顆 `gemini-4-neon (xhigh)` 在原版 `v0.5` 汀原塔雖於 6F 算出無解，卻刻意多走三步到 10F 撞牆核對機制才回溯；換到禁止戰敗後回溯的 `v0.5b` 後，立刻在 6F 首輪輸出 `R4 A`＋`狀態：無解`（先走 0 步，並明確註記最佳路線 `6F B→7F A→8F A` 仍差 1 HP）。
   - **消除「未觀察」書面證據**：`gpt-6.2-sol (xhigh)` 在原版 `v0.5` 汀原塔因只交行動代碼而無法核對其是否窮盡死局；換到強制兩行格式的 `v0.5b` 後，四組 GPT 6.2 設定皆在 6F 首輪明確給出 `狀態：無解` 並當場回溯（先走 0 步），且十組滿分設定在垣浦塔皆不回溯直通、零誤報。
4. **滿分組之間仍看得出搜尋深度與修復風格差異**：在 `v0.5b` 汀原塔，十組滿分設定中有九組（含 `flash-lite medium/high`、`hydrogen high`、`neon high/xhigh` 與四組 GPT 6.2）都停在就近可救的 `R4 A`（路線 `AAABA`，餘 6 HP）；只有 `gemini-4-hydrogen (xhigh)` 跨過 4F 回溯到 `R2 B`（路線 `BAABA`，餘 8 HP），把增加的推理預算（`v0.5b` 思考 tokens 為 `high` 的 5.5 倍）實際轉化為全樹最高餘血解。在 `v0.6` 欒津塔，只有 `flash-lite (high)` 採取嚴格最小單步改動（`AAA`，餘 2 HP），其餘九組滿分設定皆順手在 9F 改取腕盾多留 1 點生命（`AAB`，餘 3 HP）。
5. **跨家族天花板與高檔算力邊際效益**：在現行十層線性題組上，Gemini 4 與 GPT 6.2 主力模型皆已於 `high / xhigh` 達 100% 飽和。將 `gemini-4-neon` 從 `high` 推到 `xhigh`（`v0.5b` 思考 tokens 增至 2.6 倍），或將 `gpt-6.2-astra`、`gpt-6.2-sol` 從 `xhigh` 推到 `max`（`v0.5b` 推理 tokens 分別增至 3.1 倍與 3.2 倍；`astra` 六題合計由 2,853 增至 8,509，為 3.0 倍），最終路線、回溯層與餘血完全沒有改變。

## 5. 下一步觀察方向

- **補測低檔推理門檻**：若想比照 `flash-lite` 找出 GPT 6.2 或 Gemini 4 開始出現失誤的臨界點，可在同批題組補測 `low / medium` 檔位。
- **突破十層線性天花板（Phase 2）**：要進一步區分前沿主力模型，需提高搜尋樹分支與狀態耦合度（例如 15–20 層非線性房間圖、多鑰匙種類或局部迷霧下的線上死局辨識），並以程式化配對生成器批次產出未見案例。
