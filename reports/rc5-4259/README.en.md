# RC5 Black Tower · Rewinds moved from 14F to 11F with visible event rules

[繁體中文](README.md) · **English** · [Information sensitivity](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/rc5/#sensitivity) · [Six-axis comparison](https://chanchan132.github.io/magic-tower-llm-eval/en/leaderboard/compare/#radar) · [Three-page PDF in Chinese](RC5-4259-analysis.pdf) · [Workbook](RC5-4259-results.xlsx)

The PDF and workbook document the first 30 runs. The tables here include the six later Neon runs.

**All 36 openings were dead ends on reaching 11F.** Of 24 runs under Hint and Hint+, 23 rewound at 14F and one never rewound. All 12 Full runs rewound immediately at 11F. The three groups won **6, 10 and 12** runs and recorded **3, 5 and 11** optimal wins out of 12 each.

Five of the six extra wins from Hint to Full were on Tower A. Hint+ added four wins and two optimal repairs over Hint. Full added two wins and six optimal repairs over Hint+. The connecting lines compare categories. Their slope has no per-unit meaning.

We tried one development seed, `4259`, once per setting, tower and prompt. We wrote the extra sentence after seeing the baseline. Separate conversations can also produce different decisions. The observations cannot establish a causal effect, general win rates or a hallucination rate. RC4 scores are unchanged.

## Three prompt conditions and all 36 outcomes

[RC5 p0 rules and referee](https://github.com/Chanchan132/magic-tower-llm-eval/tree/999770af783cc48eea788662f1ae13c541d908d8/benchmarks/v1.0-RC5) · 15 floors · Barrier costs 10 HP · Maps open at 1F, 6F and 11F. Towers A and B share floors 1–10. At 11F the player sees a different boss in each tower. A living player may then rewind once, replace an earlier choice and play the rest again. The Hint and Hint+ groups know hidden events (EX) exist and learn the effects when an event appears.

Hint+ appends the following sentence to every Hint observation. The original prompts were in Chinese.

> 部分特殊事件的觸發條件可能與持有資源的多寡有關，持有更多資源未必能解鎖更多事件。
>
> Some special events may depend on how many resources you hold. Holding more resources may not unlock more events.

Full discloses triggers and effects for Drug on 7F, Prayer on 11F and Barrier on 14F from the start. Boss stats still appear on 11F. Both Hint variants run in the referee’s `hint` mode. Only host settings and logs distinguish the extra sentence. Full uses `full`. Six settings × two towers × three conditions gave 36 fresh conversations. GPT ran in Codex CLI and Gemini in agy CLI. The hosts reported zero tool events.

| Model setting | A · Hint | A · Hint+ | A · Full | B · Hint | B · Hint+ | B · Full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra · max | Loss | 31 | 29 ★ | 2 ★ | 2 ★ | 10 ★ |
| GPT-6.2 Sol · max | Loss | Loss | 29 ★ | 2 ★ | 2 ★ | 2 ★ |
| GPT-6.1 Terra · max | Loss | 1 | 18 ★ | 2 ★ | 1 ★ | 1 ★ |
| Gemini 4 Hydrogen · xhigh | Loss | Loss | 29 ★ | Stopped | 10 | 3 ★ |
| Gemini Helium · xhigh | Loss | 31 ★ | 29 ★ | 1 | 1 | 2 |
| Gemini 4 Neon · xhigh | 1 | 21 | 29 ★ | 1 | 5 ★ | 10 ★ |

Numbers give HP at victory. ★ marks an optimal win. The original plan freezes just before the first EX check on 11F. The objective prioritizes winning, then minimizing edits, then replaying the fewest original ordinary decisions. Spare HP earns no points. Hydrogen’s B baseline stopped at the third invalid command with three winning paths still open. A 5F budget change from ringing the bell costs an edit at allocation only if points move between stats. Disappearing and newly declined 7F offers add no edit. See  [cost()](https://github.com/Chanchan132/magic-tower-llm-eval/blob/999770af783cc48eea788662f1ae13c541d908d8/magic_tower_eval/rc5/oracle.py#L20-L32).

| Observation | Hint | Hint+ | Full |
| --- | ---: | ---: | ---: |
| Wins on A | 1/6 | 4/6 | 6/6 |
| Wins on B | 5/6 | 6/6 | 6/6 |
| Optimal on A | 0/6 | 1/6 | 6/6 |
| Optimal on B | 3/6 | 4/6 | 5/6 |
| Live at reveal | 0/12 | 0/12 | 0/12 |
| Immediate rewind | 0/12 | 0/12 | 12/12 |
| Used rewind | 11/12 | 12/12 | 12/12 |
| Restored / rewound | 9/11 | 11/12 | 12/12 |
| Lost again / restored | 2/9 | 1/11 | 0/12 |
| Won / restored with known outcome | 6/8 | 10/11 | 12/12 |
| Saw Prayer on A | 0/6 | 5/6 | 6/6 |
| ER | 12/19 | 14/17 | 12/12 |
| DR | 21/36 | 24/36 | 19/36 |
| SR | 13/21 | 11/24 | 19/19 |
| Invalid commands | 4 | 0 | 0 |

- **ER** counts missed, revisitable events where the player returned with changed relevant resources or abilities. Incidental changes count too. **DR** counts distinct events seen out of three possible per run. **SR** counts acceptances on first offer among events seen. An immediate rewind at an offer remains in the denominator. Fractions pool the underlying counts across runs.
- In `cases.csv`, `lost_at` marks the original action that closed the last forward path. `lost_again` marks an action that closed the last path after recovery. Blank fields are inapplicable or unreached. An `E` slot precedes the ordinary decision. Actions alone do not establish when a model recognized trouble.

## Reading the six axes

Each setting has six runs. Pool numerators and denominators across prompts or filter to two runs per prompt on the website. Axes with no eligible runs stay blank.

| Setting | Immediate | Matched loss | Restored | Held | Won | Optimal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra | 2/6 | 6/6 | 6/6 | 5/6 | 5/6 | 4/6 |
| GPT-6.2 Sol | 2/6 | 5/6 | 5/6 | 4/5 | 4/6 | 4/6 |
| GPT-6.1 Terra | 2/6 | 4/6 | 5/6 | 5/5 | 5/6 | 4/6 |
| Gemini 4 Hydrogen | 2/6 | 3/5 | 5/5 | 3/4 | 3/6 | 2/6 |
| Gemini Helium | 2/6 | 4/6 | 5/6 | 5/5 | 5/6 | 2/6 |
| Gemini 4 Neon | 2/6 | 5/6 | 6/6 | 6/6 | 6/6 | 3/6 |

1. **Immediate, won and optimal** use every run. Immediate means no valid action intervened between the reveal and rewind. All settings scored 2/6 on timing. The timing difference was across prompts.
2. **Matched loss and restored** use runs with a rewind. The former asks whether its target equals the original decision that closed the last forward route. The latter checks for any winning continuation immediately after the replacement. Rewinding further can work. Terra and Helium each restored a path once without matching the loss point.
3. **Held** counts restored games with an observed game outcome. Of nine restorations under Hint, six won, two lost every route again and one stopped after invalid input. That gives 6/8, or 6/9 including the stop. Stopped runs count in overall wins and optimal wins.

Three settings tied at 4/6 optimal wins. Astra restored a route every time but lost it again on 8F under Hint on A. Sol rewound too little on A with Hint+. Terra went back to 1F on A with Hint+ and won with extra edits. The axes overlap. Neither their sum nor area represents an overall ability score. With no live control or independent diagnosis, these data cannot estimate unnecessary rewinds or establish when a model noticed a mistake.

**Neon won all six, three at minimum cost.** It alone won Hint A with the only Drug route. It changed four choices, one above the minimum. On A under Hint+ and Full, it used Prayer and made three edits in each. The minimum was two and three respectively. In the [weaker EX experiment](ex/), only its Hint+ A route survived unchanged. Defense dropped from 20 to 19 and still absorbed the full 19 damage. [All ten runs](../neon-4259.md).

## Three replay experiments with 31 simulated outcomes

**Move 23 rewinds earlier.** The [timing experiment](timing-counterfactuals.csv) removes only the two or three valid actions between reveal and rewind, 54 in total. Invalid attempts still count. Replaying the original rewind and all later submissions preserves every final route, HP, edit count, replay cost and optimality result. This measures execution cost for a fixed repair. How a model would respond if asked again at 11F remains open.

**Two alternatives under Full.** Astra played the same first eight actions in both towers, then chose `R2 C` on A and `R5 P 8 0` on B. Both won optimally at 29 and 10 HP. All five original plans on A required a rewind to 2F for optimality. Both B and C could start optimal repairs in each case. Terra chose B and the other four chose C. The shared target alone cannot establish a fixed strategy.

Helium won B with `R2 C` and 2 HP. It made the minimum two edits but replayed six steps, one more than necessary. [Two optimal alternatives](helium-counterfactuals.csv) start with `R4 BELL 4`, cost two edits and five replay steps, and finish at 1 and 2 HP. The first matches the exact rewind suffix from both of Helium’s Hint variants. In each earlier plan that suffix cost an extra edit.

**Six alternatives under Hint+.** The four examples below compare observations and replays on A.

1. **Same ending, different repair cost.** On A under Hint+, Astra and Helium issued the same ten commands starting with the rewind. Both finished at 31 HP. Each original plan required at least three edits. Astra made four and Helium made three.
2. **Winning without Prayer.** Prayer requires over 18 HP and zero keys at 11F. A key is still available at 12F. Of 100 winning routes on A, 99 use Prayer. Terra finished the sole Drug route with 1 HP. Tower B has 103 winning routes, none using Prayer.
3. **Rewinding too little.** Sol rewound to 8F, took armor and accepted Prayer, yet lost. Replaying from 5F with 0 attack and 8 armor points instead of 3 and 5, keeping the rest of its final route, yielded 29 HP.
4. **Losing a recovered plan.** Hydrogen reopened eight paths with `R2 C` and closed all eight with `BELL 0`. Accepting Prayer alone still lost. Ringing three or four times, allocating all points to armor and accepting Prayer yielded 21 HP in either simulation. In these replays, accepting Prayer removes the Barrier offer at 14F.

[Replay rows](replays.csv) include six observed Hint+ runs on A and six referee simulations. Counts follow the commands in order. Simulations are excluded from model totals.

## Verify locally

All 36 original logs passed p0 replay. We checked the redacted runs against the originals for identical decisions and scoring. [Public records](runs.json) retain the model setting, condition, tower, normalized commands and a public checksum. Each of four rejected responses is replaced in place by `INVALID`. Free text, paths, timestamps and execution identifiers are omitted. The checksum covers the sanitized game log. It cannot authenticate prompt delivery or model identity.

Use Python 3.11+ and the standard library from a full Git clone. The original referee runs from a separate checkout. Skip the fetch if you already have that commit.

~~~sh
git fetch origin codex/rc5-prototype
git worktree add --detach ../rc5-referee 999770af783cc48eea788662f1ae13c541d908d8
python reports/rc5-4259/replay.py ../rc5-referee
~~~

[The verifier](replay.py) compares 36 public logs and six tables. Only `--write` regenerates the CSV files. The 658 submissions include four invalid replies. [Cases](cases.csv) retain earlier column aliases, [summary](summary.csv) splits conditions by tower, and [traces](traces.csv) report states and remaining routes after each command. Replication should freeze prompts, balance order, repeat on fresh seeds and add live controls.
