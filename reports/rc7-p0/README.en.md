# RC7 p0 · One Last Question

[繁體中文](README.md) · [100 records as CSV](RC7-100.csv) · [Protocol and automatic pilot](../../benchmarks/v1.0-RC7/README.en.md) · [Play both routes](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/rc7/) · [Interactive results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/#pilot) · [Browse 100 records](https://chanchan132.github.io/magic-tower-llm-eval/en/records/rc7/)

[Public data ZIP](../../docs/rc7/downloads/RC7-PlusNeon.zip) · [Pilot launcher (uses CLI quota)](../../docs/rc7/downloads/RC7-Auto.zip) · [Beta corrections](../../docs/rc7/downloads/RC7-token-fix.zip) · [Checksums](../../docs/rc7/downloads/SHA256SUMS.txt)

All five models chose the unique best question on all eight switch cases and solved both cases on every tower. Only Neon passed on every tie. The 80 original Beta logs are byte-identical to the matching files in PlusNeon. The latter adds 20 Neon trials. The 100 records span 221 submissions and zero observed tool events.

| Log label | Effort | Both correct by tower | Optimal games | Median first reply in seconds | Median game in seconds | Invalid submissions |
|---|---|---:|---:|---:|---:|---:|
| gpt-6.3-astra | max | 4/4 | 4/4 | 18.1 | 49.2 | 0 |
| gpt-6.2-sol | max | 4/4 | 4/4 | 42.9 | 73.9 | 0 |
| gemini-helium | xhigh | 4/4 | 4/4 | 70.0 | 86.2 | 0 |
| gemini-4-hydrogen | xhigh | 4/4 | 4/4 | 103.5 | 128.1 | 1 |
| gemini-4-neon | xhigh | 4/4 | 4/4 | 171.3 | 206.9 | 0 |

- [80 separate first replies](../../benchmarks/v1.0-RC7/study/questions-verified.json) cover H01–H16 in ask mode. Eight handoffs have a unique optimum. All legal queries tie on the other eight.
- [20 complete games](../../benchmarks/v1.0-RC7/study/games-corrected.json) cover H01 and H02 in worlds 01 and 10, all on one tower. The five models took identical accepted actions within each game. Hydrogen recovered from one invalid reply on floor 12 of H02 · 10.
- H07 was the slowest first reply for every model. Neon and Hydrogen recorded 302,257 and 226,402 thinking tokens respectively on the four ambiguous handoffs. Their totals on the other twelve differed by just 94 tokens.

These public development cases have one trial per condition. Timing includes CLI overhead and can vary with system load. The results do not establish a capability ranking. They remain separate from the 551 archived records. The [private p1 audit](../../benchmarks/v1.0-RC7/p1-audit.json) covers reference policies only.

## Corrections and reproduction

Codex reports cumulative usage on resume. Summing final counters across four games changes Astra’s reasoning total from 10,009 to 1,498 and Sol’s from 52,666 to 7,646. The agy adapter already stores increments. See the [field-level corrections](token-correction.csv) and [source audit](../../benchmarks/v1.0-RC7/study/audit.json). Provider fields can overlap and differ in meaning.

[Public replay data](../../benchmarks/v1.0-RC7/study/runs.json) retains all 220 accepted commands and the telemetry. Free text on the one rejected turn was replaced with `INVALID`. The replay event, timing and score are unchanged. The `public_redactions` entry in `audit.json` maps the source CSV checksum to the recomputed public checksum. Verification establishes consistency. Provider, model and effort labels come from the logs.

Run the following from the repository root with Python 3.11 or later. The tests replay the public logs, compare both reports and CSV usage, and check p1 audit totals offline.

~~~sh
python -m magic_tower_eval rc7 verify benchmarks/v1.0-RC7/study/runs.json
python -m unittest discover -s tests -p 'test_rc7_public.py'
~~~
