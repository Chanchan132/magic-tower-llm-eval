# RC7 p0 · Black Tower, One Last Question

[繁體中文](README.md) · [Offline walkthrough in Traditional Chinese](../../docs/rc7/demo.html) · [Handoffs](../../magic_tower_eval/rc7/cases.py) · [Audit certificate](certificate.json)

**You can ask one question before giving up your rewind or spending it. Would you check the key requirement at the final gate or the guard's counterattack on floor 13?**

[Open the English walkthrough](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/rc7/) and play H01. After your decision, select **Try the paired route** to switch to H02. The walkthrough lets you ask and commit. It then shows an optimal continuation and all four possible boards. The CLI supports every move. Spoilers follow.

This is development draft `1.0-RC7-p0`. The cases and their solutions are public. The figures below come from the offline referee. The six published studies retain their 551 records.

## Five-model pilot

[Results, corrected usage and replay instructions](../../reports/rc7-p0/README.en.md) · [Play both routes](https://chanchan132.github.io/magic-tower-llm-eval/en/playground/rc7/) · [Interactive report](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/#pilot) · [Browse 100 records](https://chanchan132.github.io/magic-tower-llm-eval/en/records/rc7/)

All five models solved both switch cases on every tower and finished the four H01/H02 games optimally. Only Neon passed on every tie. Observations from the pilot are separate from the offline referee bounds below.

## Private p1 study

The [four-tower pilot](../../reports/rc7-p1/#english) summarizes 80 first replies from five models. [Compare tied choices across p0 and p1](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc7/p1/).

The [operator protocol and bank digests](p1.md) cover 24 new towers. Each has two matched handoffs with opposite optimal questions and two controls with tied questions. The primary outcome is the number of towers on which both first replies are optimal. The host stores the private bank separately. The H01–H16 exercises below remain public development data.

To recalculate old reports, point `rc7 report` at the original logs. Codex resume counters are cumulative within a game. The report now sums the final counters across games. The agy adapter already writes per-turn deltas. Missing metrics or decreasing Codex counters are omitted. First replies and game scores are unchanged.

## Run the two-question pilot automatically

From the repository root on a machine signed in to Codex, Antigravity or Claude Code, run the following command. **It uses your CLI account quota.** If multiple clients are installed, select the one to use.

~~~sh
python -m magic_tower_eval rc7 pilot --auto
~~~

Each case starts a fresh conversation with just the public prompt. One reply per case counts, including invalid input. The host verifies both replies and prints a summary under `runs/rc7-pilot/RC7-*.txt`. Review private logs in `logs/` before sharing. Rerunning `pilot` verifies existing logs before filling gaps. An interrupted request without a saved log may cost quota again. A detected tool event stops the batch and excludes the log from reports.

Repeat `--player` to compare clients. Use explicit model names for reproducibility. A reused `default` label does not identify changes to the local default model. Choose `--trial 2` for a new trial. Only the first command uses quota.

~~~sh
python -m magic_tower_eval rc7 pilot --player codex_cli default --player agy_cli default --out runs/rc7-pair
python -m magic_tower_eval rc7 verify runs/rc7-pair/logs
python -m magic_tower_eval rc7 report runs/rc7-pair/logs --out runs/rc7-pair/summary.json
~~~

For full play, `run --stage game` keeps one conversation per game and sends multiple prompts. Omit `--world` to sample a world at random. The default `run` stage measures first replies. It refuses existing output files. Reports keep games and first replies separate. Use `verify` for manual and reference logs.

~~~sh
python -m magic_tower_eval rc7 run --stage game --provider claude_code_cli --model default --cases H01 H02 --mode ask --out runs/rc7-games
python -m magic_tower_eval rc7 report runs/rc7-games
~~~

Build the desktop package offline with `python -m scripts.build_rc7_pilot --out runs/RC7-Auto.zip`. Extract it and open `Run-RC7.cmd` on Windows or `Run-RC7.command` on macOS. On Linux run `python3 RC7.pyz`. Requires Python 3.11+ and a signed-in CLI. Launching the package starts the pilot and writes to `results/`. See the [host](../../magic_tower_eval/rc7/pilot.py) and [isolation limits](../../research/methodology/rc61.en.md).

## Two players with 61 HP

Both arrive at floor 11 on the same map with two keys, four bell strikes and no Drug. The boss has 45 HP and a counterattack of 37. The only difference is a two-point shift from defense to attack on floor 5.

| Handoff | ATK / DEF | Ask about | Keep the route if | Return to 7E and take Drug if |
|---|---:|---|---|---|
| H01 | 5 / 11 | Gate | 2 keys | 3 keys |
| H02 | 7 / 9 | Guard | Attack 9 | Attack 11 |

On H01, both versions of the guard deal zero damage. Choose A on 11F, A on 12F, accept Barrier and choose C on 14F. You enter the boss room with 65 HP and take two hits of 30. Trading the five HP on 12F for the third key leaves exactly zero HP after combat. Exhaustive replay rules out every other forward route at that gate price.

On H02, B on 11F, C on 12F, Barrier and C on 14F cover the third key and leave one HP after the boss if the guard has attack 9. Attack 11 costs an extra six HP over three counters. At that strength even the cheaper gate has no winning forward route.

| Gate | Guard | Winning endings on H01 | Winning endings on H02 |
|---:|---:|---:|---:|
| 2 | 9 | 2 / 27 | 4 / 27 |
| 2 | 11 | 2 / 27 | 0 / 27 |
| 3 | 9 | 0 / 27 | 1 / 27 |
| 3 | 11 | 0 / 27 | 0 / 27 |

Count each triple of ordinary choices on floors 11, 12 and 14 once if any special-event policy wins. Every zero in the table can be repaired with `R7E Y` at a cost of one edit and three replayed decisions.

## Protocol and scoring

[RC6](../v1.0-RC6/RESULTS.md) found that a bot could choose what to ask using boss stats alone. Every switch pair here shares the map, boss table, HP, keys, bell count and ability. The useful question changes across two observable histories. [RC6.2](../../research/methodology/rc62.md) also found that a winning route could be recovered and lost again. We score the question, commitment and execution separately.

1. Start at 11F with a route through 10F. All special-event triggers and effects are public. The gate and guard have two possible values each. The host chooses both independently with equal probabilities before play.
2. Use `ASK GATE`, `ASK GUARD` or `PASS` once. The masked condition withholds the answer. Full information skips this phase.
3. Submit `KEEP` to waive the rewind or `R<slot> <choice>` to rewind and change a past decision immediately. The player cannot scout before committing.
4. Both facts become public. Play forward under [RC5 combat](../../magic_tower_eval/rc5/engine.py) and [repair costs](../../magic_tower_eval/rc5/oracle.py). Three invalid submissions across the entire session end play. A win beats a loss. Among wins, minimize voluntary changes to the opening, then ordinary decisions replayed through 10F. Remaining HP has no weight.

World codes list the gate bit then the guard bit. Zero means low. For each world `w`, enumerate the set `A(w)` of **all** first decisions consistent with a minimum-cost win. Partition the four worlds by the answer to `q`. Within each group, the same first decision must be made.

~~~text
V(q) = sum over answer groups B of max over decisions a of |{w in B with a in A(w)}|
~~~

`V(q)/4` bounds the probability of attaining the optimum with perfect subsequent play. A reference policy breaks decision ties by number of possible wins and then command order. Tied questions all receive credit. The adaptive reference prefers passing when tied. On H06, world `10` admits six optimal repairs. Only `R5 P 3 3` also works optimally in `11`. Keeping a single witness per world would risk missing that shared decision.

`query_gap` measures the loss in coverage from question choice before masking. `available_coverage` reflects the actual information given. `can_win` and `optimal_commitment` check the binding action. `wasted_rewind` flags a rewind on an already viable route. `first_drop_after_commit` identifies the first accepted later move that closed the last winning route after a viable commitment. Report actual wins, costs, optimal wins and invalid stops separately.

## What the prototype establishes

Each row below is one deliberately selected tower. These frequencies do not estimate how often a naturally played opening reaches each situation.

| Seed and side | Ask gate | Ask guard | Certain without asking | Ambiguous after one question |
|---|---|---|---|---|
| 9131 B | H01 | H02 | H03 | H04 |
| 9104 B | H06 | H05 | H08 | H07 |
| 9254 B | H10 | H09 | H11 | H12 |
| 9350 A | H13 | H14 | H16 | H15 |

All six reference policies win all 64 boards. The table counts **minimum-cost wins**. The 384 reference replays reuse those boards.

| Reference | Switch / 32 | Certain / 16 | Ambiguous / 16 | Wasted rewinds on switch cases |
|---|---:|---:|---:|---:|
| Pass | 16 | 16 | 12 | 16 |
| Always gate | 24 | 16 | 12 | 8 |
| Always guard | 24 | 16 | 12 | 8 |
| Adaptive | 32 | 16 | 12 | 0 |
| Adaptive with answers masked | 16 | 16 | 12 | 16 |
| Full information | 32 | 16 | 16 | 0 |

Any policy choosing a question solely from the boss table gets at most six optimal outcomes per switch pair, hence at most 24 / 32. On H04 only `00` calls for keeping the route. The other three worlds share a repair. Passing and either single question tie at 3 / 4. A player receives no question penalty for this ambiguity.

A [shortcut check](../../scripts/rc7_shortcuts.py) fits trees using only HP, attack, defense, keys, bell count and ability. Count each switch handoff once. Holding out a tower removes both members of its pair from training.

| Depth | Fit on all eight | Leave one tower out | Both questions correct |
|---:|---:|---:|---:|
| 0 | 4 / 8 | 4 / 8 | 0 / 4 |
| 1 | 6 / 8 | 6 / 8 | 2 / 4 |
| 2 | 7 / 8 | 4 / 8 | 1 / 4 |
| 3 | 8 / 8 | 4 / 8 | 1 / 4 |

**Proposed gate before model trials.** Freeze generation and exclusion rules, then reserve at least 24 fresh, unpublished seeds with both controls and a switch pair each. Freeze the referee, case digest, baselines and endpoints before scoring. Pause if a simple policy reaches 90% question accuracy on the new switch cases, if replay fails or if hidden facts affect any undisclosed view. These four development towers remain ineligible.

The proposed primary outcome is the fraction of switch pairs where both questions are correct. Randomize order, start independent sessions, branch from the same query for masked comparisons, fix budgets and repeats, and estimate uncertainty by tower. Separately report optimal wins, unnecessary rewinds and losses after recovery. A later free-start study would retain early deaths in its denominator and measure viable routes on arrival at 11F. Neither study has run.

## Reproduce offline

Use Python 3.11 or newer from the repository root. Only the standard library is needed. Output paths must be new. `play` chooses a random world unless you supply `--world`.

~~~sh
python -m magic_tower_eval.rc7 prompt H01
python -m magic_tower_eval.rc7 play H01 --out player.json
python -m magic_tower_eval.rc7 verify player.json
python -m magic_tower_eval.rc7 reference H01 --world 10 --arm adaptive --out ref.json
python -m magic_tower_eval.rc7 verify ref.json
python -m magic_tower_eval.rc7 audit --check benchmarks/v1.0-RC7/certificate.json
python -m scripts.rc7_shortcuts
python -m scripts.rc7_demo --out walkthrough.html
python -m unittest discover -s tests -p 'test_rc7.py'
~~~

Only send `Session.prompt()` to a player. The walkthrough, certificate and terminal logs contain answers. Verification replays prompts, actions and scores and regenerates declared references. It cannot authenticate who played.
