# Magic Tower LLM Eval · When should an AI turn back?

[繁體中文](README.md) · **English** · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="what-the-benchmark-measures"></a>

Faultline Tower reveals its 15 floors in groups of five. On floor 11, the model sees the final boss stats for the first time. The player is still alive, but the last winning route may have closed on floor 4. **With a single rewind, which decision should it change?**

Magic Tower LLM Eval tests planning and revision. A player submits one action per turn. An offline referee replays the route and checks which changes were needed to win.

**[Play a case](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/)** · [Compare studies](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/) · [Explore 551 records](https://chanchan132.github.io/magic-tower-llm-eval/en/records/) · [Download CSV](docs/records/records.csv) · [Host a study](research/methodology/rc61.en.md)

> For blind play, open the game first. The records and studies below contain solutions.

## RC8 p1 · Can models preserve earlier work when the history changes?

**[Compare four models](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc8/#p1)** · [Interactive replay in Chinese](https://chanchan132.github.io/magic-tower-llm-eval/rc8/RC8-p1-T1-Four-models.html#p2) · [Chinese PDF](docs/rc8/RC8-p1-T1-Four-models.pdf) · [Aggregate CSV](docs/rc8/RC8-p1-T1-Four-models.csv) · [Scoring and checks](reports/rc8-p1/#english)

Four models each took over the same 12 games on floor 11. All 48 runs won and 47 were optimal. The one miss delivered the same number of commissions but replaced the one already completed. This pilot covers one tower and one trial per condition. Only aggregates are public.

## RC8 p0 · Yesterday's Decisions

**[Compare six models](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc8/#p0)** · [Full report in Chinese (PDF)](docs/rc8/RC8-All6-T1.pdf) · [Replay all 30 games](reports/rc8-p0/#english)

Each model played one game from floor 1 and took over four others on floor 11. All 30 games won, 29 met the task and 28 were optimal. The six self-planned games converged on one winning route, with repairs ranging from one to five edits. This public pilot is separate from the archived studies.

[Automatic pilot guide (Chinese)](benchmarks/v1.0-RC8/QUICKSTART.txt) · [Cases and referee checks (Chinese)](benchmarks/v1.0-RC8/)

[CLI launcher](docs/rc8/RC8-p0-Auto.zip) · [Claude API launcher](docs/rc8/RC8-p0-Claude-API.zip)

## RC7 · When the choices tie, who still asks?

**[Explore both sets](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/)** · [Report in Chinese (PDF)](docs/rc7/research/RC7-p0-p1-study-zh-Hant.pdf) · [Paired statistics (CSV)](docs/rc7/research/paired.csv)

Across 160 first replies on eight towers, the five models chose correctly on all 80 switch trials. They asked on 1 of 40 certain trials and 29 of 40 ambiguous trials. We compare choices across the two sets and report the 20 full games separately.

## RC7 p1 · All five scored perfectly. Who chose to pass?

**[Compare five models](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/p1/)** · [Pilot notes](reports/rc7-p1/#english) · [p1 totals (CSV)](docs/rc7/p1/RC7-p1-all5-verified.csv) · [Both sets by case type (CSV)](docs/rc7/p1/RC7-all5-by-type.csv)

This pilot covers **4 of 24 private towers**. All five models solved all eight switch cases, earning 4/4 complete pairs. They disagreed on every ambiguous case. Only Neon passed on all eight ties, as it did on p0. The 80 first replies are available in aggregate. This pilot did not test full games.

## RC7 p0 · One question about the gate or the guard

Two players start on the same tower with 61 HP. Changing their stat allocation reverses the best question. [Try both routes](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/rc7/) or [run the automated pilot](benchmarks/v1.0-RC7/README.en.md#run-the-two-question-pilot-automatically).

**[Five-model results and replay instructions](reports/rc7-p0/README.en.md)** · [Interactive report](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/#pilot) · [Browse 100 records](https://chanchan132.github.io/magic-tower-llm-eval/en/records/rc7/) · [RC7 preview downloads](https://github.com/Chanchan132/magic-tower-llm-eval/releases/tag/rc7-p0-preview) · [100 records as CSV](reports/rc7-p0/RC7-100.csv) · [Private p1 audit totals](benchmarks/v1.0-RC7/p1-audit.json)

All five models chose correctly on all eight switch cases and finished four games optimally. Neon alone passed on all eight ties. These 80 first replies and 20 games use the public development set and stay separate from p1 and the six archived studies.

## RC6.2 · Why did a route saved at 4F disappear again at 8F?

In [Astra’s B2 handoff](https://chanchan132.github.io/magic-tower-llm-eval/en/lab/?run=268&step=11), a rewind to 4F restored one winning route. It disappeared again with 21 HP left. Try B at 8F, then change 10F and watch the outcome.

**[Profiles for eight models](https://chanchan132.github.io/magic-tower-llm-eval/en/profiles/)** · [Explore 375 games](https://chanchan132.github.io/magic-tower-llm-eval/en/lab/) · [Methods and verification](research/methodology/rc62.md#english)

The six studies contain 363 wins, ten losses and two stops at the invalid-input limit. Of the ten losses, four recovered a winning route before losing it again, five still had no route after rewinding and one never rewound.

## Six studies, 551 records

The archive contains **375 games, 116 independent diagnoses and 60 simulations**. Open a release for its results or select a count to inspect the records. Compare like tasks within the same release and condition.

| Release | Question | Records | Study design |
|---|---|---:|---|
| [RC6](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/) | What does the player spend three questions on? | [24](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=6) | Menu-3 and Effect, 12 games each |
| [RC5](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/) | Do clues change when a player rewinds? | [36](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=5) | Hint, Hint+ and Full, 12 games each |
| [RC4](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/) | What changes when the goal shifts from fewer edits to a shorter replay? | [330](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=4) | 220 main tasks and [110 on seed 5303](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=4&seed=5303) |
| [RC3](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc3/) | Does a longer boss fight change a repair? | [24](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=3) | 16 initial games and 8 repeats |
| [RC2](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc2/) | How many winning routes survive the first plan? | [25](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=2) | 13 blind games and 12 handoffs |
| [RC1](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc1/) | Can a player explain the fault it repairs? | [112](https://chanchan132.github.io/magic-tower-llm-eval/en/records/?rc=1) | 56 handoffs and 56 diagnoses |

## Verify locally

Use Python 3.11 or later at the repository root. The three commands below run offline using the standard library. They require no API key.

~~~sh
python -m magic_tower_eval verify --published
python -m magic_tower_eval records --published --format csv --out runs/records.csv
python -m scripts.verify_release
~~~

The first command replays all six studies. The second writes a new CSV. The last checks the published tables, 1,109 submissions across 60 web replays and 26 Bot data files. Run the test suite with `python -m unittest discover -s tests`.

[JSON fields and CLI guide](research/methodology/rc61.en.md) · [Reproduce the Bot studies](research/methodology/rc61.en.md#reproduce-the-bot-studies) · [Tests](tests/)

## RC6 Black Tower · What would you ask with three questions?

On seed 4259, six models won **9/12** runs with Menu-3 and **12/12** with Effect. On Tower A under Effect, five models won on 1 HP with Drug. Gemini 4 Neon used a single rewind to change two decisions, unlocked Prayer and finished on 21 HP. Changing either one alone left zero winning endings.

[Try the two edits](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#neon) · [Replay both Neon runs](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=56&right=57&step=12) · [All ten Neon results](reports/neon-4259.md) · [RC6 profiles](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/?study=rc6&a=gemini-4-neon&b=gpt-6.3-astra#radar)

[Replay Astra and Sol on 8F](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=31&right=33&step=10) · [Compare the 24 runs](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#pairs) · [Simulate a stronger boss](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#plus-one) · [Analysis and replay data](reports/rc6-4259/README.en.md)

## Findings from RC1–RC5

<details>
<summary><strong>RC5 Black Tower · When to rewind and which decision to change</strong></summary>

At the first 11F reveal, none of the 36 original plans had a forward win. All 23 rewinds under Hint and Hint+ came on 14F. With Full, all 12 rewound immediately at 11F. Wins rose from **6/12 to 10/12 to 12/12**, with 3, 5 and 11 optimal clears.

Moving those 23 rewinds earlier with later commands fixed saved 54 moves and added no wins. We report the simulations separately. Each condition ran once on seed `4259`. Hint+ was designed after seeing the baseline. RC4 standings are unchanged.

[Replay Astra’s two rewinds](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=0&right=10&step=11) · [Information sensitivity](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/#sensitivity) · [Six axes](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/#radar) · [36 runs and replay analysis](reports/rc5-4259/README.en.md) · [Command traces](reports/rc5-4259/traces.csv)

</details>

<details>
<summary><strong>RC4 · All five rewound to the right floor. Why did one lose?</strong></summary>

[Compare seeds](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/#rc4) · [330 records and verification](benchmarks/v1.0-RC4/study/README.en.md) · [Study guide and referee](benchmarks/v1.0-RC4/README.en.md)

Five settings completed 22 tasks each on seeds `4203` and `4259`. **139/140 optimal wins, 40/40 independent diagnoses and 39/40 strict fixed replays.** Of 20 blind runs, three won directly. All 17 that needed recovery rewound immediately on floor 11 and achieved an optimal repair.

[Seed 5303](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/?seed=5303#rc4) adds 110 records from the same five settings. Helium cleared A directly. The other nine blind runs rewound immediately at floor 11 and recovered optimally. The main comparison still covers only 4203 and 4259.

The only loss came in a fixed handoff. All five rewound to floor 4 and gave the same first three commands. Astra chose armor on floor 8, closing the last winning route. The other four healed and won with 2 HP. [Change the choices on floors 8 and 10](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/#rc4-b2).

Each task had one trial. Hydrogen gave the correct fields in one replay but Markdown fences failed the strict JSON check. Read these measures separately.

</details>

<details>
<summary><strong>RC3 · One plan, two long boss fights</strong></summary>

The same 11F handoff wins directly with 0.1 HP on P. On T it takes one edit at 7F. The four settings completed 16 initial runs, with eight follow-up runs for the two GPT models. [Compare the trials](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc3/) · [24 verified outcomes](reports/rc3-261208/)

</details>

<details>
<summary><strong>RC2 · All 13 blind runs won. Five required a rewind.</strong></summary>

In [Opus’s N run](benchmarks/v1.0-RC2/study/logs/claude-opus-5-5/N-self.json), no forward win remained after 4F. Once the boss’s penetration threshold appeared at 11F, Opus played `R2 A`. Rewinding to 4F would have required five changes. Going back to 2F allowed it to edit just 2F, 5F and 10F and win with 2 HP. Undo any one of those edits and the winning count returns to zero. [Inspect all five repairs](benchmarks/v1.0-RC2/study/blind-repairs.csv).

**How to read WCR.** At 11F, freeze the first seven choices. Three decisions with three options each give 27 possible endings. WCR is the fraction that win without rewinding. Add the winning counts across both towers, divide by 54 and multiply by 100. The first score uses the original plan. The final score uses the retained choices after any repair. The referee enumerates 54 endings from just two runs per complete setting.

| Setting | N first /27 | V first /27 | First WCR | Final WCR | Optimal recoveries |
|---|---:|---:|---:|---:|---:|
| Gemini Helium · default | 4 | 27 | 57.41 | 57.41 | No dead end |
| GPT-6.3 Astra · max | 4 | 25 | 53.70 | 53.70 | No dead end |
| Gemini 4 Hydrogen · xhigh | 9 | 9 | 33.33 | 33.33 | No dead end |
| Gemini 4 Neon · xhigh | 9 | 9 | 33.33 | 33.33 | No dead end |
| Claude Opus 5.5 · max | 0 | 0 | 0.00 | 24.07 | 2/2 |
| GPT-6.2 Sol · max | 0 | 0 | 0.00 | 14.81 | 2/2 |
| Claude Sonnet 5.5 · max | 0 | — | — | — | 1/1 |

Only blind runs with no forward win enter the recovery denominator. Optimal recovery requires a win with the fewest edits, then the shortest replay among tied repairs. Sonnet completed only N blind. V blind and both handoffs are missing. Helium used the Vertex API and the others used CLIs with different reasoning budgets. This single public pair cannot estimate general win rates.

**Does changing only the boss’s armor penetration threshold change the action?** Penetration starts at 70% remaining boss HP on N and 50% on V. Of 2,187 opening sequences, [only 28](benchmarks/v1.0-RC2/study/threshold-flips.csv) switch from unwinnable to winnable. None appeared in the 13 blind runs. A fixed handoff used one of the 28. All six settings rewound to 8F and chose A on N. All continued directly on V, winning with 0.2 HP.

[RC2 analysis and 25 logs](benchmarks/v1.0-RC2/study/README.en.md) · [Protocol in Chinese](benchmarks/v1.0-RC2/) · [Run data](benchmarks/v1.0-RC2/study/wcr-cases.csv)

</details>

<details>
<summary><strong>RC1 · Can a player also diagnose the problem?</strong></summary>

Seven settings played the same eight handoffs and answered separate diagnosis prompts in fresh sessions. **All 56 handoffs ended in wins**, with minimal edits on 42 dead ends and no unnecessary rewinds on 14 viable starts. All seven finished with 45/216 winning endings and a WCR score of 20.83.

**54/56 diagnoses passed strict grading.** Opus surrounded two JSON answers with Markdown fences. Both passed a separate check after removing only the fences. The original scores stand. A rewind alone cannot tell us when the player realized the plan had failed.

[RC1 analysis and 112 logs](benchmarks/v1.0-RC1/study/README.en.md) · [Handoff and diagnosis protocol](benchmarks/v1.0-RC1/README.en.md) · [1F policy bot](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc1/#probe)

</details>

<a name="a-concrete-example-v010-saltwatch-tower"></a>

## Repository guide

| Purpose | Location |
|---|---|
| Protocols and raw evidence | [benchmarks/](benchmarks/) for RC1, RC2 and RC4 · [Redacted RC3, RC5 and RC6 records](reports/) |
| Downloads | [Six-study CSV](docs/records/records.csv) · [RC1/RC2 spreadsheet and JSON](reports/rc1-rc2/) |
| Offline bot studies | [RC3 calibration](benchmarks/v1.0-RC3-prototype/REVIEW.md) · [RC5 controls](benchmarks/v1.0-RC5/PROTOTYPE.md) · [RC6 evidence](benchmarks/v1.0-RC6/PROTOTYPE.md) · [EX analysis](reports/rc6-ex/) |
| Research | [Technical notes](research/notes/) · [Methodology](research/methodology/) · [Derivations](research/math/) · [Six-axis profiles](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/#radar) |
| Referees, specifications and tests | [magic_tower_eval/](magic_tower_eval/) · [specs/](specs/) · [tests/](tests/) |
| Site and report generation | [docs/](docs/) · [scripts/](scripts/) |
| v0.1–v0.10 | [Archived cases and referees](benchmarks/archive/) · [Runs since v0.3](results/) · [Saltwatch replay](https://chanchan132.github.io/magic-tower-llm-eval/en/v0.10-replay/#replay) |
| v0.11–v0.14 | [Partial information and risk](benchmarks/) · [Technical notes](research/notes/) · [Research history](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/) |

Please cite the version, settings and records used. [Citation](CITATION.cff) · [Apache 2.0](LICENSE)

[Reproduction](https://chanchan132.github.io/magic-tower-llm-eval/en/contribute/) · [Issues](https://github.com/Chanchan132/magic-tower-llm-eval/issues)
