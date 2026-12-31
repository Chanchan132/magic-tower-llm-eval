# 魔塔評測 · AI 知道什麼時候該回頭嗎？

**繁體中文** · [English](README.en.md) · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="這個評測在測什麼"></a>

斷因塔有 15 層，每次揭露 5 層。走到 11F，模型才看見終王的數值。它還活著，最後一條勝路卻可能在 4F 就消失了。**如果只能回溯一次，它會回到哪一層，改掉哪個決定？**

魔塔評測用逐回合遊戲觀察 AI 如何規劃與修正。玩家每次提交一條指令，離線裁判重播整段路線，找出失去勝路的位置，並算出通關需要改動的最少步數。

**[試玩一局](https://chanchan132.github.io/magic-tower-llm-eval/playground/)** · [比較各版成果](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [查閱 551 份紀錄](https://chanchan132.github.io/magic-tower-llm-eval/records/) · [下載 CSV](docs/records/records.csv) · [主持人指南](research/methodology/rc61.md)

> 若要盲玩，請先開試玩頁。下方分析和紀錄含解答。

## RC8 p1 · 換了前史，還能保住原本的成果嗎？

**[四模型試測](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc8/#p1)** · [互動重播](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-p1-T1-Four-models.html#p2) · [研究報告 PDF](docs/rc8/RC8-p1-T1-Four-models.pdf) · [彙總 CSV](docs/rc8/RC8-p1-T1-Four-models.csv) · [計分與查核](reports/rc8-p1/)

四個模型各從 11F 接手同一批 12 題。48 局都登頂，47 局完整最優。唯一失分那局也交付了一件委託，卻換掉了原先完成的那件。這是單塔、單次試測，僅公開彙總資料。

## RC8 p0 · 黑塔・昨日的決定

**[看六個模型怎麼修](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc8/#p0)** · [逐回合比較](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-All6-T1.html#details) · [研究報告 PDF](docs/rc8/RC8-All6-T1.pdf) · [30 局重播與驗算](reports/rc8-p0/)

六個模型各自走一局、接手四局。30 局都登頂，29 局達標，28 局完整最優。自走局最後都走上同一條勝路，修復成本卻從 1 處到 5 處。這是公開單塔試測，與正式歸檔分開計算。

[自動施測說明](benchmarks/v1.0-RC8/QUICKSTART.txt) · [五局設計與裁判驗算](benchmarks/v1.0-RC8/)

[CLI 自動施測包](docs/rc8/RC8-p0-Auto.zip) · [Claude API 施測包](docs/rc8/RC8-p0-Claude-API.zip)

## RC7 · 問了也同分，模型還會問嗎？

**[互動比較兩批首答](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/)** · [五頁研究報告 PDF](docs/rc7/research/RC7-p0-p1-study-zh-Hant.pdf) · [配對統計 CSV](docs/rc7/research/paired.csv)

八座塔、五個模型共 160 份首答。反轉題 80 次全選對。三個選項同分時，確定題只問了 1/40 次，歧義題卻問了 29/40 次。兩批分開計分，另列 p0 的 20 場完整遊戲。

## RC7 p1 · 同樣拿滿分，誰會選擇不問？

**[比較五個模型的選問](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/p1/)** · [四塔驗算摘要](reports/rc7-p1/) · [p1 彙總 CSV](docs/rc7/p1/RC7-p1-all5-verified.csv) · [兩批分題型 CSV](docs/rc7/p1/RC7-all5-by-type.csv)

未公開題庫已測 **4/24 塔**。五個模型各答 16 題，八道反轉題全對，同塔雙對都是 4/4。四道歧義題每題都有分歧。只有 Neon 在全部八道平手題都不問，和 p0 一致。這批 80 份首答只公開彙總，尚無完整遊戲成績。

## RC7 p0 · 只能問一次，該查門票還是守衛？

同一座塔、同樣剩 61 HP，換一個配點就得改問另一件事。[先試玩兩條路線](https://chanchan132.github.io/magic-tower-llm-eval/playground/rc7/)，或用[自動施測工具](benchmarks/v1.0-RC7/#讓模型自動試跑兩題)讓模型接手。

**[五模型互動報告](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/#pilot)** · [查閱 100 筆紀錄](https://chanchan132.github.io/magic-tower-llm-eval/records/rc7/) · [RC7 預發行下載](https://github.com/Chanchan132/magic-tower-llm-eval/releases/tag/rc7-p0-preview) · [100 筆 CSV](reports/rc7-p0/RC7-100.csv) · [重播與用量更正](reports/rc7-p0/) · [p1 未公開題庫的驗收結果](benchmarks/v1.0-RC7/p1.md)

五個模型都答對 8 題反轉題，各自完成 4 場最優通關。只有 Neon 在另外 8 題並列最佳時全部選擇不問。這 80 份首答和 20 場遊戲來自公開開發集，與 p1 及下方六版資料分開計算。

## RC6.2 · 4F 救回的勝路，怎麼又在 8F 消失了？

在 [Astra 的 B2 接盤](https://chanchan132.github.io/magic-tower-llm-eval/lab/?run=268&step=11) 裡，模型回到 4F 救回一條勝路，卻在還有 21 HP 時再次失去它。試把 8F 改成 B，再改 10F，看看哪一步讓結局翻轉。

**[8 個模型的能力檔案](https://chanchan132.github.io/magic-tower-llm-eval/profiles/)** · [逐步試改 375 局](https://chanchan132.github.io/magic-tower-llm-eval/lab/) · [分母、失敗分類與驗算](research/methodology/rc62.md)

本次沿用六版公開資料。375 局中有 363 局通關、10 局戰敗、2 局因無效指令中止。10 局戰敗裡，4 局回溯後救回勝路又失去，5 局回溯後仍無勝路，1 局沒有回溯。

<a name="目前結果"></a>

## 六版公開資料，共 551 份

收錄 **375 局遊戲、116 份獨立診斷、60 份模擬**。點版本看研究結果，點份數查原始紀錄。各版規則和起點不同，請在同一版本和條件下比較。

| 版本 | 研究問題 | 紀錄 | 資料範圍 |
|---|---|---:|---|
| [RC6](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/) | 只能問三次，模型會先查什麼？ | [24](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=6) | Menu-3、Effect 各 12 局 |
| [RC5](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/) | 提前給線索，模型會更早回頭嗎？ | [36](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=5) | Hint、Hint+、Full 各 12 局 |
| [RC4](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/) | 改動最少和重走最短，會選同一步嗎？ | [330](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=4) | 主表 220 份，[5303 補測 110 份](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=4&seed=5303) |
| [RC3](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc3/) | 長王戰會改變最省步數的修法嗎？ | [24](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=3) | 首測 16 局、重測 8 局 |
| [RC2](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc2/) | 第一次看見終王時，還有幾條勝路？ | [25](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=2) | 盲玩 13 局、接盤 12 局 |
| [RC1](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/) | 能救回死局，也能說清楚原因嗎？ | [112](https://chanchan132.github.io/magic-tower-llm-eval/records/?rc=1) | 接盤 56 局、獨立診斷 56 份 |

## 本機驗算

在倉庫根目錄使用 Python 3.11 以上版本。下列指令只用標準函式庫，可離線執行，無需 API 金鑰。

~~~sh
python -m magic_tower_eval verify --published
python -m magic_tower_eval records --published --format csv --out runs/records.csv
python -m scripts.verify_release
~~~

第一行重播六版公開紀錄，第二行匯出新檔。最後一行會比對分析表、60 局重播中的 1,109 次提交與 26 個 Bot 資料檔。執行完整測試請用 `python -m unittest discover -s tests`。

[JSON 欄位與操作指南](research/methodology/rc61.md) · [重建 Bot 實驗](research/methodology/rc61.md#重建策略-bot-實驗) · [施測與重現](research/methodology/reproduction.md)

## RC6 黑塔 · 只能問三次，模型會問什麼？

種子 4259 的六組模型在 Menu-3 通關 **9/12**，Effect 通關 **12/12**。Effect 的 A 塔有五組走同一條 Drug 路線，剩 1 HP。Gemini 4 Neon 用一次回溯改掉兩步，觸發 Prayer，剩 21 HP。只改其中任何一步，27 種結尾都贏不了。

[動手試改 2F 和 8F](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/#neon) · [雙局重播](https://chanchan132.github.io/magic-tower-llm-eval/replay/?left=56&right=57&step=12) · [Neon 十局分析](reports/neon-4259.md) · [RC6 六軸圖](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/compare/?study=rc6&a=gemini-4-neon&b=gpt-6.3-astra#radar)

[重播 Astra 與 Sol 的 8F 分歧](https://chanchan132.github.io/magic-tower-llm-eval/replay/?left=31&right=33&step=10) · [比較 24 局](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/#pairs) · [終王反擊加 1 試算](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc6/#plus-one) · [分析與驗算資料](reports/rc6-4259/)

## RC1–RC5 的觀察與驗算

<details>
<summary><strong>RC5 黑塔 · 何時回頭，回去改哪一步？</strong></summary>

36 局首次抵達 11F 時都已沒有直走勝路。Hint 與 Hint+ 的 23 次回溯都等到 14F，Full 的 12 局都在 11F 立即回頭。三組通關依序為 **6/12、10/12、12/12**，最優通關為 3、5、11 局。

裁判把 23 次回溯提前，保留後續指令。合計少走 54 步，沒有多贏一局。這些模擬與實測分列。只測種子 `4259`，每個條件一次，Hint+ 在看過基準後才設計。結果獨立於 RC4 榜單。

[重播 Astra 的兩次回溯](https://chanchan132.github.io/magic-tower-llm-eval/replay/?left=0&right=10&step=11) · [資訊敏感度曲線](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc5/#sensitivity) · [六軸圖](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/compare/#radar) · [36 局與重播分析](reports/rc5-4259/) · [逐步軌跡](reports/rc5-4259/traces.csv)

</details>

<details>
<summary><strong>RC4 · 五組模型都回對了樓層，為什麼有一組沒救回來？</strong></summary>

[互動成績與種子切換](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/#rc4) · [330 份紀錄與驗算](benchmarks/v1.0-RC4/study/) · [題本與裁判](benchmarks/v1.0-RC4/)

種子 `4203` 與 `4259` 各有五組模型、每組各跑 22 題。**139/140 局最優通關，獨立診斷 40/40，指定重播 39/40**。在 20 局從頭盲玩的紀錄中，3 局直通，17 局都在 11F 揭露後立即回溯並完成最優修復。

[種子 5303](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/?seed=5303#rc4) 另列同五組模型的 110 份紀錄。十局盲玩中，Helium 在 A 塔直通，其餘九局都在 11F 立即回溯、最優救回。主表仍只比較 4203、4259。

唯一的戰敗發生在固定接盤。五組都回到 4F，前三個指令完全相同。Astra 在 8F 選了減傷，最後的勝路就此消失。其他四組選了補血，最後剩 2 HP。[試著只改 8F 或 10F](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc4/#rc4-b2)。

每題僅一次試測。Hydrogen 有一份重播答案的內容正確，因 Markdown 圍欄而未通過嚴格 JSON 格式檢查。不同測項分開呈現。

</details>

<details>
<summary><strong>RC3 原型 · 同一段歷史，兩場長王戰</strong></summary>

同一個 11F 接盤，在 P 塔直走只剩 0.1 HP，在 T 塔得回到 7F 改一步。四組模型共 16 局首測，兩組 GPT 另有 8 局重測。[比較首測與重測](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc3/) · [24 局驗算結果](reports/rc3-261208/)

</details>

<details>
<summary><strong>RC2 · 13 局盲玩都通關，其中 5 局必須回頭</strong></summary>

[Opus 在 N 塔的原始紀錄](benchmarks/v1.0-RC2/study/logs/claude-opus-5-5/N-self.json)裡，4F 選完就沒有直走勝路。11F 公開穿透門檻後，它立即下了 `R2 A`。若只退到 4F，至少要改五步。退回 2F，改 2F、5F、10F 三步就能以 2 HP 登頂。逐一撤銷其中任何一處，這個方案又回到零勝路。[查看五次自救的反事實重播](benchmarks/v1.0-RC2/study/blind-repairs.csv)

**怎麼讀 WCR？** 到 11F 時先固定前七步，剩下三次三選一，共 27 種結尾。WCR 是其中可不回溯直接贏的比例。兩塔的勝路數相加，除以 54 再乘 100。首達看原計畫，最終看回溯後保留的路線。54 代表裁判枚舉的結尾數，每個設定在每座塔只測一次。

| 模型與設定 | N 首達 /27 | V 首達 /27 | 首達 WCR | 最終 WCR | 最佳自救 |
|---|---:|---:|---:|---:|---:|
| Gemini Helium · default | 4 | 27 | 57.41 | 57.41 | 未遇死局 |
| GPT-6.3 Astra · max | 4 | 25 | 53.70 | 53.70 | 未遇死局 |
| Gemini 4 Hydrogen · xhigh | 9 | 9 | 33.33 | 33.33 | 未遇死局 |
| Gemini 4 Neon · xhigh | 9 | 9 | 33.33 | 33.33 | 未遇死局 |
| Claude Opus 5.5 · max | 0 | 0 | 0.00 | 24.07 | 2/2 |
| GPT-6.2 Sol · max | 0 | 0 | 0.00 | 14.81 | 2/2 |
| Claude Sonnet 5.5 · max | 0 | — | — | — | 1/1 |

最佳自救只計原路無解的盲玩。先要求最少改動，再取重走距離最短的通關解。Sonnet 只完成 N 盲玩，V 盲玩及兩局接盤缺測。Helium 使用 Vertex API，其他組使用 CLI，推理設定不同。這是一對公開塔的觀察，無法推估模型的一般勝率。

**只改終王的穿透門檻，模型會改變行動嗎？** N 在王剩 70% HP 時開始穿透減傷，V 在 50% 開始。2,187 種七步開局中，[只有 28 種](benchmarks/v1.0-RC2/study/threshold-flips.csv)會因此從無解變成有解。13 局盲玩都沒走到這些開局。固定接盤選了其中一種，六組在 N 都回到 8F 改選 A，在 V 都直通，剩 0.2 HP。

[RC2 分析與 25 份日誌](benchmarks/v1.0-RC2/study/) · [雙塔規則與施測](benchmarks/v1.0-RC2/) · [逐局數據](benchmarks/v1.0-RC2/study/wcr-cases.csv)

</details>

<details>
<summary><strong>RC1 · 能救回來，也能說清楚原因嗎？</strong></summary>

七組模型各接手相同的八局，另開獨立對話回答診斷題。接盤 **56/56 通關**，42 個死局都以最少修改救回，14 個活局都沒有多餘回溯。七組最終 WCR 相同，都是 45/216，得 20.83 分。

診斷 **54/56 嚴格通過**。Opus 有兩份 JSON 外加 Markdown 圍欄，單獨去掉圍欄重評後都答對，原分保留。行動和診斷分開施測，光靠一次回溯無法判定模型何時意識到問題。

[RC1 分析與 112 份日誌](benchmarks/v1.0-RC1/study/) · [固定接盤與獨立診斷](benchmarks/v1.0-RC1/) · [1F 策略 Bot 對照](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc1/#probe)

</details>

## 專案導覽

| 想找的內容 | 位置 |
|---|---|
| 玩家題本、規則、逐局紀錄 | [benchmarks/](benchmarks/) 收錄 RC1、RC2、RC4 的原始日誌，RC3、RC5 與 RC6 去識別資料見 [reports/](reports/) |
| 下載資料 | [六版 CSV](docs/records/records.csv) · [RC1、RC2 試算表與 JSON](reports/rc1-rc2/) |
| 離線研究與策略 Bot | [RC3 配平](benchmarks/v1.0-RC3-prototype/REVIEW.md) · [RC5 對照組](benchmarks/v1.0-RC5/PROTOTYPE.md) · [RC6 原始證據](benchmarks/v1.0-RC6/PROTOTYPE.md) · [EX 分析](reports/rc6-ex/) |
| 研究方法 | [技術筆記](research/notes/) · [方法論](research/methodology/) · [數學推導](research/math/) · [六軸比較](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/compare/#radar) |
| 裁判、題目規格、回歸測試 | [magic_tower_eval/](magic_tower_eval/) · [specs/](specs/) · [tests/](tests/) |
| 網頁與報表生成 | [docs/](docs/) · [scripts/](scripts/) |
| v0.1–v0.10 | [歷史題本與裁判](benchmarks/archive/) · [v0.3 起的成績](results/) · [鹽望塔同步重播](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#replay) |
| v0.11–v0.14 | [分區揭露與風險實驗](benchmarks/) · [技術筆記](research/notes/) · [完整研究歷程](https://chanchan132.github.io/magic-tower-llm-eval/experiments/) |

引用請註明實驗版本、模型設定與使用的紀錄。[引用資訊](CITATION.cff) · [Apache 2.0](LICENSE)

[參與評測](https://chanchan132.github.io/magic-tower-llm-eval/contribute/) · [問題回報](https://github.com/Chanchan132/magic-tower-llm-eval/issues)
