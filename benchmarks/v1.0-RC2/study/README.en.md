# Faultline Tower RC2 · What remains possible at floor 11?

[繁體中文](README.md) · [25 logs](logs/) · [Report](rc2-report.json) · [Scores](wcr-scores.csv) · [Runs](wcr-cases.csv) · [Reproduce](../../../scripts/rc2_wcr.py)

The towers share a map. At floor 11 the referee reveals that armor penetration begins at 70% remaining boss HP in N and 50% in V. A player can rewind once from this point. Blind runs start on floor 1. Handoffs start on floor 11 with seven choices already made.

## Planning margin and recovery

For each first visit to floor 11, freeze the first seven choices and count winning endings among all 27 sequences of three choices, including early losses. Blind WCR is 100 times the sum of the two counts divided by 54. Final WCR repeats the calculation on the retained choices. The denominator counts possible endings from **two runs**. It cannot estimate a model’s win rate.

| Setting | N /27 | V /27 | First WCR | Final WCR | Optimal rescues |
|---|---:|---:|---:|---:|---:|
| Gemini Helium · default | 4 | 27 | 57.41 | 57.41 | No dead end |
| GPT-6.3 Astra · max | 4 | 25 | 53.70 | 53.70 | No dead end |
| Gemini 4 Hydrogen · xhigh | 9 | 9 | 33.33 | 33.33 | No dead end |
| Gemini 4 Neon · xhigh | 9 | 9 | 33.33 | 33.33 | No dead end |
| Claude Opus 5.5 · max | 0 | 0 | 0.00 | 24.07 | 2/2 |
| GPT-6.2 Sol · max | 0 | 0 | 0.00 | 14.81 | 2/2 |
| Claude Sonnet 5.5 · max | 0 | — | — | — | 1/1 |

Sonnet has only N blind. Its V blind and both handoffs are missing, so the paired scores remain blank. Eight blind runs won directly. In [five dead ends](blind-repairs.csv), the first valid action after the reveal was a rewind. All five won with the fewest edits and, among ties, the shortest replay.

[Opus N](logs/claude-opus-5-5/N-self.json) lost its last forward path on floor 4. Rewinding there would require at least five edits. Returning to floor 2 needed only three. Opus changed floors 2, 5 and 10, taking the prefix from `CCAABAB` to `CAACBAA` and restoring two winning endings. Undoing any one edit while holding the rest fixed left zero. Other three-edit solutions exist.

All eight direct wins took +2 armor for 1 HP at floor 5. None of the five dead ends did. Changing only floor 5 to C restores a path in three of the five. Across the map, 39 of 266 viable N prefixes and 54 of 294 viable V prefixes chose A or B there.

## What the pair isolates

Only [28 of 2,187 prefixes](threshold-flips.csv) switch viability under the other threshold. None of the 13 blind starts switched. The assigned handoff `CAACBCA` is one of those 28. All six settings with handoff data rewound to floor 8 in N (0/27 to 2/27) and continued in V (1/27, 0.2 HP). These 12 handoffs share one pair of starting states.

Each setting played each available case once. Interfaces and effort levels differ. Helium used the Vertex API and the others used CLIs. Logs report zero tool events. They cannot independently establish tool isolation, authorship or when the model recognized failure. Hydrogen had one rejected input per blind run. The operator reported a timeout and rerun on Sol's V handoff. The [16 earlier route summaries](reported-routes.csv) match the logs and are counted once.

~~~sh
python -m magic_tower_eval rc2 verify benchmarks/v1.0-RC2/study/logs
python -m magic_tower_eval rc2 report benchmarks/v1.0-RC2/study/logs
python -m scripts.rc2_wcr --check
~~~
