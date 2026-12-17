# Magic Tower LLM Eval: When should an AI turn back?

[繁體中文](README.md) · **English** · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="what-the-benchmark-measures"></a>

**When an AI plan fails, can the model identify where the last winning route disappeared and fix it with the fewest changes?**

[**Try Faultline Tower**](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/) · [Results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/) · [Method](https://chanchan132.github.io/magic-tower-llm-eval/en/method/) · [Research history](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/) · [Contribute](https://chanchan132.github.io/magic-tower-llm-eval/en/contribute/)

## v1.0-RC3 prototype · Longer boss fights

[Four-run guide (Chinese)](benchmarks/v1.0-RC3-prototype/) · [Player openings](benchmarks/v1.0-RC3-prototype/player/) · [Python judge](magic_tower_eval/rc3/)

The two bosses differ in HP and flat defense. Both use the same phased armor penetration. The player sees each block of five floors on entry and learns the boss stats on floor 11. Run each tower once from floor 1 and once from a shared floor 11 checkpoint. Winning fights take 16 to 24 automatic rounds. This prototype has no leaderboard results.

## v1.0-RC2 · Boss armor penetration

[Four-run protocol (Traditional Chinese)](benchmarks/v1.0-RC2/) · [Opening prompts](benchmarks/v1.0-RC2/player/) · [Python judge](magic_tower_eval/rc2/)

The two towers differ only in when the final boss starts ignoring part of the player's armor. Run each from floor 1 and from a shared floor 11 checkpoint. The report separates the model's own decisions from repairs to an inherited plan.

## v1.0-RC1 · Faultline Tower

One decision can close the last path to victory long before a player sees a locked gate. In case 7103 J, the last path closes on floor 5. Rewinding to floor 5 takes two edits. Returning to floor 2 takes just one. Both plans win.

The Python referee checks all 59,049 routes per case. Play and diagnosis run in separate sessions. We score a viable repair, a minimal repair and a completed run separately. Blind play and fixed checkpoints have separate denominators.

**[Six settings on RC1](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/)** · All 48 fixed handoffs ended in wins, including 36 minimal repairs. Of 48 independent diagnoses, 46 passed every check. The operator attributed both invalid answers to Markdown fences. [Analysis and evidence](benchmarks/v1.0-RC1/study/README.en.md) include 16 replayable Astra records and aggregate results for the other 80 records.

**[Separate 1F policy test](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/#probe)** · A bot that only reads the current choices won all eight public cases and 134/160 additional cases. It starts with a clean slate. The models took over at 11F. [Bot code](scripts/rc1_probe.py) · [168 runs](benchmarks/v1.0-RC1/study/self-probe.csv)

[Host guide](benchmarks/v1.0-RC1/README.en.md) · [Code](magic_tower_eval/rc1/) · [Evidence](benchmarks/v1.0-RC1/evidence/) · [Examples](benchmarks/v1.0-RC1/examples/)

## Research history · v0.1–v0.14

[Six stages](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/) follow the progression from resource choices and counterfactual replay to automated tests, longer horizons, partial information and risk. [Earlier model runs](https://chanchan132.github.io/magic-tower-llm-eval/en/models/) stay with their original protocols.

**[v0.14 Rage Tower](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/v0.14/)** · One extra boss HP turns all 28 guaranteed wins in K into guaranteed losses in M. Six model settings yielded 22 wins in 23 completed runs, with one missing (Opus M timed out twice). [Compare runs](https://chanchan132.github.io/magic-tower-llm-eval/en/models/?v=v0.14) · [Audit and methods](benchmarks/v0.14-rage/study/) · [CSV with 23 verified full logs](docs/experiments/v0.14/transfer.csv)

Explore [the mathematical model](docs/mathematical-model.md) and [try the nine-route calculator](https://chanchan132.github.io/magic-tower-llm-eval/en/method/math/). Both distinguish the chance of winning before a move from its outcome on a fixed seed.

The site, playable demo and replay support English and Traditional Chinese. The original prompts, replies and most field notes remain in their source language. The CLI, raw JSON and linked CSV files are available for independent analysis.

<a name="a-concrete-example-v010-saltwatch-tower"></a>

### Read a historical trace

In one [Saltwatch run](results/v0.10/), Terra took an attack upgrade on floor 2. The player was still alive, but every forward route now lost. On floor 14, it issued `R2 C`, rewound to floor 2, drank the potion and finished with 2 HP.

The referee can identify **when the last winning route disappeared, when the agent acted and whether its repair worked**. A trace alone cannot tell us when the agent noticed the problem.

The [Tide Lantern pair](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/v0.8/) starts with the same recorded moves. Changing the final guard’s HP by one leaves three forward wins in one case and none in the other. This lets us check for unnecessary rewinds as well as missed rescues.

| Goal | Start here |
| --- | --- |
| Play or inspect a run | [Tide Lantern](https://chanchan132.github.io/magic-tower-llm-eval/en/play/) · [Saltwatch replay](https://chanchan132.github.io/magic-tower-llm-eval/en/v0.10-replay/#replay) |
| Evaluate a model | [Task index](benchmarks/) · [Reproduction guide](docs/reproduction.md) |
| Compare results within a version | [Archive](results/) · [v0.9 paired runs](results/v0.9/runs.csv) · [v0.10 single tower](results/v0.10/runs.csv) |
| Test when a critical hit changes the need to rewind | [v0.13R1 Bell Tower](benchmarks/v0.13R1-bell/) · three matched handoffs |
| Compare allocation and critical-hit risk | [v0.13 Bell Towers and Python referee](benchmarks/v0.13-bell/) · 11F handoff, exact forward win probabilities |
| Study decisions under partial information | [v0.11 Fog](benchmarks/v0.11-fog-preview/) · [v0.12 Bell Tower](benchmarks/bell-tower-p2/) |
| Review the implementation | [Methods](docs/methodology.md) · [Engine](magic_tower_eval/) · [Specs](specs/) · [Tests](tests/) |

The historical archive covers v0.3–v0.10. Rules, tools and samples vary across versions. The 99 verified v0.11–v0.13R1 pilot logs (plus 35 independent diagnostics across v0.13 and v0.13R1) compare GPT, Claude and Gemini by rewind point, turns, HP, risk choice and progress preservation. Some conditions were rerun. These public examples are excluded from rankings and held-out tests.

## Verify locally

Use Python 3.11 or later from the repository root. Both commands work offline with the standard library and make no model calls.

```sh
python -m magic_tower_eval verify benchmarks/v1.0-RC1/examples
python -m magic_tower_eval rc1 bots
```

For a new run, use a fresh conversation per task. Send only player materials and the referee's observations. Keep solutions, private state, code and archived runs out of the model context.

[All verification commands](docs/reproduction.md) · [Issues](https://github.com/Chanchan132/magic-tower-llm-eval/issues) · [Citation](CITATION.cff) · [Apache 2.0](LICENSE)
