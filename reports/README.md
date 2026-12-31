# 實驗報告與下載

**RC8 p1 · 11F 接手修復**　[四模型彙總](rc8-p1/) · [English](rc8-p1/#english) · [互動報告](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-p1-T1-Four-models.html) · [PDF](../docs/rc8/RC8-p1-T1-Four-models.pdf) · [彙總 CSV](../docs/rc8/RC8-p1-T1-Four-models.csv)

48 局都登頂，47 局完整最優。失分那局的第一步排除了最優路線，第二步才讓原有成果無法挽回。p1 的題本、逐局答案與日誌保留在主持人端。

**RC8 p0 · 昨日的決定**　[六模型公開試測](rc8-p0/) · [中英文展示頁](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc8/#p0) · [30 局重播包](../docs/rc8/RC8-p0-replay.zip) · [PDF](../docs/rc8/RC8-All6-T1.pdf) · [328 回合 CSV](../docs/rc8/RC8-All6-turns.csv)

30 局都登頂，29 局達標，28 局完整最優。自走局的六個模型都走上同一條勝路，最少只改一處，最多改了五處。

**RC7 合併研究 · 問了也同分，模型還會問嗎？**　[互動網頁](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/) · [配對統計 CSV](../docs/rc7/research/paired.csv) · [五頁 PDF](../docs/rc7/research/RC7-p0-p1-study-zh-Hant.pdf) · [離線網頁](../docs/rc7/research/RC7-p0-p1-study-zh-Hant.html)

五個模型在 p0 四座公開塔與 p1 前四座未公開塔共答 160 次。確定題只有 1/40 次提問，歧義題有 29/40 次。報告比較同一模型在同一座塔的選擇、耗時與推理用量，另列 p0 的 20 場完整遊戲。兩批的反轉題成績分開保留。

**RC7 p1 四塔試測** · [五模型驗算摘要](rc7-p1/) · [English](rc7-p1/#english) · [比較 p0 與 p1](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/p1/) · [80 份首答彙總 CSV](../docs/rc7/p1/RC7-p1-all5-verified.csv) · [兩批分題型 CSV](../docs/rc7/p1/RC7-all5-by-type.csv)

**RC7 p0 公開開發集** · [五模型實測與用量更正](rc7-p0/) · [English](rc7-p0/README.en.md) · [逐題互動報告](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/#rc7-explorer) · [查閱 100 筆紀錄](https://chanchan132.github.io/magic-tower-llm-eval/records/rc7/) · [100 筆 CSV](rc7-p0/RC7-100.csv) · [p1 驗收](../benchmarks/v1.0-RC7/p1.md)

[RC6.2 模型能力檔案與失敗分析](../research/methodology/rc62.md) · [English](../research/methodology/rc62.md#english) · [路線實驗室](https://chanchan132.github.io/magic-tower-llm-eval/lab/)

[RC1–RC6 離線驗算與統一格式](../research/methodology/rc61.md) · [English](../research/methodology/rc61.en.md)

[Neon 十局與複合死局修復](neon-4259.md) · [八筆反事實驗算](rc6-4259/neon-repairs.csv)

[公開紀錄庫](https://chanchan132.github.io/magic-tower-llm-eval/records/) · [六版 CSV](../docs/records/records.csv) · [欄位與驗算](../research/methodology/rc61.md)　375 局遊戲、116 份診斷、60 份模擬各自解讀。Bot 與反事實試算另列。

**RC6 黑塔 · 4259 · Menu-3 與 Effect**　[中文分析](rc6-4259/) · [English](rc6-4259/README.en.md) · [24 局指令](rc6-4259/runs.json) · [逐局結果](rc6-4259/cases.csv) · [451 次提交](rc6-4259/traces.csv) · [終王反擊試算](rc6-4259/counterfactuals.csv) · [驗算程式](rc6-4259/replay.py)

**RC6 黑塔原型**　[320 座塔 EX 平衡分析](rc6-ex/) · [種子與勝路](rc6-ex/routes.csv) · [Bot 對照](../benchmarks/v1.0-RC6/RESULTS.md)

**RC5 黑塔前瞻 · 4259**　[EX 增益試算](rc5-4259/ex/) · [中文分析](rc5-4259/) · [English](rc5-4259/README.en.md) · [36 局指令](rc5-4259/runs.json) · [逐局結果](rc5-4259/cases.csv) · [658 次提交](rc5-4259/traces.csv) · [回溯時點](rc5-4259/timing-counterfactuals.csv) · [Full 替代路線](rc5-4259/helium-counterfactuals.csv) · [Hint+ 反事實重播](rc5-4259/replays.csv) · [驗算程式](rc5-4259/replay.py)

**RC4 · 4203 + 4259 · 5303 補充**　[中文分析](../benchmarks/v1.0-RC4/study/) · [English](../benchmarks/v1.0-RC4/study/README.en.md) · [Scores CSV](../benchmarks/v1.0-RC4/study/rc4-scores.csv) · [330 records CSV](../benchmarks/v1.0-RC4/study/rc4-cases.csv) · [Report JSON](../benchmarks/v1.0-RC4/study/rc4-report.json)

**RC3 長王戰原型 · 261208**　[首測與重測](rc3-261208/) · [24 局去識別紀錄](rc3-261208/cases.csv)

[RC1 與 RC2 資料快照](rc1-rc2/)收錄七組設定的驗算工作簿、逐局表格與彙總。各版規則、可重播日誌及最新研究結果分別見 [RC1](../benchmarks/v1.0-RC1/study/) 和 [RC2](../benchmarks/v1.0-RC2/study/)。早期資料請查[歷史成績歸檔](../results/)。
