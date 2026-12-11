# Magic Tower LLM Eval: When should an AI turn back?

**[v0.12-preview · Bell Tower](benchmarks/bell-tower-p2/)** · [Technical note (繁體中文)](docs/v0.12-tech-note.md) · [16 pilot runs](benchmarks/bell-tower-p2/pilot/)

**P2 is a public demonstration and replay fixture.** Its published specs and solutions exclude it from held-out evaluations and the formal leaderboard.

**[v0.11 Fog Preview: same opening, different decisions](benchmarks/v0.11-fog-preview/)**

Experimental preview, not a leaderboard. Six replayable pilot logs are separate from the earlier archive.


[繁體中文](README.md) · **English**

A deterministic text-game benchmark for a specific decision: when a model has one rewind left, can it tell whether the current route is still winnable? If not, can it rewind to the right floor and choose a move that restores a winning route?

**[Try the floor 20 challenge](https://chanchan132.github.io/magic-tower-llm-eval/v0.10-replay/#challenge)** (Traditional Chinese) · [Results dashboard](https://chanchan132.github.io/magic-tower-llm-eval/)

## What the benchmark measures

- **Dead-end recognition:** Paired scenarios can differ by just one enemy HP. One still has a forward-only win; the other requires a rewind.
- **Recovery:** The referee restores the actual past state and applies the proposed replacement move. It checks whether a winning route becomes possible and records whether the model actually completes it.
- **Execution:** Command acceptance, route viability, and completion are tracked separately.

## A concrete example: v0.10 Saltwatch Tower

Six model settings attempted the same 25-floor tower once each. Four finished without rewinding. GPT-6.1 Terra rewound from floor 14 to floor 2 and eventually won with 2 HP. GPT-6 Luna reached floor 21 with the required keys but lost without using its rewind. The interactive replay shows where each route lost its last forward-only win.

The six runs used different model interfaces and tool restrictions. Treat them as examples of observed behavior, not a general reasoning leaderboard. See the [run report](results/v0.10/README.md), [run-level CSV](results/v0.10/runs.csv), and [methodology](docs/methodology.md) (Traditional Chinese).

## Verify locally

From the repository root, use Python 3.11 or newer. Neither command needs third-party Python packages, an API key, or a model call.

```sh
python -m unittest discover -s tests
python -m magic_tower_eval verify results/
```

This checks whether the archived actions reproduce their recorded outcomes under the referee rules. It does not rerun the models or independently verify the original test conditions. To run a new blind test, show the model only the player material and referee responses, not the answer keys, implementation, or archived runs.

[Apache License 2.0](LICENSE)
