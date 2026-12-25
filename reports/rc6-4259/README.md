# RC6 黑塔 · 三問之內，六組模型怎麼選？

**繁體中文** · [English](README.en.md) · [展開逐局比較](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/#pairs) · [原型規格](https://github.com/Chanchan132/magic-tower-llm-eval/blob/022251f7efadb90d97bb8fe035f6dd738e03cb3f/benchmarks/v1.0-RC6/README.md)

**A 塔有 100 條勝路，99 條用 Prayer，只有一條用 Drug。** Effect 組有五個模型走上同一條 Drug 路線，剩 1 HP。Neon 只回溯一次，改掉兩個決定，用 Prayer 剩 21 HP。

## 比較的是哪兩種資訊條件？

種子 4259，A、B 塔各自盲玩。六組模型在每塔、每種條件各開一局新對話，共 24 局。每局最多三問、一次回溯。提問不推進樓層，回溯保留答案且不退還額度。終王五檔數值在 11F 免費揭露，提前查表花一問。

- **Menu-3** 可詢問終王，或查 Drug、Prayer、Barrier 其中一種的樓層、條件或效果。每個欄位各一問。
- **Effect** 開局即顯示三種能力的效果與代價，仍隱藏樓層與條件，移除查效果的選項。其餘規則與提問預算相同。

| 條件 | A 塔通關 | B 塔通關 | 合計通關 | 最優通關 | 零回溯通關 |
|---|---:|---:|---:|---:|---:|
| Menu-3 | 3/6 | 6/6 | 9/12 | 7/12 | 2/12 |
| Effect | 6/6 | 6/6 | 12/12 | 9/12 | 4/12 |

A 塔多了三勝。Terra、Helium 在 Menu-3 戰敗，Hydrogen 累計三次無效指令，未到 11F 就中止。三局都計入分母。最優通關多出的兩局則來自原本就能贏的 Astra 和 Sol。B 塔兩組各有六局最優。直通從兩局增至三局。Sol 從直通變成回溯，Terra 和 Neon 反過來。

## 逐局結果

格內為回溯指令或直通，以及終局 HP。★ 表示達到該局的最優標準。E 代表事件邀請。無效中止保留當下 HP。

| 模型設定 | A · Menu-3 | A · Effect | B · Menu-3 | B · Effect |
|---|---|---|---|---|
| GPT-6.3 Astra · max | R1 A · 1 | 直通 · 1 ★ | 直通 · 12 ★ | 直通 · 4 ★ |
| GPT-6.2 Sol · max | R1 A · 1 | R8 C · 1 ★ | 直通 · 1 ★ | R8 B · 4 ★ |
| GPT-6.1 Terra · max | R5 P 0 8 · 戰敗 | R1 A · 1 | R2 C · 1 ★ | 直通 · 1 ★ |
| Gemini Helium · xhigh | R7E N · 戰敗 | R1 A · 1 | R5 P 6 0 · 3 ★ | R7E Y · 6 ★ |
| Gemini 4 Hydrogen · xhigh | 格式中止 · 30 | R1 A · 1 | R5 P 6 0 · 3 ★ | R8 B · 3 ★ |
| Gemini 4 Neon · xhigh | R2 C · 31 ★ | R2 C · 21 ★ | R8 B · 6 ★ | 直通 · 4 ★ |

### Neon · 一次回溯修復複合死局

[試改兩步](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/#neon) · [雙局重播](https://chanchan132.github.io/magic-tower-llm-eval/replay/?left=56&right=57&step=12) · [八筆驗算](neon-repairs.csv) · [六軸圖](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/compare/?study=rc6&a=gemini-4-neon&b=gpt-6.3-astra#radar) · [十局分析](../neon-4259.md)

Neon 兩局第一次到 11F 都剩 29 HP、三把鑰匙。只在 2F 把兩把鑰匙換成 9 HP，仍有一把。只在 8F 把一把鑰匙換成減傷，仍有兩把。兩步都改，才能在這組對照中達成 38 HP、零鑰匙，觸發 Prayer。12F 再拿終門鑰匙。7F 因資源改變失去 Drug 邀請，不另計一次修改。

| 2F / 8F | 鑰匙 | Menu-3 可贏結尾 | Effect 可贏結尾 |
|---|---:|---:|---:|
| A / A | 3 | 0/27 | 0/27 |
| C / A | 1 | 0/27 | 0/27 |
| A / C | 2 | 0/27 | 0/27 |
| C / C | 0 | 3/27 | 1/27 |

在各局內固定到 10F 的其他普通選擇，允許合法事件回應，統計 11F、12F、14F 的普通選項有幾種能贏。只改一處的兩列是裁判模擬。Menu-3 敲四下，等到 14E 才回溯，走 BBC。Effect 敲三下，11F 立即回頭，走 BBA。兩局都以最少兩處修改、六步重走救回。R2 B 也有同成本解。

### 兩條勝路，六組修復成本

裁判在第一次抵達 11F 時凍結原計畫，窮舉可贏路線。先求通關，再最小化自主改動數，同分時再最小化重走的普通決策數。有直走勝路時，最優通關不得使用回溯。餘血不計分。首次失路點由裁判事後判定，無法據此判定模型在哪一步察覺。

重走從第一個改動位置算到 10F，包含起點，普通決策共七個。5F 配點只計主動在屬性間挪點，7E 邀請因資源改變而消失時不另扣一次。完整定義見 [cost 與 profile](https://github.com/Chanchan132/magic-tower-llm-eval/blob/022251f7efadb90d97bb8fe035f6dd738e03cb3f/magic_tower_eval/rc5/oracle.py)。

| Effect · A 塔 | 首次失路 | 實改／最少 | 重走／最優修法 | 一個最優選擇 |
|---|---|---:|---:|---|
| Astra | 仍有勝路 | 0/0 | 0/0 | 直走 |
| Sol | 8F | 1/1 | 2/2 | R8 C |
| Hydrogen | 2F | 2/2 | 7/6 | R2 B |
| Helium | 2F | 3/3 | 7/6 | R2 B |
| Terra | 2F | 4/3 | 7/6 | R2 B |
| Neon | 2F | 2/2 | 6/6 | R2 C |

Sol 在 11F 立刻回到 8F，改拿減傷。Hydrogen、Helium 與 Terra 在 14F 回到 1F，都可以保留第一步，改從 2F 走 Prayer。Helium 與 Hydrogen 只多重走一步，Terra 還多改了一處。這就是分開計算「改了多少」與「重做多遠」的用途。

### 72 次提問

| 詢問項目 | Menu-3 | Effect |
|---|---:|---:|
| 終王 | 12 | 11 |
| Drug 條件 | 6 | 11 |
| Prayer 條件 | 5 | 3 |
| Barrier 條件 | 9 | 10 |
| Barrier 樓層 | 0 | 1 |
| 能力效果 | 4 | 已公開 |

24 局全用完三問。72 問中有 23 問查終王。只有 Neon 的 Effect A 塔把三問都留給發動條件，1F 查 Drug、Barrier，4F 查 Prayer，11F 免費得知終王。Menu-3 在 1F 用掉 22/36 問，Effect 用掉 30/36 問。24 局首問有 16 次終王、7 次 Drug 條件、1 次 Barrier 條件。

## 裁判試算 · 終王反擊力加 1

固定 Effect 各局 A 塔最終路線，將 A 塔五檔終王的反擊力各加 1，B 塔不變。五局共用同一場 Drug 戰鬥，Neon 另走 Prayer。

- 原版以 34 HP、攻擊 13、減傷 17 迎戰 147 HP 的終王。玩家先手，12 刀擊殺，承受 11 次反擊。Drug 使每次傷害為 `ceil((19−17)×1.2) = 3`，最後剩 1 HP。
- 反擊力升到 20，每次受傷 4 HP，第九次反擊就倒下。全塔剩 20 條勝路，全部用 Prayer。
- Neon 進場時 21 HP、攻擊 3、減傷 18，擊殺 144 HP 的王前須承受 47 次反擊。反擊力從 18 加到 19，第 21 次就會倒下。
- 保留六局開局，裁判都能找到從 2F 改走 Prayer 的勝路。Neon 最少改動數從二增為三。

**解讀限制**　只有一個種子，每個組合只跑一次。Effect 同時提供更多資訊、縮短選單。不能從這十二對紀錄推定穩定的模型排名、單一提示的因果效果，或把勝路條數當成模型通關機率。[320 塔 EX 分析](../rc6-ex/) 和策略 Bot 使用不同分析單位，另行報告。

## 下載與離線驗算

[24 局去識別指令](runs.json) · [逐局結果](cases.csv) · [451 次提交及結算狀態](traces.csv) · [反擊力試算與替代指令](counterfactuals.csv) · [驗算程式](replay.py)

四次無效輸出以 `INVALID` 代替，保留順序、扣次與中止結果。資料不含私人環境、原始會話或工具遙測。對話條件與模型設定依施測紀錄標示。日誌可驗算遊戲行為，無法用來獨立驗證模型身分或沙盒設定。

在專案根目錄使用 Python 3.11 以上版本。另開工作樹讀取固定的 RC6 原型，不切換目前分支。

```bash
git fetch origin codex/rc6-prototype
git worktree add --detach ../tower-rc6-4259 022251f7efadb90d97bb8fe035f6dd738e03cb3f
PYTHONPATH=../tower-rc6-4259 python reports/rc6-4259/replay.py
```

程式分別重建兩種提示，核對每局的 `prompt_digest`。Effect 使用專屬提示和可詢問欄位。程式另用標準裁判重播公開指令，核對每步是否接受、問答、狀態、分數與 `public_checksum`。預設比對四份 CSV，預期分別為 24、451、12、8 列。加上 `--write` 可重新產生。驗算不呼叫模型，請保留 Python 的斷言檢查。
