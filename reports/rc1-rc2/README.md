# RC1 與 RC2 驗算資料

[Excel 工作簿](RC1-RC2-audit.xlsx) · [7 份 CSV 與 4 份 JSON](RC1-RC2-data.zip) · [中英榜單](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/)

工作簿與壓縮檔是本輪資料快照。逐局重播請讀下表的原始 JSON。兩個版本的起點、樣本和指標不同，分開解讀。

| 版本 | 本批 | 既有 Helium | 公開紀錄 | 如何核對 |
|---|---:|---:|---|---|
| RC1 | 96 | 16 | [112 份](../../benchmarks/v1.0-RC1/study/logs/) | [56 局接盤](../../benchmarks/v1.0-RC1/study/handoff.csv) · [56 份診斷](../../benchmarks/v1.0-RC1/study/diagnosis.csv) |
| RC2 | 21 | 4 | [25 份](../../benchmarks/v1.0-RC2/study/logs/) | [13 局盲玩與 12 局固定接盤](../../benchmarks/v1.0-RC2/study/wcr-cases.csv) · [五次自救](../../benchmarks/v1.0-RC2/study/blind-repairs.csv) |

本批 117 份含之前已公開的 Astra RC1 16 份，逐份相符，僅計一次。RC2 舊版的 [16 筆路線摘錄](../../benchmarks/v1.0-RC2/study/reported-routes.csv)與同批逐局檔吻合，僅作核對。Sonnet 只交了 N 盲玩，缺 V 盲玩與兩局接盤，不計雙塔均分。

壓縮檔中 `report-1.json` 與 `report-2.json` 只計本批。`rc1_all.json` 和 `rc2_all.json` 加入 Helium。驗算索引的 checksum 可對照逐局檔的同名欄位。通過驗算代表能依規則重現，日誌無法單獨證明模型身分或工具隔離。

## 重現

在專案根目錄用 Python 3.11 以上執行。驗算以公開日誌和程式重建的表格為準。

~~~sh
python -m magic_tower_eval rc1 verify benchmarks/v1.0-RC1/study/logs
python -m magic_tower_eval rc2 verify benchmarks/v1.0-RC2/study/logs
python -m scripts.rc2_wcr --check
python -m scripts.update_archive --check
~~~
