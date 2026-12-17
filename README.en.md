# Magic Tower LLM Eval: When should an AI turn back?

[繁體中文](README.md) · **English** · [![Replay checks](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/Chanchan132/magic-tower-llm-eval/actions/workflows/verify.yml)

<a name="what-the-benchmark-measures"></a>

**If a decision on floor 2 rules out every forward path to victory, can an agent still find the right fix on floor 14?**

Magic Tower is a text game with reproducible, seeded outcomes for studying planning and recovery. A player can keep taking legal actions long after the last winning route disappears. An offline referee replays the moves and checks which earlier choices would restore a winning route.

[**Benchmark home**](https://chanchan132.github.io/magic-tower-llm-eval/en/) · [Compare models](https://chanchan132.github.io/magic-tower-llm-eval/en/models/) · [Experiments](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/) · [Play and replay](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/) · [Methods](https://chanchan132.github.io/magic-tower-llm-eval/en/method/)

**[v0.14 Rage Tower](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/v0.14/)** · One extra boss HP turns all 28 guaranteed wins in K into guaranteed losses in M. Six model settings yielded 22 wins in 23 completed runs, with one missing (Opus M timed out twice). [Compare runs](https://chanchan132.github.io/magic-tower-llm-eval/en/models/?v=v0.14) · [Audit and methods](benchmarks/v0.14-rage/study/) · [CSV with 23 verified full logs](docs/experiments/v0.14/transfer.csv)

Explore [the mathematical model](docs/mathematical-model.md) and [try the nine-route calculator](https://chanchan132.github.io/magic-tower-llm-eval/en/method/math/). Both distinguish the chance of winning before a move from its outcome on a fixed seed.

The site, playable demo and replay support English and Traditional Chinese. The original prompts, replies and most field notes remain in their source language. The CLI, raw JSON and linked CSV files are available for independent analysis.

<a name="a-concrete-example-v010-saltwatch-tower"></a>

## Read a trace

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
python -m magic_tower_eval verify results/v0.8r1
python -m magic_tower_eval report results/v0.8r1
```

For a new run, use a fresh conversation per task. Send only player materials and the referee's observations. Keep solutions, private state, code and archived runs out of the model context.

[All verification commands](docs/reproduction.md) · [Issues](https://github.com/Chanchan132/magic-tower-llm-eval/issues) · [Citation](CITATION.cff) · [Apache 2.0](LICENSE)
