# RC3　斷因塔長王戰

[玩家題本](player/) · [裁判](../../magic_tower_eval/rc3/) · [24 局資料](../../reports/rc3-261208/) · [六版驗算](../../research/methodology/rc61.md)

P、T 兩塔各有 1F 盲玩與 11F 固定接盤。盲玩每五層開圖，接盤繼承七次選擇。只把公開盤面給玩家，保留題號、開始方式、模型設定與試次供主持人核對。

~~~sh
python -m magic_tower_eval rc3 prompt P --self
python -m magic_tower_eval rc3 prompt T
python -m magic_tower_eval rc3 verify reports/rc3-261208/cases.csv
~~~

RC3 與 RC2 共用指令處理和重播流程。裁判分別核對版本、戰鬥規則及題本。RC3 保留十分之一 HP 精度。[主持人筆記與獨立驗算（含解答）](REVIEW.md)
