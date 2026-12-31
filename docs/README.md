# GitHub Pages · 展示網站

[網站首頁](https://chanchan132.github.io/magic-tower-llm-eval/) · [RC 結果總覽](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/) · [English](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/) · [研究文件](../research/)

這個目錄是網站的發布來源。技術文章、評測規格說明與推導全文分別放在 [技術筆記](../research/notes/)、[方法論](../research/methodology/) 和 [數學推導](../research/math/)。[報告與下載](../reports/) 集中收錄可驗算的結果。

| 路徑 | 內容 |
|---|---|
| [RC8 p1](leaderboard/rc8/#p1) · [English](en/leaderboard/rc8/#p1) | 四模型接手試測。[三頁 PDF](rc8/RC8-p1-T1-Four-models.pdf) · [互動報告](rc8/RC8-p1-T1-Four-models.html) · [48 局彙總](../reports/rc8-p1/) |
| [RC8 p0](leaderboard/rc8/#p0) · [English](en/leaderboard/rc8/#p0) | RC8 p0 六模型試測。[四頁 PDF](rc8/RC8-All6-T1.pdf) · [逐回合比較](rc8/RC8-All6-T1.html) · [30 局離線重播](../reports/rc8-p0/) |
| [leaderboard/rc7/](leaderboard/rc7/) · [en/leaderboard/rc7/](en/leaderboard/rc7/) | RC7 兩批合併研究。五個模型、八座塔、160 份首答。[五頁報告 PDF](rc7/research/RC7-p0-p1-study-zh-Hant.pdf) · [配對統計](rc7/research/paired.csv) · [p1 四塔彙總](leaderboard/rc7/p1/) |
| [playground/rc7/](playground/rc7/) · [leaderboard/rc7/#pilot](leaderboard/rc7/#pilot) · [records/rc7/](records/rc7/) | RC7 p0 雙語試玩、五模型報告與 100 筆試測紀錄。[產生器](../scripts/rc7_site.py) 從公開題庫和重播紀錄輸出網頁資料、[CSV](rc7/trials.csv) 與[繁中離線版](rc7/demo.html)。[原始資料與重播](../reports/rc7-p0/) |
| [profiles/](profiles/) · [en/profiles/](en/profiles/) | RC6.2 模型能力檔案。依模型、版本與種子瀏覽，分開呈現各任務和條件的分母與逐筆資料 |
| [lab/](lab/) · [en/lab/](en/lab/) | 375 局的勝路變化與改步試算。從[產生器](../scripts/rc62.py)重建時間軸與 20 種塔盤，詳見[計算與驗證](../research/methodology/rc62.md) |
| [leaderboard/](leaderboard/) | 版本總覽、RC1 至 RC8 獨立頁、[RC6 兩種提問條件各 12 局比較](leaderboard/rc6/#pairs)、Bot 與 EX 平衡試算、RC5 資訊敏感度曲線與六軸圖、RC1／RC2 歷史六軸圖 |
| [records/](records/) · [en/records/](en/records/) | RC1 至 RC6 封存紀錄庫。每格代表一份紀錄，依版本、模型、種子、任務和條件篩選，或[下載 CSV](records/records.csv)。資料由 [release.py](../magic_tower_eval/release.py) 驗算產生。 |
| [experiments/](experiments/) · [models/](models/) | v0.1 至 v0.14 研究歷程與模型紀錄 |
| [replay/](replay/) · [en/replay/](en/replay/) | 黑塔重播室，從 RC5、RC6 成績頁開啟單局或雙塔對照，逐步查看提問、回溯和試改結果。詳見[重建與驗證](replay/README.md) |
| [playground/](playground/) · [play/](play/) | 互動試玩 |
| [method/](method/) · [method/math/](method/math/) | 讀者版計分說明與互動試算 |
| [contribute/](contribute/) | 參與評測與公開驗算 |
| [en/](en/) | 由中文原頁和翻譯表自動生成的英語網站 |

舊的榜單錨點和 RC5 前瞻網址由 [legacy.js](leaderboard/legacy.js) 轉往新頁面，保留語言、查詢參數與對應章節。新增 RC 時請同步維護版本導覽、資料產生腳本和測試。

## 維護中英文展示頁

[繁體中文](https://chanchan132.github.io/magic-tower-llm-eval/) 與 [English](https://chanchan132.github.io/magic-tower-llm-eval/en/) 使用相同的實驗資料。分享英文內容時，在專案根路徑後加入 `en/`，頁內錨點與模型篩選參數保持原樣。

1. 在 `docs/` 的中文頁面或對應的生成腳本修改內容。在 [翻譯表](../scripts/en.json) 補上英文，鍵名使用去除前後空白的中文原文。互動元件的動態訊息由共用的 JavaScript 處理。
2. 若有修改 RC1，先執行 `python -m scripts.build_rc1`。執行 `python -m scripts.update_archive`，並提交生成的 `docs/en/`。缺少翻譯時，生成器會指出待補的文字。請勿手改英文輸出。
3. 執行 `python -m scripts.update_archive --check` 和 `python -m unittest discover -s tests -p 'test_site*.py'`，檢查兩種語言的連結、錨點與共用資源。
