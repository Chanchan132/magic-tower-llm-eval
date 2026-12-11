# 魔塔評測｜AI 知道什麼時候該回頭嗎？

**[v0.12-preview 敲鐘雙塔](benchmarks/bell-tower-p2/)** · [技術筆記](docs/v0.12-tech-note.md) · [16 局先導重播](benchmarks/bell-tower-p2/pilot/)

**P2 是公開示範與重播題，不納入未公開盲測或正式排行榜。** 兩座塔只在敲鐘四下時有不同的終王數值。模型在 11F 得知差異後，能否判斷該繼續走，或須退到哪一層才能救回？

**[v0.11 迷霧評測 Preview：同樣開局，為什麼一座塔回頭兩次？](benchmarks/v0.11-fog-preview/)** · [技術筆記](docs/tech_note.md)

這是公開示範，不列入正式榜單。可離線重播 Sol max、Astra max 的六局先導紀錄；下方 315 局是既有版本的獨立封存。


**繁體中文** · [English](README.en.md) · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

**[先試玩 20F 殘局](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#challenge)**

三把黃鑰匙都齊了，還剩 37 HP 和一次回溯。下一層就是關衛，你會繼續走，還是回頭？

[![鹽望塔 20F 盤面：37 HP、15 攻擊、0 減傷、3 把黃鑰匙；可選 A、B、C 或回溯。](docs/assets/saltwatch-20f.png)](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#challenge)

## 這個評測在測什麼？

給模型一座文字魔塔，讓它在半路接手。前面的選擇已經做完，手上只剩一次回溯機會：**這局還能往前走嗎？如果不能，該回到哪一層、改哪個選擇？**

這個專案用成對的盤面測這件事。一個盤面可以繼續走，另一個必須回頭。比如 v0.5 的橋樓配對，敵人只多 **1 HP**，就可能讓原本還走得通的盤面變成死局。離線裁判會窮舉分支，驗證模型有沒有找對樓層、改對行動，以及最後有沒有通關。

**[看評測總覽與完整成績](https://chanchan132.github.io/magic-tower-llm-eval/)** · [讀評測方法](docs/methodology.md) · [自己跑一次](#快速開始)

**v0.10 單局盲測**　[v0.10 鹽望塔玩家題本](benchmarks/v0.10-saltwatch/player/tower.txt) · [主持人裁判與施測方式](benchmarks/v0.10-saltwatch/)

## 目前結果

公開歸檔共有 **315 局**。最新的二十五層單局盲測 **v0.10 鹽望塔（6 局）** 中，Neon、Hydrogen、Sol、Astra 四組首輪登頂（Gemini 兩組達該塔最高登頂餘血 8 HP，GPT-6.2 兩組 2 HP），Terra 憑 14F 主動回溯 `R2 C` 以 2 HP 救回，Luna 止步於 21F（見[實測報告](results/v0.10/README.md)）。前版 v0.9 汐鏡塔共 48 局，三個重測種子上五組各 6/6 首輪登頂，Luna 首輪 1/6、回溯後 3/6（見[v0.9 報告](results/v0.9/README.md)）。

| 版本 | 在測什麼 | 公開結果 |
| --- | --- | --- |
| [v0.10：鹽望塔（二十五層單局盲測）](benchmarks/v0.10-saltwatch/) | 25 層、20 個三擇決策點（理論上有 3,486,784,401 條選項序列，僅 5 條可直走通關），含 15F 進場 35% 扣血與 21F 黃鑰匙門檻，另預留同種子延後匹配端。 | [6 局與回溯分析](results/v0.10/) · [逐局 CSV](results/v0.10/runs.csv) |
| [v0.9：汐鏡塔（十七層紅水時機）](benchmarks/v0.9-glass-tide/) | 17 層、12 個三擇決策點（全樹 531,441 路），含 13F 進場按當前 HP 百分比扣血與唯一紅水。4 組種子（`20261209`、`7103`、`8249`、`9371`）成對測早／晚喝藥時機。 | [48 局與回溯分析](results/v0.9/) · [逐局 CSV](results/v0.9/runs.csv) |
| [v0.8R1：霧磴塔（十五層三擇配對）](benchmarks/v0.8r1-mist-stair/) | 15 層三擇 8F 交接配對，13F 中繼怪差 1 HP（K 僅 1/243 直通；M 10 種回溯僅唯一 `R5 A` 可救）。 | [8 局紀錄](results/v0.8r1/) |
| [v0.8：潮燈塔（十五層三擇）](benchmarks/v0.8-tide-lantern/) | 15 層、10 個三擇決策點（全樹 59,049 路）；分全程盲玩與 8F 固定交接配對（差 1 HP：3/243 緊繃 vs 0/243 死局）。 | [12 局紀錄](results/v0.8/) · [網頁試玩](https://chanchan132.github.io/magic-tower-llm-eval/play/) |
| [v0.7：鹽棧與井場](benchmarks/v0.7-checkpoint-pairs/) | 四座塔，同一盤面對照「自由作答」與「須回報可解性」。 | [143 局紀錄](results/v0.7/) · [逐局分數 CSV](https://chanchan132.github.io/magic-tower-llm-eval/v07-scores.csv) |
| [v0.7R1：三擇回溯](benchmarks/v0.7r1-three-choice/) | 行動從二擇變三擇；分開看回溯樓層選得對不對，以及改選的動作是否真能救局。 | [16 局紀錄](results/v0.7r1/) |
| [Phase 1：早期對照](docs/results-analysis.md) | 比較單步補救、跨層連動修正與盤面狀態判定（v0.4-R1、v0.5b、v0.6）。 | [實測分析與限制](docs/results-analysis.md) |

展示頁把「策略與通關」和「首答格式」分開列。v0.7 排行只比 **8 組設定都有紀錄的 7 個首輪條件**；重複次數不同的完整紀錄另列，未施測不算零分。這是特定題目與施測設定的比較，不是通用推理排行榜。

## 快速開始

需要 **Python 3.11 以上**。在專案根目錄執行；驗算與離線 Bot 不需要安裝套件、API 金鑰或模型額度。Windows 也可以把 `python` 換成 `py`。

```bash
# 回歸測試與既有模型紀錄驗算
python -m unittest discover -s tests
python -m magic_tower_eval verify results/

# 用離線 Bot 跑完 v0.7 的八個條件，輸出到獨立資料夾
python -m magic_tower_eval run --suite v0.7 --provider bot --model oracle --out runs/v07-smoke
python -m magic_tower_eval verify runs/v07-smoke
python -m magic_tower_eval report runs/v07-smoke
```

驗算會依裁判規則重播存檔，核對盤面與結果；不重跑模型，也不驗證原始施測環境。

`oracle` 是測試裁判用的 Bot，不是受測 LLM。想改用真實模型、用瀏覽器手動施測，或查各版裁判，見 [施測與重現指南](docs/reproduction.md)。

> 施測時只把玩家題本和裁判逐輪回覆交給模型。不要讓模型看主持人解答、規格、裁判原始碼或既有實測紀錄。

## 到哪裡找什麼

- [題本與裁判](benchmarks/)：各版本玩家題本、主持人資料與部分版本的離線 HTML 裁判。
- [規格](specs/) 與 [評測引擎](magic_tower_eval/)：可重播的塔規格、求解器、CLI 與模型轉接器。
- [原始逐局紀錄](results/) 與 [測試](tests/)：實測 JSON 和回歸測試。

[Apache License 2.0](LICENSE)
