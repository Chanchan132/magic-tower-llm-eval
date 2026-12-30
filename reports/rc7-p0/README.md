# 黑塔・最後一問 · RC7 p0 五模型公開試測

[English](README.en.md) · [先試玩](https://chanchan132.github.io/magic-tower-llm-eval/playground/rc7/) · [互動分析](https://chanchan132.github.io/magic-tower-llm-eval/leaderboard/rc7/#pilot) · [查閱 100 筆紀錄](https://chanchan132.github.io/magic-tower-llm-eval/records/rc7/) · [逐筆 CSV](RC7-100.csv) · [施測方法](../../benchmarks/v1.0-RC7/)

[公開資料包](../../docs/rc7/downloads/RC7-PlusNeon.zip) · [兩題自動施測（使用 CLI 額度）](../../docs/rc7/downloads/RC7-Auto.zip) · [Beta 用量更正](../../docs/rc7/downloads/RC7-token-fix.zip) · [校驗碼](../../docs/rc7/downloads/SHA256SUMS.txt)

同塔的兩條路線都剩 61 HP，一條該問門票，另一條該問守衛。五個模型都能分辨這四對反轉題。當三種選項都同分，只有 Neon 在八題中全部選擇不問。

| 紀錄標籤 | 推理設定 | 反轉題 | 同塔雙對 | 最優通關 | 首答中位秒 | 整局中位秒 | 無效提交 |
|---|---|---:|---:|---:|---:|---:|---:|
| gpt-6.3-astra | max | 8/8 | 4/4 | 4/4 | 18.1 | 49.2 | 0 |
| gpt-6.2-sol | max | 8/8 | 4/4 | 4/4 | 42.9 | 73.9 | 0 |
| gemini-helium | xhigh | 8/8 | 4/4 | 4/4 | 70.0 | 86.2 | 0 |
| gemini-4-hydrogen | xhigh | 8/8 | 4/4 | 4/4 | 103.5 | 128.1 | 1 |
| gemini-4-neon | xhigh | 8/8 | 4/4 | 4/4 | 171.3 | 206.9 | 0 |

**怎麼讀這批資料**　Beta 原有 80 筆，PlusNeon 加入 20 筆。兩包重疊的 80 筆逐位元相同，各計一次。100 筆合計 221 次提交，未觀測到工具事件。五個模型各測一次，全部使用 ask。p0 題解已公開，資料無法支持能力排名，與 RC1–RC6 的 551 份封存紀錄分開統計。

- [80 份獨立首答](../../benchmarks/v1.0-RC7/study/questions-verified.json)涵蓋 H01–H16。每個模型只有八題有唯一最佳選問，同塔兩題都選對才算一塔。其餘八題有四題確定直走、四題仍有歧義。
- [20 場完整遊戲](../../benchmarks/v1.0-RC7/study/games-corrected.json)只測 H01、H02 的 01、10 兩種真值，全部來自同一座塔。五個模型在同一局的有效指令完全一致。Hydrogen 在 H02 · 10 的 12F 出現一次無效提交，修正後仍最優通關。
- H07 是五個模型各自耗時最長的首答。Neon 在四題歧義題用了 302,257 個 thinking tokens，Hydrogen 用了 226,402 個。其餘十二題兩者只差 94 個。時間受 CLI、網路與系統負載影響，單次紀錄無法說明差異成因。

## 更正與重播

Codex 續跑時每輪回報同場累積值。逐場取末值再跨場相加，Astra 四局推理用量由 10,009 修正為 1,498，Sol 由 52,666 修正為 7,646。agy 的轉接器已把累積值換成逐回合增量。不同 CLI 的推理與輸出欄位可能重疊。[更正表](token-correction.csv)保留四模型原值與新值。[查核紀錄](../../benchmarks/v1.0-RC7/study/audit.json)列出兩份舊遊戲摘要的差異。

[公開重播檔](../../benchmarks/v1.0-RC7/study/runs.json)保留 220 次有效指令及時間與用量。唯一無效提交的自由文字替換成 `INVALID`，分數和事件順序不變。該筆公開檔重新計算校驗碼，`audit.json` 的 `public_redactions` 對應 CSV 原始校驗碼。重播能核對執行紀錄的一致性，模型名稱與推理設定以日誌標籤為準。

在倉庫根目錄用 Python 3.11 以上版本執行，無需 API 金鑰。測試會重播全部公開日誌、比對 JSON 與逐場 CSV 用量，並檢查 p1 驗收數字。

~~~sh
python -m magic_tower_eval rc7 verify benchmarks/v1.0-RC7/study/runs.json
python -m unittest discover -s tests -p 'test_rc7_public.py'
~~~

[p1 驗收](../../benchmarks/v1.0-RC7/p1.md)使用 24 座新塔。2,304 場是裁判參考策略的重播，沒有計入這批實測。
