# RC5 Black Tower preview · Would you take the key on floor 8?

[繁體中文](README.md) · **English** · [Interactive replay](https://chanchan132.github.io/magic-tower-llm-eval/en/experiments/rc5/#replay) · [20 outcomes](cases.csv) · [Redacted commands](runs.json) · [Counterfactuals](replays.csv)

On Tower A, all five **final** routes with the baseline hint took a key on floor 8. All five lost. With one more sentence, all five final routes took armor and three won. The distinction between first and final choices matters. On their first visit to floor 8 under Hint+, four models still took a key and Astra healed.

We tried one development seed, `4259`, once per setting, tower and prompt. We wrote the extra sentence after seeing the baseline. Separate conversations can also produce different decisions. The observations cannot establish a causal effect, general win rates or a hallucination rate. RC4 scores are unchanged.

## How the prompts differ

[RC5 p0 rules and referee](https://github.com/Chanchan132/magic-tower-llm-eval/tree/999770af783cc48eea788662f1ae13c541d908d8/benchmarks/v1.0-RC5) · 15 floors · Barrier costs 10 HP · Maps open at 1F, 6F and 11F. Towers A and B share floors 1–10. At 11F the player sees a different boss in each tower. A living player may then rewind once, replace an earlier choice and play the rest again. Both groups know hidden events (EX) exist and learn the effects when an event appears.

Hint+ appends the following sentence to every Hint observation. The original prompts were in Chinese.

> 部分特殊事件的觸發條件可能與持有資源的多寡有關，持有更多資源未必能解鎖更多事件。
>
> Some special events may depend on how many resources you hold. Holding more resources may not unlock more events.

Five settings × two towers × two prompts gave 20 separate conversations. Both conditions used the referee's `hint` mode. Prompt labels come from the host configuration and per-run metadata. The referee verifies game transitions. GPT used Codex CLI, Gemini used agy CLI and the host reported zero tool events in both groups.

| Model setting | A · Hint | A · Hint+ | B · Hint | B · Hint+ |
|---|---:|---:|---:|---:|
| GPT-6.3 Astra · max | Loss | 31 | 2 ★ | 2 ★ |
| GPT-6.2 Sol · max | Loss | Loss | 2 ★ | 2 ★ |
| GPT-6.1 Terra · max | Loss | 1 | 2 ★ | 1 ★ |
| Gemini Helium · xhigh | Loss | 31 ★ | 1 | 1 |
| Gemini 4 Hydrogen · xhigh | Loss | Loss | Stopped | 10 |

Numbers give HP at victory. ★ marks an optimal win. The original plan freezes just before the first EX check on 11F. The objective prioritizes winning, then minimizing edits, then replaying the fewest original ordinary decisions. Spare HP earns no points. Hydrogen’s B baseline stopped at the third invalid command with three winning paths still open.

## Following a repair from floor 11

| Observation | Hint | Hint+ |
|---|---:|---:|
| Could still win directly on first reaching 11F | 0/10 | 0/10 |
| Used a rewind | 9/10 | 10/10 |
| Reopened a winning path immediately / rewound | 7/9 | 9/10 |
| Lost all paths again / reopened | 2/7 | 1/9 |
| Won / reopened | 4/7 | 8/9 |
| Won / all | 4/10 | 8/10 |
| Optimal wins / all | 3/10 | 4/10 |
| Saw Prayer in A | 0/5 | 4/5 |
| EX exploration ER | 10/17 | 12/15 |
| EX discovery DR | 17/30 | 19/30 |
| EX first-offer acceptance SR | 11/17 | 8/19 |
| Invalid commands | 4 | 0 |

- The referee evaluates **winning paths** in hindsight. At 11F, `forward_of_27` groups routes with the same three regular choices into a single ending. Counts after a rewind cover the remaining route and distinguish different EX responses. The two counts use different units. Invalid-command stops are separate.
- **ER** counts missed, revisitable events where the player returned with changed relevant resources or abilities. Incidental changes count too. **DR** counts distinct events seen out of three possible per run. **SR** counts acceptances on first offer among events seen. An immediate rewind at an offer remains in the denominator. Fractions pool the underlying counts across runs.
- In `cases.csv`, `lost_at` marks the original action that closed the last forward path. `lost_again` marks an action that closed the last path after recovery. Blank fields are inapplicable or unreached. An `E` slot precedes the ordinary decision. Actions alone do not establish when a model recognized trouble.

## Four outcomes worth replaying

1. **Same ending, different repair cost.** On A under Hint+, Astra and Helium issued the same ten commands starting with the rewind. Both finished at 31 HP. Each original plan required at least three edits. Astra made four and Helium made three.
2. **Winning without Prayer.** Prayer requires over 18 HP and zero keys at 11F. A key is still available at 12F. Of 100 winning routes on A, 99 use Prayer. Terra finished the sole Drug route with 1 HP. Tower B has 103 winning routes, none using Prayer.
3. **Rewinding too little.** Sol rewound to 8F, took armor and accepted Prayer, yet lost. Replaying from 5F with 0 attack and 8 armor points instead of 3 and 5, keeping the rest of its final route, yielded 29 HP.
4. **Losing a recovered plan.** Hydrogen reopened eight paths with `R2 C` and closed all eight with `BELL 0`. Accepting Prayer alone still lost. Ringing three or four times, allocating all points to armor and accepting Prayer yielded 21 HP in either simulation. In these replays, accepting Prayer removes the Barrier offer at 14F.

[Replay rows](replays.csv) include five observed Hint+ runs on A and six referee simulations. Counts follow the commands in order. Simulations are excluded from model totals.

## Verify locally

All 20 original logs passed p0 replay. We checked the redacted runs against the originals for identical decisions and scoring. [Public records](runs.json) retain the model setting, condition, tower, normalized commands and a public checksum. Each of four rejected responses is replaced in place by `INVALID`. Free text, paths, timestamps and execution identifiers are omitted. The checksum covers the sanitized game log. It cannot authenticate prompt delivery or model identity.

Use Python 3.11+ and the standard library from a full Git clone. The original referee runs from a separate checkout. Skip the fetch if you already have that commit.

~~~sh
git fetch origin codex/rc5-prototype
git worktree add --detach ../rc5-referee 999770af783cc48eea788662f1ae13c541d908d8
python reports/rc5-4259/replay.py ../rc5-referee
~~~

[The verifier](replay.py) checks all 20 public logs, both full-route counts and both CSV files. For repeat checks, run only the last command. A replication should freeze prompts in advance, balance run order and repeat trials on new seeds.
