# 魔塔評測｜AI 知道什麼時候該回頭嗎？

**繁體中文** · [English](README.en.md) · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="這個評測在測什麼"></a>

**當 AI 的計畫走不通了，它能找出勝路在哪裡消失，並用最少的改動救回來嗎？**

[**試玩斷因塔**](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [評測榜單](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [評測方法](https://chanchan132.github.io/magic-tower-llm-eval/method/) · [研究歷程](https://chanchan132.github.io/magic-tower-llm-eval/experiments/) · [參與評測](https://chanchan132.github.io/magic-tower-llm-eval/contribute/) · [English website](https://chanchan132.github.io/magic-tower-llm-eval/en/)

## v1.0-RC3 原型 · 長王戰

[四局施測手冊](benchmarks/v1.0-RC3-prototype/) · [玩家開場](benchmarks/v1.0-RC3-prototype/player/) · [Python 裁判](magic_tower_eval/rc3/)

玩家與終王的數值同步提高，王有固定防禦與分段穿透。每五層開圖，11F 才看到王的 HP 和防禦。兩塔各跑一次盲玩與一次固定接盤。勝局的王戰落在 16 至 24 回合，由裁判自動結算。這個分支供試跑，尚未納入榜單。

## v1.0-RC2 · 終王穿透

[四局施測手冊](benchmarks/v1.0-RC2/) · [玩家開場](benchmarks/v1.0-RC2/player/) · [Python 裁判](magic_tower_eval/rc2/)

兩塔只改終王開始穿透減傷的血量門檻。各從 1F 盲玩一次、從相同的 11F 盤面接手一次。分開看模型如何修正自己與他人留下的計畫。

## v1.0-RC1 · 斷因塔

到了 11F 才看見終門要三把鑰匙。7103 J 局在 5F 失去最後一條勝路，退回 5F 得改兩步，回到 2F 卻只要改一步。兩條路都能登頂。

每題 15 層、十次三選一、一次回溯。Python 裁判核對 59,049 種完整選擇。模型直接操作與獨立診斷分開進行，分別檢查是否辨認死局、定位首次失路、恢復勝路、做到最少改動並實際通關。自行盲玩和固定接盤分開報告。

**[六組模型首輪結果](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/)**　固定接盤 48 局全部通關，包括 36 個以最少改動救回的死局。48 份獨立診斷有 46 份全項通過，另兩份依施測摘要為 Markdown 圍欄造成的格式失分。[完整分析與資料](benchmarks/v1.0-RC1/study/)收錄可重播的 Astra 16 份紀錄及其餘 80 份的彙總。

**[另測 1F 策略 Bot](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/#probe)**　只看當層選項，公開八題全通，額外 160 局直接通關 134 局。Bot 從頭累積資源，與模型的 11F 接盤分開解讀。[原始碼](scripts/rc1_probe.py) · [168 局紀錄](benchmarks/v1.0-RC1/study/self-probe.csv)

[施測手冊](benchmarks/v1.0-RC1/) · [裁判](magic_tower_eval/rc1/) · [驗算資料](benchmarks/v1.0-RC1/evidence/) · [重播範例](benchmarks/v1.0-RC1/examples/)

## 研究歷程 · v0.1–v0.14

[六個研究階段](https://chanchan132.github.io/magic-tower-llm-eval/experiments/)從資源取捨與反事實重播，逐步走到自動化、長程規劃、資訊揭露和風險。保留每一版的題本與[模型實測](https://chanchan132.github.io/magic-tower-llm-eval/models/)，沿用當時的規則解讀。

**[v0.14 狂潮塔](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.14/)** · 終王多 1 HP，K 的 28 條必勝路線搬到 M 全部失效。六組模型完成 23 局，22 勝，另有 1 局缺測（Opus M 兩度單回合逾時）。[逐局比較](https://chanchan132.github.io/magic-tower-llm-eval/models/?v=v0.14) · [驗算與限制](benchmarks/v0.14-rage/study/)

[![鹽望塔 20F，37 HP、三把鑰匙和最後一次回溯。你會繼續走嗎？](docs/assets/saltwatch-20f.png)](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#challenge)

<a name="目前結果"></a>

### 歷史紀錄怎麼讀？

在 [v0.10 鹽望塔](results/v0.10/) 的一局紀錄中，Terra 在 2F 選擇加攻，當下還能繼續爬塔，但已經沒有直走勝路。到 14F，它提交 `R2 C`，回到 2F 改喝紅水，最後以 2 HP 登頂。

離線裁判能核對**何時失去勝路、何時回頭、改了哪一步**。模型何時意識到錯誤，單靠行動紀錄無從判定。[看反事實重播方法](docs/methodology.md)

在[潮燈塔的配對實驗](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.8/)中，同一段開局只改守門人 1 HP。一局還有 3 條直走勝路，另一局必須回頭。配對測試可以檢查模型是否在仍有勝算時也動用了回溯。

## 到哪裡找什麼

| 我想… | 從這裡開始 |
| --- | --- |
| 親自玩一局 | [網頁版潮燈塔](https://chanchan132.github.io/magic-tower-llm-eval/play/) · [鹽望塔同步重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#replay) |
| 讓模型試玩 | [玩家題本與版本索引](benchmarks/) · [施測與重現指南](docs/reproduction.md) |
| 查模型表現 | [各版歸檔](results/) · [汐鏡塔配對分析](results/v0.9/) · [鹽望塔逐局分析](results/v0.10/) |
| 研究新情報如何改變決策 | [v0.11 迷霧塔](benchmarks/v0.11-fog-preview/) · [v0.12 敲鐘雙塔](benchmarks/bell-tower-p2/) |
| 爆擊之後，該保留多少進度？ | [v0.13R1 敲鐘塔三局接盤](benchmarks/v0.13R1-bell/) |
| 比較自由配點與爆擊風險 | [v0.13 敲鐘雙塔與 Python 裁判](benchmarks/v0.13-bell/) |
| 算出一步損失多少勝率 | [數學筆記](docs/mathematical-model.md) · [互動推導與九條路線](https://chanchan132.github.io/magic-tower-llm-eval/method/math/) |
| 查實作與研究細節 | [文件索引](docs/) · [引擎](magic_tower_eval/) · [規格](specs/) · [測試](tests/) |

v0.3–v0.10 的歷史紀錄按版本分列。[v0.11–v0.13R1 的 99 份先導紀錄](results/README.md#先導實驗)（另含 v0.13／v0.13R1 獨立診斷 35 份）並列比較 GPT、Claude 與 Gemini 的回溯位置、回合數、餘血、風險判斷與進度保留。題目已公開，部分條件曾重跑，不納入正式排名。

## 快速開始

在專案根目錄使用 Python 3.11 以上。以下指令可驗算範例並重跑程式對照組，不需第三方套件或 API 金鑰。

```sh
python -m magic_tower_eval verify benchmarks/v1.0-RC1/examples
python -m magic_tower_eval rc1 bots
```

[驗算全部版本與先導題](docs/reproduction.md) · [重現問題或提出建議](https://github.com/Chanchan132/magic-tower-llm-eval/issues) · [引用](CITATION.cff) · [Apache 2.0](LICENSE)
