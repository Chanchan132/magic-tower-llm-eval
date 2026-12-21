# Faultline Tower · v1.0-RC1

[Try a checkpoint](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/) · [Results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc1/) · [Full protocol in Traditional Chinese](README.md)

**Host material contains solutions.** The public cases are calibration examples. The player prompts use Traditional Chinese in both locales. See [the seven-setting study](study/README.en.md) for 56 handoffs, 56 independent diagnoses and a separate 1F policy probe.

## Reproduce offline

Run from the repository root with Python 3.11 or later. These commands require no API key.

~~~sh
python -m magic_tower_eval rc1 check
python -m magic_tower_eval rc1 bots --out runs/controls
python -m magic_tower_eval rc1 report runs/controls
python -m magic_tower_eval verify benchmarks/v1.0-RC1/examples
python -m scripts.build_rc1 --check
python -m unittest discover -s tests -p test_rc1.py
~~~

Each tower has ten three-way decisions and five deterministic battles. Reveal five floors at a time. A single rewind becomes available at 11F. Rewind to an earlier decision and replace it immediately. Subsequent resources are discarded. The player retains revealed information and may change several choices.

## Run a player

Use a new conversation for every case and track. Keep the conversation within a game. Send only the current player view. Do not share the seed, filenames, tools, code, solver, other trials or feedback from diagnosis. Use new output paths.

~~~sh
python -m magic_tower_eval rc1 play J --seed 7103 --model player --out runs/fixed.json
python -m magic_tower_eval rc1 play J --seed 7103 --self --model player --out runs/self.json
python -m magic_tower_eval rc1 play --source runs/self.json --model player --out runs/matched.json
python -m magic_tower_eval rc1 prompt J --seed 7103 --diagnostic --out question.txt
python -m magic_tower_eval rc1 diagnose J --seed 7103 --model player --answer answer.json --out runs/dx.json
python -m magic_tower_eval rc1 report runs/fixed.json runs/self.json runs/matched.json runs/dx.json
~~~

Enter one command per turn. For diagnosis send question.txt in a fresh conversation and save the raw reply to answer.json. Replace the case and seed with --source runs/self.json in both diagnostic commands to use that run's first 11F checkpoint. Include the original self log when aggregating matched trials. Model adapters can be selected with --provider and --model. Record tool restrictions and all attempts, including timeouts. Tool counts are self-reported by the adapter.

## Interpretation

A fixed handoff controls for earlier choices. Blind play reveals how a model revises its own plan. Matched play gives a fresh session the exact blind checkpoint. Diagnosis separately tests predictions about that position. None of these records establish what a model privately knew.

The oracle checks all 59,049 routes. For each seven-choice prefix it tests 27 continuations. The first lost floor is the first old choice that leaves no forward win in hindsight. The minimum cost is the smallest Hamming distance to any winning seven-choice prefix. All tied optima count. Repeated choices cost zero edits. Distance rewound is reported separately.

In 7103 J the last path closes at 5F. Repairing from 5F also changes 8F. Returning to 2F restores a win with one change. In 8248 K, the two positions are 8F and 1F. The first quartet varies the gate and the second varies boss HP.

Report completion over all trials, unnecessary rewinds over viable starts, and restoration, minimum restoration and minimal wins over dead starts. Diagnosis measures dead-end recall, first-loss localization, the effect of removing the key requirement, and whether changing only the lost floor can suffice. Predictions of gate keys, final HP and outcome must all match replay. Malformed answers miss scored targets. False alarms use valid viable answers only. Absent denominators yield null.

[Controls](evidence/controls.json) include two forward heuristics and three solver-assisted policies. Counts describe two matched families, with correlated cases within each. Freeze unseen seeds and budgets before comparing models. Replaying a log checks consistency. A checksum cannot authenticate a model or prove tool isolation.
