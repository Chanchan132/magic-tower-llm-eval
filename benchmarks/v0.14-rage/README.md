# 狂潮塔 v0.14 · 模型盲玩與策略 bot

15 層，1F、6F、11F 各揭露五層。四個盤面共用同一張地圖。11F 之前，同一個種子、同樣的操作會收到相同文字。六組模型完成 22 局，與原型的程式策略分開呈現。

[六組先導研究](study/) · [23 份完整日誌](pilot/) · [23 局摘要](study/audit.json) · [切換路線重播](https://chanchan132.github.io/magic-tower-llm-eval/experiments/v0.14/)

[共同開場](player/blind.txt) · [測試報告與解答](STUDY.md) · [離線互動報告](report.html) · [完整重播例](replays/)

想先盲玩，請只看下方操作方式。互動報告可下載後以瀏覽器開啟。

## 自己玩，或主持一局

在含有 `magic_tower_eval` 的根目錄執行。需要 Python 3.11 以上，不用安裝第三方套件。在 Windows 上也可以將 `python` 換成 `py -3 -X utf8`。

```sh
python -m magic_tower_eval rage14 play K --seed 7103 --model manual --out runs/K.json
python -m magic_tower_eval verify runs/K.json
```

- 主持人指定 K、M、S、W 之一。省略 `--seed` 會另抽新種子。做配對比較時，兩邊指定相同種子。輸出檔須為新檔。
- 模型只接收裁判印出的當輪公開盤面。每局新對話，局內沿用同一對話。只將回覆的第一行當作指令貼回裁判。檔名、種子、程式、其他局與結束後的摘要都留給主持人。
- 1F、3F、6F、9F、11F、14F 選 A、B 或 C。4F 用 `BELL n` 自選 0–4 下。5F 用 `ALLOC a d c` 分完 2n 點，依序為攻擊、減傷、爆擊。每點爆擊 +5 個百分點，爆擊造成 170% 攻擊力，向下取整。
- 回溯用 `Rf 新指令`，把 f 換成目標樓層。必須改選。保留已開地圖和交手情報，捨棄後來的資源。上限四次，死亡或通關後不能重試。連續三次無效即結束。
- 戰鬥自動進行。15F 的特殊規則跟著 11F 揭露。結束後 JSON 內的 `events` 含每次公開觀測、指令、逐擊效果與最終結果。

## 先用 bot 驗證

```sh
python -m magic_tower_eval rage14 prompt
python -m magic_tower_eval rage14 play M --bot probe --seed 348 --out runs/probe348.json
python -m magic_tower_eval rage14 audit runs/probe348.json
python -m magic_tower_eval rage14 bots --count 5000 --out runs/bots.json --csv runs/games.csv
python -m magic_tower_eval rage14 check --out runs/check.json
python -m magic_tower_eval verify benchmarks/v0.14-rage/replays
python -m unittest discover -s tests -p "test_rage14.py"
```

`bots` 預設每格 1,000 局，`--start` 預設 0。`--count 5000` 可重建本次 14 萬局，重跑請換檔名。CSV 每列包含盤面、bot、種子、結果、餘血、回溯次數及終戰明細。`hero_hits_at_15` 中 `!` 是爆擊，`.` 是普攻。`check` 計算精確勝率、關閉機制的比較及指定出手的反事實結果。`verify` 只接受完整的逐局紀錄，請勿將彙總檔或主持人報表一起送驗。

可用的策略名稱為 `steady`、`guard`、`allcrit`、`mixed`、`timing`、`adapt` 和 `probe`。程式 bot 用於驗證題目，其中兩種會做精確搜尋。這些結果不適用於無工具模型的能力排名。
