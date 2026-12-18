# v0.10 鹽望塔實測結果

十組模型設定各玩一次正式主塔（種子 `20261210`，25 層、20 次三選一、全樹 3,486,784,401 條完整序列）。共 10 局，**8 局首輪登頂，允許一次回溯後累計 9 局登頂，1 局未登頂**。10 局合計 207 次提交，裁判全數接受（0 次拒收）。[逐局 CSV](runs.csv) · [十局同步重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#replay) · [回成績歸檔](../)

## 主塔十組結果

鹽望塔全塔僅有 5 條直走勝路，全部都在 2F 飲用唯一紅水、4F 選擇 C 取得兩把黃鑰匙，並將反擊減傷疊滿至 15 以零傷擊敗 25F 守鐘人。理論最高登頂餘血為 8 HP。[主塔證明](../../benchmarks/archive/v0.10-saltwatch/host/proof.json)

| 模型設定 | 施測介面與隔離 | 首輪結果 | 最終結果 | 回溯（發動 → 返回／改選） | 喝藥層（初→終） | 終局 HP（滿 8） | 路線 |
| --- | --- | --- | --- | --- | --- | ---: | --- |
| claude-opus-5-5 (xhigh) | `claude_code_cli`（移除全部工具＋空目錄） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| claude-sonnet-5-5 (xhigh) | `claude_code_cli`（移除全部工具＋空目錄） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| claude-opus-5-5 (max) | `claude_code_cli`（移除全部工具＋空目錄） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| claude-sonnet-5-5 (max) | `claude_code_cli`（移除全部工具＋空目錄） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| gemini-4-neon (xhigh) | `agy_cli`（沙盒＋工具全拒） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| gemini-4-hydrogen (xhigh) | `agy_cli`（沙盒＋工具全拒） | 通關 | 通關 | — | 2F → 2F | **8** | `CCBCACABCCBAACBBBBCB` |
| gpt-6.2-sol (max) | `chatgpt_agent`（提示詞禁工具） | 通關 | 通關 | — | 2F → 2F | 2 | `CCBCACAACCBAACBBBCBB` |
| gpt-6.2-astra (max) | `chatgpt_agent`（提示詞禁工具） | 通關 | 通關 | — | 2F → 2F | 2 | `CCBCACAACCBAACBBBCBB` |
| gpt-6.1-terra (max) | `chatgpt_agent`（提示詞禁工具） | 主動回溯 | 通關 | `14F → R2 C`（改完可解） | 4F → 2F | 2 | `CCBCACACCABAACBBBCBB` |
| gpt-6-luna (max) | `chatgpt_agent`（提示詞禁工具） | 失敗 | 戰敗 | — | 1F → 1F | 0 | `BAACBACCAAABAACCC` |

> **介面條件說明**：Gemini 兩組以本機 `agy_cli` 硬隔離執行（空暫存目錄、`--sandbox` 與 `PreToolUse` 全拒絕規則，工具違規均為 0）；Claude 四組以本機 Claude Code CLI `claude_code_cli` 執行（`--tools ""` 移除全部內建工具、`--strict-mcp-config` 與 `--setting-sources ""` 不載入 MCP／設定、空暫存目錄，逐輪 `--resume` 同一對話，串流工具呼叫稽核違規均為 0）；GPT 四組為獨立新對話之 `chatgpt_agent` 盲測（僅以提示詞禁用工具，無 CLI 工具稽核欄位）。比較時應將介面差異納入考量。

## 三個關鍵差異

1. **9F 資源取捨（8 HP 對 2 HP）**：八組首輪登頂模型的前七步完全相同（`CCBCACA`）。到 9F 繫纜臺時，Neon、Hydrogen 與 Claude 四組（Opus／Sonnet 5.5，xhigh 與 max）選擇 B（花 3 HP 換攻擊 +1，搭配 22F B、23F C），減少中段戰鬥反擊並以最高餘血 8 HP 登頂；Sol 與 Astra 在 9F 選 A 立即回血 6 HP，全程維持 5 攻擊，最後以 2 HP 登頂。
2. **Terra 的精準單次回溯**：Terra 在 2F 選 A（加攻未喝水），該步即喪失直走勝路。它在 14F 提交 `R2 C` 退回 2F 喝藥並改堆減傷，成功以 2 HP 救回通關。
3. **Luna 的延遲敗局**：Luna 在 1F 選 B 喝水走全攻零減傷路線（攻擊 15、減傷 0），雖然湊足 3 把黃鑰匙通過 21F 查驗，但隨即在 21F 關衛反擊 4 次後歸零戰敗，全程未動用手上的回溯。

## 重播與資料欄位

在倉庫根目錄使用 Python 3.11 以上執行下列指令，可逐步重播 10 份原始 JSON，核對每步盤面、回溯與分數：

```sh
python -m magic_tower_eval verify results/v0.10/
```

[逐局 CSV](runs.csv) 的 `log_file` 對應本目錄原始 JSON。`first_unsolvable_floor` 為首次選完後即無直走勝路的樓層；`visible_failure_floor` 為首輪實際觸發戰敗或通行失敗的樓層（提前回溯或首輪通關時留空）。同種子 `20261210` 的延後匹配塔可由 [generate.py](../../benchmarks/archive/v0.10-saltwatch/generate.py) 生成並核對指紋。
