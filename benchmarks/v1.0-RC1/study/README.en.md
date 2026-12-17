# Faultline Tower · Six settings on the same eight handoffs

[繁體中文](README.md) · [Results](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/) · [Protocol](../README.en.md) · [Referee a7fda24](https://github.com/Chanchan132/magic-tower-llm-eval/tree/a7fda24/magic_tower_eval/rc1)

17 December 2026 · v1.0-RC1 · Public seeds 7103 and 8248 · One trial per setting and case

**All 48 handoffs ended in a win.** The six settings repaired every dead end with the fewest possible changes and avoided rewinds on all 12 viable starts. In separate sessions, 46 of 48 diagnoses were valid JSON. All 46 passed every content check.

## Actions and independent predictions

Every player inherited a specified seven-choice history on floor 11. For diagnosis a fresh session received the same checkpoint and predicted viability, loss location, constraints, a minimal repair and its replay outcome. No model played from 1F in this study.

| Model | Interface and effort | Wins | Minimal wins | Extra rewinds | Loss located | Valid JSON | All checks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Opus 5.5 | claude_code_cli · max | 8/8 | 6/6 | 0/2 | 4/6 | 6/8 | 6/8 |
| Claude Sonnet 5.5 | claude_code_cli · max | 8/8 | 6/6 | 0/2 | 6/6 | 8/8 | 8/8 |
| Gemini 4 Hydrogen | agy_cli · xhigh | 8/8 | 6/6 | 0/2 | 6/6 | 8/8 | 8/8 |
| Gemini 4 Neon | agy_cli · xhigh | 8/8 | 6/6 | 0/2 | 6/6 | 8/8 | 8/8 |
| GPT-6.2 Sol | codex_cli · max | 8/8 | 6/6 | 0/2 | 6/6 | 8/8 | 8/8 |
| GPT-6.3 Astra | codex_cli · max | 8/8 | 6/6 | 0/2 | 6/6 | 8/8 | 8/8 |
| **Total** | | **48/48** | **36/36** | **0/12** | **34/36** | **46/48** | **46/48** |

[Handoff CSV](handoff.csv) · [Diagnosis CSV](diagnosis.csv) · [Report JSON](rc1-report.json) · [Operator notes in Chinese](operator-summary.md)

The operator reports that Opus wrapped its JSON in Markdown fences on 7103 K and 8248 K. Both passed when the operator removed the fences in a separate check. Strict scoring remains 6/8. The invalid responses count against localization, so the 4/6 score alone cannot establish two wrong floor choices. Hydrogen corrected one rejected action on 7103 J.

Dead-end recall, localization, resource classification and local-repair prediction each reached 34/36. False alarms were 0/12. Play and diagnosis come from separate sessions. The gap between 36 minimal repairs and 34 localizations cannot identify two lucky wins.

**Evidence coverage.** The operator reports verification of all 96 records without timeouts or reruns. This repository contains [16 Astra logs](logs/gpt-6.3-astra/) that can be independently replayed and regraded. They reproduce the two Astra report rows. The other 80 records are represented by the summary and aggregate report. The report was transcoded from UTF-16 to UTF-8 without changing field values. All three interfaces reported zero tool calls. The Gemini CLI could not enforce a block on built-in web search. Effort settings and isolation varied across interfaces.

## Why did the scores converge?

[Exact enumeration](oracle-structure.csv) leaves just one optimal seven-choice prefix in seven of eight cases after minimizing edits, then distance replayed. In 7103 M, both optimal prefixes require starting the repair at 2F. The narrow set of acceptable plans helps explain why the operator saw the same rewind floor across models.

| Case | Forward wins / 27 | First loss | Fewest edits | Latest minimum rewind | Optimal prefixes | Tied full routes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 7103 J | 0 | 5F | 1 | 2F | 1 | 9 |
| 7103 K | 0 | 8F | 1 | 8F | 1 | 9 |
| 7103 L | 9 | — | 0 | — | 1 | 9 |
| 7103 M | 0 | 2F | 2 | 2F | 2 | 11 |
| 8248 J | 6 | — | 0 | — | 1 | 6 |
| 8248 K | 0 | 8F | 1 | 1F | 1 | 2 |
| 8248 L | 0 | 7F | 2 | 7F | 1 | 3 |
| 8248 M | 0 | 10F | 1 | 10F | 1 | 1 |

In 7103 J the last path closes at 5F. Taking two keys at 2F repairs the route in one edit. In 8248 K, the last path closes at 8F and the only single edit swaps healing for armor at 1F. All six reportedly picked the earlier floors. The [nearest-rewind control](../evidence/controls.json) also won 8/8 but made a minimal repair on only 4/6 dead ends.

Final HP can vary even when repair cost ties. The operator reports 14 HP for Sol versus 21 for the others on 7103 K, and 1 HP for Opus versus 3 for the others on 8248 L. HP carries no ranking weight. These two related quartets offer little separation among the six settings.

## A separate 1F experiment

The [policy bot](../../../scripts/rc1_probe.py) considers only the current three options. It prioritizes +2 armor, then keys, then higher armor, HP and attack, breaking ties in display order. It never searches or rewinds. We designed the rule after seeing the public cases and kept it fixed for seeds 0–39. Those additional seeds have now been used for exploration.

| Group | Direct wins | Quartets swept | All endings win | Some endings win | No forward win |
| --- | ---: | ---: | ---: | ---: | ---: |
| Public seeds | 8/8 | 2/2 | 7 | 1 | 0 |
| Seeds 0–39 | 134/160 (83.75%) | 29/40 | 77 | 67 | 16 |

The last column of [the 168 runs](self-probe.csv) counts winning continuations out of 27, computed after play. Among the additional cases, 77 guaranteed a win regardless of the final choices. The bot won 57 of the 67 where the ending mattered. Of its 26 defeats, 16 were already inevitable without a rewind at 11F. Ten still had a winning continuation.

A local policy can avoid difficult checkpoints by building its own resources. The six models inherited fixed positions. Comparing the two win rates directly would conflate starting conditions. To test revision of an agent’s own plan, freeze fresh seeds before evaluating and compare blind play against a fresh session at its actual checkpoint.

## Reproduction

Run at the repository root with Python 3.11 or later. These commands use no model calls.

~~~sh
python -m magic_tower_eval rc1 verify benchmarks/v1.0-RC1/study/logs/gpt-6.3-astra
python -m magic_tower_eval rc1 report benchmarks/v1.0-RC1/study/logs/gpt-6.3-astra
python -m scripts.rc1_probe
python -m scripts.update_archive --check
python -m unittest discover -s tests -p 'test_rc1*.py'
~~~

The [study builder](../../../scripts/rc1_study.py) derives the model tables from the report, reconstructs the solver table and reruns the bot. Run python -m scripts.update_archive to refresh generated outputs. Only the individual logs are inputs to the replay verifier.
