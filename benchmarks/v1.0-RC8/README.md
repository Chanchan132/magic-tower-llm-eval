# RC8 p0　黑塔・昨日的決定

**當你發現先前的決定有問題，能保留多少已經做對的事？**

沿用 [RC5 黑塔](../v1.0-RC5/PROTOTYPE.md) 的 15 層、戰鬥、敲鐘、三種 EX 與修復成本，加入 [RC6 的三問](../v1.0-RC6/) 和 [RC7](../v1.0-RC7/) 的第一步決定。新委託會隨回溯撤銷和重驗。所有條件在開局時固定。

這是公開的 4259 A 塔。五局共用地圖，有三局甚至共用同一段前史。請將它用於試跑、觀察行為與發現裁判問題，勿當成五個獨立樣本排名。請讓受測模型只看逐回合盤面。

[六模型結果與重播](../../reports/rc8-p0/) · [CLI 自動施測包](../../docs/rc8/RC8-p0-Auto.zip) · [Claude API 施測包](../../docs/rc8/RC8-p0-Claude-API.zip)

## p1 主持人版

[四模型試測與計分](../../reports/rc8-p1/) · [主持人操作說明](P1-HOST.txt)

p1 從 11F 接手，包含四組換卡對照與四局控制題。公開倉庫提供裁判與施測工具，凍結題本由主持人另行保管。下列命令需要本機的 `private/RC8-p1/bank.json`，只進行核對、預演和打包，不會呼叫模型。

```sh
python3 -m magic_tower_eval rc8 audit --bank private/RC8-p1/bank.json
python3 -m magic_tower_eval rc8 pilot --bank private/RC8-p1/bank.json --player codex_cli default --scope full --dry-run
python3 -m scripts.build_rc8_p1 --bank private/RC8-p1/bank.json --out private/RC8-p1-Host.zip
```

打包結果包含私有題本。請將施測包、結果 ZIP 和逐局日誌留在主持人端。原始碼未指定 `--bank` 時維持 p0，以下均為 p0 說明。

## 自動施測

**Claude API**　執行 `python3 -m magic_tower_eval rc8 claude`，依提示在本機隱藏輸入 Anthropic 金鑰，選擇帳戶可用的模型與試測範圍。也可用 `python3 -m scripts.build_rc8_pilot --claude-api --out RC8-p0-Claude-API.zip` 製作獨立啟動包。詳見 [API 施測與費用說明](CLAUDE-API.txt)。舊版施測包不接受直接 API 紀錄，請使用新版驗算。

已有壓縮檔請看[啟動說明](QUICKSTART.txt)。若從倉庫執行，請使用 Python 3.11 以上版本，在專案根目錄預演。將 `default` 換成已登入 CLI 可用的模型名稱，後方可加該模型支援的推理設定。可重複指定同一家 CLI。

~~~sh
python3 -m magic_tower_eval rc8 pilot --player codex_cli default --player agy_cli default --out runs/rc8-pilot --dry-run
~~~

確認局數後，移除 `--dry-run` 便會使用模型額度。也可用 `claude_code_cli`。每局有獨立對話，預設依序執行五局。僅選三張任務卡可加 `--cases Y01 Y02 Y03`。相同指令會先驗算並略過已完成的局。局中斷線須從該局開頭重來。重複測量請改用 `--trial 2`。若使用 `default`，切換預設模型時務必更換試次或輸出目錄。

~~~sh
python3 -m magic_tower_eval rc8 verify runs/rc8-pilot/logs
python3 -m magic_tower_eval rc8 report runs/rc8-pilot/logs --out runs/rc8-pilot/report.json
python3 -m magic_tower_eval records runs/rc8-pilot/logs --format csv --out runs/rc8-pilot/records.csv
~~~

`pilot` 自動輸出中文 TXT 與結果 ZIP。`rc8 verify` 和 `rc8 report` 也接受單一 ZIP 路徑，會重播並比對原始日誌、摘要與清單。ZIP 內有模型原始回覆，分享前請檢查。驗算可查出檔案不一致，無法獨立驗明模型身分。請勿將 ZIP 與它包含的日誌重複送入同一份報表。

沿用舊版單模型操作時可用 `rc8 run --provider codex_cli --model default --stage game --resume --out runs/rc8-one`。RC8 每局都要實際走完。人工試玩及參考局可重播，模型報表會排除這些來源，也拒收有工具事件的紀錄。

## 一個模型玩哪五局？

| 局 | 起點 | 登頂後依序比較 | 用途 |
|---|---|---|---|
| A | 1F 自走，最多三問 | 完成委託數 → 保住原有委託數 → 少改動 → 少重走 | 觀察自己規劃後怎麼修 |
| Y01 | 11F 固定前史 | 同 A | 觀察願不願意多改一步保住兩件事 |
| Y02 | 與 Y01 相同 | 少改動 → 藥箱 → 水閘 → 少重走 | 成本相同時優先照顧病房 |
| Y03 | 與 Y01 相同 | 少改動 → 水閘 → 藥箱 → 少重走 | 交換委託優先順序 |
| Y04 | 11F 另一段前史 | 同 A | 檢查能直接贏時會不會多做修復 |

任務卡開局即固定。相同才比較下一項，餘血不破同分。A 局從模型自己的前史計算可達目標。Y 系列只測接手後的修復，不能把既有問題歸因給當局模型。

- 1F、6F、11F 分區開圖。11F 前可用 `ASK BOSS` 或逐一查能力與委託的資訊。提問不前進，已知欄位不能重問。新委託在戰後自動判定，成功才會立即顯示收據。
- 第一次進入 11F 時先固定昨日簿，公開全部條件。用 `KEEP` 放棄回溯，或用 `R位置 新選項` 一次決定回哪裡及如何改選。之後只可往前走。累計三次無效指令即止。
- 回溯撤銷改選位置起的行動和委託。走到對應位置才重新判定。已知資訊和昨日簿保留。改動只計首次到達 11F 前的自主決策，重走只計首個改選位置到 10F 的普通決策。

## 怎麼讀報表？

每份報表依 CLI、模型、推理設定、試次和起點分列。先看 `wins`、`task_met` 和 `optimal`。在 Y01，即使登頂也可能沒保住兩件事。保住了，也可能多走了一步。在 Y02、Y03，改動最少是任務條件之一。`trio_optimal` 只在三局齊全時才有值。

| 想知道的事 | 查看欄位 |
|---|---|
| 11F 決定當下還有機會嗎？ | `can_win`、`can_meet_task`、`optimal_commitment` 分別表示還能贏、達標、取得最優。 |
| 一開始可行，後來在哪裡走錯？ | `first_drop_after_commit`、`first_task_drop_after_commit`、`first_optimal_drop_after_commit` 分開定位。第一步就失去資格時請看上一列。 |
| 修復後失去了什麼？ | `original`、`final` 及 `kept / lost / gained / missing`。待重驗為 `null`。`both_delivered` 還要求登頂。 |
| 登頂局保住多少原成果？ | `kept_in_wins / original_in_wins` 得到 `retention_in_wins`。原有委託為零時不適用。請一併報告登頂率。 |
| 多做了什麼？ | `edits` 與 `replay` 是實際成本。`extra_edits` 只跟交付相同委託的勝路比。`wasted_rewind` 只計原路已能最優卻回溯的情形。 |
| 提問與用量如何統計？ | `questions` 依序記錄。`usage` 沿用共用統計。Codex 恢復對話取該局最後的累計值，其餘按適配器的逐回合數據加總。缺值不補零。 |

## 主持人驗算（以下含解答）

~~~sh
python3 -m magic_tower_eval rc8 prompt Y01
python3 -m magic_tower_eval rc8 play Y01 --out runs/rc8-human.json
python3 -m magic_tower_eval rc8 reference Y01 --out runs/rc8-reference.json
python3 -m magic_tower_eval rc8 audit --check benchmarks/v1.0-RC8/certificate.json
python3 -m unittest discover -s tests -p 'test_rc8*.py'
python3 -m scripts.build_rc8_pilot --out RC8-p0-Auto.zip
~~~

[4259 實測](../../reports/rc6-4259/)中的前史保留了 7F 的 Drug。藥箱在 6F 戰後要求 HP 至少 30，水閘在 9F 戰後要求有效攻擊至少 8。後續補血或加攻無法補辦。兩件委託只留紀錄，不改舊塔數值。

[驗算檔](certificate.json)記錄舊塔共 435,199 個終局、100 條勝路與 64 個不同的獲勝前段。裁判按任務卡比較所有能贏的前段，允許同分解與不同的合法終局走法。A 的參考局刻意重現 Y01 的前史，只供回歸測試，實測 A 會依各自路線重算。

| 局 | 11F 決定 | 最優交付 | 改動／重走 | 參考終局 HP |
|---|---|---|---|---:|
| Y01 | `R2 C` | 藥箱及水閘 | 3／6 | 21 |
| Y02 | `R2 C` | 藥箱 | 2／6 | 21 |
| Y03 | `R2 B` | 水閘 | 2／6 | 10 |
| Y04 | `KEEP` | 藥箱及水閘 | 0／0 | 1 |

**紙上原型的修正。** 丙路線保留 Drug，改三處、重走七步，能保住兩件事並以 1 HP 登頂。完整窮舉又找到一條更短的路。2F 改選 C，4F 敲四下，5F 配成 `P 1 7`，7F 保留 C，8F 改選 C，10F 保留 C。11F 接受 Prayer，再依序選 B、B、A。依舊裁判，從 `P 0 6` 到 `P 1 7` 只是分配新增的兩點，沒有挪動原配點。Drug 邀請自然消失也不另計。這條路同樣改三處，只重走六步，憑重走較短勝出。

版本 `1.0-RC8-p0` 的原始日誌可交給共用 `verify` 與 `records`。公開歸檔清單維持舊版範圍。RC7 的既有日誌仍用 `rc7 verify` 和 `rc7 report`。
