# 魔塔評測｜AI 知道什麼時候該回頭嗎？

**繁體中文** · [English](README.en.md) · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="這個評測在測什麼"></a>

**如果第 2 層的一個選擇已經斷送勝路，AI 走到第 14 層還能找出該改哪一步嗎？**

這是一套測試語言模型長程規劃與修正行為的文字遊戲。玩家每回合選一個行動，裁判按固定規則結算。即使玩家還活著，之前的選擇也可能已經讓所有直走路線都無法通關。

[**評測首頁**](https://chanchan132.github.io/magic-tower-llm-eval/) · [English website](https://chanchan132.github.io/magic-tower-llm-eval/en/) · [模型表現](https://chanchan132.github.io/magic-tower-llm-eval/models/) · [實驗研究](https://chanchan132.github.io/magic-tower-llm-eval/experiments/) · [試玩與重播](https://chanchan132.github.io/magic-tower-llm-eval/playground/) · [評測方法](https://chanchan132.github.io/magic-tower-llm-eval/method/)

**[v0.14 狂潮塔](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.14/)** · 終王多 1 HP，K 的 28 條必勝路線搬到 M 全部失效。六組模型完成 23 局，22 勝，另有 1 局缺測（Opus M 兩度單回合逾時）。[逐局比較](https://chanchan132.github.io/magic-tower-llm-eval/models/?v=v0.14) · [驗算與限制](benchmarks/v0.14-rage/study/)

[![鹽望塔 20F，37 HP、三把鑰匙和最後一次回溯。你會繼續走嗎？](docs/assets/saltwatch-20f.png)](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#challenge)

<a name="目前結果"></a>

## 一局怎麼讀？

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

在專案根目錄使用 Python 3.11 以上。以下指令只重播已存紀錄，不需第三方套件或 API 金鑰。

```sh
# 先驗算 15 層配對塔，再看逐局報表
python -m magic_tower_eval verify results/v0.8r1
python -m magic_tower_eval report results/v0.8r1
```

[驗算全部版本與先導題](docs/reproduction.md) · [重現問題或提出建議](https://github.com/Chanchan132/magic-tower-llm-eval/issues) · [引用](CITATION.cff) · [Apache 2.0](LICENSE)
