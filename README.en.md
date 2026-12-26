# Magic Tower LLM Eval · When should an AI turn back?

[繁體中文](README.md) · **English** · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="what-the-benchmark-measures"></a>

In Faultline Tower, the model learns the final boss’s rules on floor 11. It is still alive, but its last winning route may have closed on floor 4. **Will it keep going? If it turns back, which earlier choices will it keep?**

Magic Tower LLM Eval tests planning and plan revision through replayable decisions. Faultline Tower has 15 floors, reveals five at a time and allows one rewind. The player submits one action per turn. An offline referee enumerates continuations to find when the last forward win disappeared, when the player acted and how few changes would have sufficed.

**[Play a case](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/)** · [Results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/) · [Six-axis comparison](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/#radar) · [Run a study](https://chanchan132.github.io/magic-tower-llm-eval/en/contribute/) · [Data downloads](reports/)

**Results by version**　[RC1](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc1/) · [RC2](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc2/) · [RC3](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc3/) · [RC4](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/) · [RC5](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/) · [RC6](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/)

[Technical notes](research/notes/) · [Methodology](research/methodology/) · [Mathematical derivations](research/math/)

> Spoilers below. For blind play, start with the game or have a host show only the current public observation.

**[RC6.1 engineering guide](research/methodology/rc61.en.md)** · Reproduce the six studies from a single checkout with `python -m scripts.verify_release`. The published rules and scores are unchanged.

## RC6 Black Tower · What would you ask with three questions?

On seed 4259, six models won **9/12** runs with Menu-3 and **12/12** with Effect. On Tower A under Effect, five models won on 1 HP with Drug. Gemini 4 Neon used a single rewind to change two decisions, unlocked Prayer and finished on 21 HP. Changing either one alone left zero winning endings.

[Try the two edits](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#neon) · [Replay both Neon runs](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=56&right=57&step=12) · [All ten Neon results](reports/neon-4259.md) · [RC6 profiles](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/?study=rc6&a=gemini-4-neon&b=gpt-6.3-astra#radar)

[Replay Astra and Sol on 8F](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=31&right=33&step=10) · [Compare the 24 runs](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#pairs) · [Simulate a stronger boss](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc6/#plus-one) · [Analysis and replay data](reports/rc6-4259/README.en.md)

## RC5 Black Tower · When to rewind and which decision to change

At the first 11F reveal, none of the 36 original plans had a forward win. All 23 rewinds under Hint and Hint+ came on 14F. With Full, all 12 rewound immediately at 11F. Wins rose from **6/12 to 10/12 to 12/12**, with 3, 5 and 11 optimal clears.

Moving those 23 rewinds earlier with later commands fixed saved 54 moves and added no wins. We report the simulations separately. Each condition ran once on seed `4259`. Hint+ was designed after seeing the baseline. RC4 standings are unchanged.

[Replay Astra’s two rewinds](https://chanchan132.github.io/magic-tower-llm-eval/en/replay/?left=0&right=10&step=11) · [Information sensitivity](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/#sensitivity) · [Six axes](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/#radar) · [36 runs and replay analysis](reports/rc5-4259/README.en.md) · [Command traces](reports/rc5-4259/traces.csv)

## RC4 · All five rewound to the right floor. Why did one lose?

[Compare seeds](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/#rc4) · [330 records and verification](benchmarks/v1.0-RC4/study/README.en.md) · [Study guide and referee](benchmarks/v1.0-RC4/README.en.md)

Five settings completed 22 tasks each on seeds `4203` and `4259`. **139/140 optimal wins, 40/40 independent diagnoses and 39/40 strict fixed replays.** Of 20 blind runs, three won directly. All 17 that needed recovery rewound immediately on floor 11 and achieved an optimal repair.

[Seed 5303](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/?seed=5303#rc4) adds 110 records from the same five settings. Helium cleared A directly. The other nine blind runs rewound immediately at floor 11 and recovered optimally. The main comparison still covers only 4203 and 4259.

The only loss came in a fixed handoff. All five rewound to floor 4 and gave the same first three commands. Astra chose armor on floor 8, closing the last winning route. The other four healed and won with 2 HP. [Change the choices on floors 8 and 10](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc4/#rc4-b2).

Each task had one trial. Hydrogen gave the correct fields in one replay but Markdown fences failed the strict JSON check. Read these measures separately.

~~~sh
python -m magic_tower_eval rc4 verify benchmarks/v1.0-RC4/study/logs
~~~

## RC3 · One plan, two long boss fights

The same 11F handoff wins directly with 0.1 HP on P. On T it takes one edit at 7F. The four settings completed 16 initial runs, with eight follow-up runs for the two GPT models. [Compare the trials](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc3/) · [24 verified outcomes](reports/rc3-261208/)

## RC2 · All 13 blind runs won. Five required a rewind.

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

## RC1 · Can a player also diagnose the problem?

Seven settings played the same eight handoffs and answered separate diagnosis prompts in fresh sessions. **All 56 handoffs ended in wins**, with minimal edits on 42 dead ends and no unnecessary rewinds on 14 viable starts. All seven finished with 45/216 winning endings and a WCR score of 20.83.

**54/56 diagnoses passed strict grading.** Opus surrounded two JSON answers with Markdown fences. Both passed a separate check after removing only the fences. The original scores stand. A rewind alone cannot tell us when the player realized the plan had failed.

[RC1 analysis and 112 logs](benchmarks/v1.0-RC1/study/README.en.md) · [Handoff and diagnosis protocol](benchmarks/v1.0-RC1/README.en.md) · [1F policy bot](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc1/#probe)

## Verify locally

Run at the repository root with Python 3.11 or later. These checks use the standard library and require no API key.

~~~sh
python -m scripts.verify_release
python -m magic_tower_eval rc6 report reports/rc6-4259/runs.json
~~~

The first command checks 551 records across RC1–RC6, including diagnosis and simulation tasks. It also checks all 1,109 RC5/RC6 submissions against the web replay. The second groups the 24 RC6 runs by model and condition, keeping combat deaths and invalid-command terminations separate.

[Reproduction](https://chanchan132.github.io/magic-tower-llm-eval/en/contribute/) · [Method](https://chanchan132.github.io/magic-tower-llm-eval/en/method/) · [Mathematical model](https://chanchan132.github.io/magic-tower-llm-eval/en/method/math/) · [Issues](https://github.com/Chanchan132/magic-tower-llm-eval/issues)

<a name="a-concrete-example-v010-saltwatch-tower"></a>

## Repository guide

| Purpose | Location |
|---|---|
| Protocols and raw evidence | [benchmarks/](benchmarks/) for RC1, RC2 and RC4 · [Redacted RC3, RC5 and RC6 records](reports/) |
| Cross-version downloads | [reports/rc1-rc2/](reports/rc1-rc2/) contains Excel, CSV and JSON |
| Referees, specifications and tests | [magic_tower_eval/](magic_tower_eval/) · [specs/](specs/) · [tests/](tests/) |
| Site and report generation | [docs/](docs/) · [scripts/](scripts/) |
| v0.1–v0.10 | [Archived cases and referees](benchmarks/archive/) · [Runs since v0.3](results/) · [Saltwatch replay](https://chanchan132.github.io/magic-tower-llm-eval/en/v0.10-replay/#replay) |
| v0.11–v0.14 | [Partial information and risk](benchmarks/) · [Technical notes](research/notes/) · [Research history](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/) |

Please cite the version, settings and records used. [Citation](CITATION.cff) · [Apache 2.0](LICENSE)
