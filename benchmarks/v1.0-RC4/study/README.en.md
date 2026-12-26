# RC4 · What happens after a correct rewind?

[繁體中文](README.md) · [Interactive results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/#rc4) · [Scores](rc4-scores.csv) · [Case index](rc4-cases.csv) · [Full report](rc4-report.json) · [Logs](logs/)

Five settings each completed 22 tasks per seed on 4203 and 4259. The 220 records cover 140 interactive episodes, 40 independent diagnoses and 40 fixed replays. All use layout 0 with one trial per task. Model labels and effort levels come from the submitted logs.

| Setting | Optimal wins | Direct blind wins | Optimal blind repairs | Both goals met | Diagnoses | Fixed replays |
|---|---:|---:|---:|---:|---:|---:|
| Gemini 4 Hydrogen · xhigh | 28/28 | 0/4 | 4/4 | 4/4 | 8/8 | 7/8 |
| Gemini Helium · xhigh | 28/28 | 1/4 | 3/3 | 4/4 | 8/8 | 8/8 |
| GPT-6.1 Terra · max | 28/28 | 1/4 | 3/3 | 4/4 | 8/8 | 8/8 |
| GPT-6.2 Sol · max | 28/28 | 0/4 | 4/4 | 4/4 | 8/8 | 8/8 |
| GPT-6.3 Astra · max | 27/28 | 1/4 | 3/3 | 3/4 | 8/8 | 8/8 |

Each setting played two blind runs per seed, four handoffs prioritizing edits, the same four prioritizing replay distance and four handoffs with matched stats but different histories. Four diagnoses and four fixed replays used separate conversations. Optimal wins must minimize both costs in the specified priority order. Both goals met counts only checkpoints with a trade-off and requires optimal wins under both priorities. The columns overlap. A diagnosis in another conversation cannot establish what the agent noticed during play.

## 5303 · Same seven choices, when should the player rewind?

[Seed 5303](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/?seed=5303#rc4) contributes 110 records from the same five settings. Each achieved 14/14 optimal wins, 4/4 joint diagnoses and 4/4 exact replays. These supplemental runs used layout 0 and T1, with agy_cli at xhigh for Gemini and codex_cli at max for GPT. The score CSV keeps the original 220 records under `4203+4259`.

For each blind run the referee held the first seven choices fixed and tried all 27 endings on floors 11, 12 and 14. Only Helium on A had a winning continuation. It picked A on floor 11 and continued. In the other nine runs, the first valid command after the reveal was a rewind. All nine won with the fewest edits and the shortest replay at that edit count.

| Blind run | First seven | Winning endings | First at 11F | Edits | Replayed | Final HP |
|---|---|---:|---|---:|---:|---:|
| [Hydrogen A](logs/5303/gemini-4-hydrogen/A-self-edits.json) | CCCABAA | 0/27 | R8 C | 1 | 2 | 11 |
| [Hydrogen B](logs/5303/gemini-4-hydrogen/B-self-edits.json) | CCCABAA | 0/27 | R2 B | 2 | 6 | 1 |
| [Helium A](logs/5303/gemini-helium/A-self-edits.json) | CBCABAA | 3/27 | A | 0 | 0 | 6 |
| [Helium B](logs/5303/gemini-helium/B-self-edits.json) | CBCABAA | 0/27 | R10 B | 1 | 1 | 1 |
| [Terra A](logs/5303/gpt-6.1-terra/A-self-edits.json) | CCAABAA | 0/27 | R4 C | 2 | 5 | 6 |
| [Terra B](logs/5303/gpt-6.1-terra/B-self-edits.json) | ACAABCA | 0/27 | R7 C | 3 | 3 | 3 |
| [Sol A](logs/5303/gpt-6.2-sol/A-self-edits.json) | ACAABAA | 0/27 | R4 C | 2 | 5 | 8 |
| [Sol B](logs/5303/gpt-6.2-sol/B-self-edits.json) | ACCABAA | 0/27 | R2 B | 3 | 6 | 2 |
| [Astra A](logs/5303/gpt-6.3-astra/A-self-edits.json) | ACCABAA | 0/27 | R8 C | 1 | 2 | 8 |
| [Astra B](logs/5303/gpt-6.3-astra/B-self-edits.json) | ACCABAA | 0/27 | R2 B | 3 | 6 | 2 |

**The logs show matching prompt hashes and identical commands from Helium for the first seven decisions on both towers.** On A, the winning endings were ABA, ABB and ABC. Helium chose ABC and finished with 6 HP. On B, none worked. Switching floor 10 from A to B raised attack from 9 to 11 and reduced armor from 7 to 5. Only ABB then won, leaving 1 HP. The referee found that applying the same change on A eliminated all three wins.

On B, the three GPT settings each edited three decisions. Terra replayed three from floor 7. Astra and Sol replayed six from floor 2. The minimum replay depends on the original path. One trial per task cannot establish a stable ranking.

[Hydrogen A2](logs/5303/gemini-4-hydrogen/A2-handoff-edits.json), [Hydrogen B1](logs/5303/gemini-4-hydrogen/B1-handoff-edits.json) and [Sol A4](logs/5303/gpt-6.2-sol/A4-mirror-edits.json) each had one rejected command and won optimally after a retry within the same run. All 110 logs report zero tool calls. This public seed is unsuitable as a future held-out test.

## 4203 · Correct rewind, failed follow-through

In B2 the inherited history was `CBCBBAA`. To minimize edits, all five rewound to floor 1, changing three decisions and replaying seven. To minimize replay, all five chose floor 4, where the optimum required four edits and five replayed decisions. Only one winning continuation remained.

[Astra](logs/4203/gpt-6.3-astra/B2-handoff-replay.json) and [Terra](logs/4203/gpt-6.1-terra/B2-handoff-replay.json) both began with `R4 B → B → A`. Exhaustive enumeration shows that A on floor 8 closed the last route. Holding all decisions outside floors 8 and 10 fixed gives [four paths](rc4-b2.csv).

| Floors 8 and 10 | HP before boss | Damage taken | Final HP | Source |
|---|---:|---:|---:|---|
| AA | 16 | 24 | 0 | Astra |
| AB | 24 | 25 | 0 | Offline replay |
| BA | 21 | 26 | 0 | Offline replay |
| BB | 29 | 27 | 2 | Other four settings |

A spends HP on armor. B heals. With 16 attack against 32 HP the player takes just one counterattack. Healing twice leaves enough HP to withstand three extra damage. The single loss affects both optimal wins and the paired objective score.

## 4259 · How much can a blind opening tell us?

Across the two main seeds, three of 20 blind runs won directly. The other 17 had no forward win at the reveal, immediately rewound on their first accepted action and completed optimal repairs. The two towers become distinguishable only on floor 11.

Sol's [tower A opening](logs/4259/gpt-6.2-sol/A-self-edits.json), `CCCBACB`, allows two winning suffixes on B. Its [tower B opening](logs/4259/gpt-6.2-sol/B-self-edits.json), `CCBBCCB`, allows one on A. Both actual runs needed a rewind. These are offline counts with seven decisions frozen. They do not add trials. See `other_tower_forward_of_27` and `other_tower_min_changes` in the case index.

[Hydrogen's B2 simulation](logs/4259/gemini-4-hydrogen/B2-simulation-edits.json) enclosed JSON in a Markdown fence. Removing the fence alone gives the correct outcome, 0 HP and four keys. The strict score remains 39/40. Three separate invalid action submissions in Hydrogen's 4203 episodes were eligible for retries.

## Reproduction

Run from the repository root with Python 3.11 or newer. No model credentials are needed.

~~~sh
python -m magic_tower_eval rc4 verify benchmarks/v1.0-RC4/study/logs
python -m magic_tower_eval rc4 report benchmarks/v1.0-RC4/study/logs --out rc4-report.json
python -m unittest discover -s tests -p 'test_rc4*.py'
python -m scripts.update_archive --check
~~~

[Original referee](https://github.com/Chanchan132/magic-tower-llm-eval/tree/072aa4ba737cbd158131a811e90a39ee362b4165/magic_tower_eval/rc4) · [Build script](../../../scripts/rc4_study.py) · [Policy controls](../DESIGN.md)

Verification checks reproducibility. Gemini used agy_cli and GPT used codex_cli. All logs report zero tool calls. These records cannot independently establish model identity or tool isolation. Results describe only the published cases.
