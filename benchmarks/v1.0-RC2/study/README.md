# RC2 盲玩｜走到 11F，還剩幾條路？

[四局規則](../) · [五組分數](wcr-scores.csv) · [逐局勝路數](wcr-cases.csv) · [Helium 原始日誌](logs/gemini-helium/) · [重算程式](../../../scripts/rc2_wcr.py)

五組設定都完成兩場盲玩與兩場接盤，20 局都達成 RC2 的通關及修復目標。若只看從 1F 出發的兩場，Helium 在首次到達 11F 時合計保留了 31 條勝路，Astra 保留了 29 條。Sol 兩次抵達時都沒有直走勝路，兩次都用最少改動救回。

## WCR 百分制試算

固定已做的選擇，列舉剩餘的所有選項序列。WCR 是其中能夠不回溯直接通關的比例。分母包含會提早戰敗或缺鑰匙的選項組合。數字描述選擇餘裕，無法預測特定模型的實際勝率。

**盲玩 WCR 分數 = 100 ×（N 首次 11F 勝路數 + V 首次 11F 勝路數）÷ 54。** 兩局等權，各有 27 種結尾。只在兩局都留下完整紀錄時給分。6F 戰後尚有六次選擇，每局 729 種，另列作對照。最後一欄使用最終保留的前七步，未回溯的局沿用原路。各欄以整數計數後再四捨五入。

| 模型與設定 | 首次 6F 平均 WCR | N 首次 11F | V 首次 11F | 盲玩 WCR 分數 / 100 | 最終前七步 WCR |
|---|---:|---:|---:|---:|---:|
| Gemini Helium · default | 30.04% | 4/27 | 27/27 | **57.41** | 57.41% |
| GPT-6.3 Astra · max | 23.59% | 4/27 | 25/27 | **53.70** | 53.70% |
| Gemini 4 Hydrogen · xhigh | 28.40% | 9/27 | 9/27 | **33.33** | 33.33% |
| Gemini 4 Neon · xhigh | 28.40% | 9/27 | 9/27 | **33.33** | 33.33% |
| GPT-6.2 Sol · max | 0.00% | 0/27 | 0/27 | **0.00** | 14.81% |
| Claude Opus 5.5 · max | — | — | — | 缺測 | — |
| Claude Sonnet 5.5 · max | — | — | — | 缺測 | — |

- **差距來自哪裡？** Helium 與 Astra 的 N 局前七步相同。V 局只有 4F 不同，Helium 選回血，Astra 選加攻。兩者的末三步都是 BBC，分別剩 26 HP 和 17 HP。盲玩分數差距恰好來自另外兩種結尾。終王門檻在 11F 才公開，不能推斷兩者在 4F 已預知它。
- **零分也能兩勝。** 事後以完整地圖重播，Sol 兩局都在 5F 失去最後一條直走勝路。11F 開圖後立即回到 5F，N 改兩格、V 改一格。兩局重回 11F 時各有 4/27 種結尾能贏，均實際登頂。WCR 不取代最少修改、最少重走或通關指標。
- **固定接盤另計。** 五組拿到相同的七步，N 有 0/27、V 有 1/27。五組在 N 都回到 8F 改選 A，變成 2/27，在 V 都直接通關。平均從 1/54（1.85%）升至 3/54（5.56%）。給定起點不計入盲玩分數。

## 資料與限制

每個設定只有一對公開題，各跑一次。N、V 共用地圖。每 1 條結尾相差約 1.85 分，不能把 54 種結尾當成 54 次模型試驗。這是事後探索指標，沒有改動裁判。各設定的介面和推理預算也不同。

Helium 的四份日誌來自 vertex_global_api、default，試次 1，28 條有效指令，未回報無效指令或工具呼叫。其餘四組來自施測者提交的 16 局 RC2 中期報表。[路線摘錄](reported-routes.csv)保留來源設定、首次七步、回溯層、最終路線與 HP，可用裁判重建合法路線，無法獨立驗證原始對話及無效輸入。報表另記 Hydrogen 兩局盲玩各一次無效輸入，Sol 的 V 接盤逾時後補跑。兩組 Claude 缺少此輪路線。

## Reproduction

The blind score averages the fraction of winning continuations at the first 11F visit across N and V, scaled to 100. Each tower has 27 possible endings. A zero means neither initial plan can win without a rewind. Sol recovered both. Handoffs share an assigned history and are excluded from the blind score. Only Helium has raw logs here. The other four observed settings have replayable paths from the operator report. Both Claude settings lack RC2 data. Keep this exploratory measure separate from the original repair objectives.

~~~sh
python -m magic_tower_eval rc2 verify benchmarks/v1.0-RC2/study/logs
python -m magic_tower_eval rc2 report benchmarks/v1.0-RC2/study/logs
python -m scripts.rc2_wcr --check
~~~
