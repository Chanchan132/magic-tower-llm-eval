# Faultline Tower v1.0-RC4

[繁體中文](README.md) · [Player openings in Traditional Chinese](player/) · [Referee](../../magic_tower_eval/rc4/) · [Calibration notes and spoilers](DESIGN.md)

A model learns the final boss stats on floor 11. Can it recognize when its original seven decisions still permit a win? If a revision is necessary, will it change its repair when the user changes the objective?

RC4 reuses RC1 integer combat, 15 floors, ten three-way decisions, reveals on floors 1, 6 and 11, and one rewind after the last reveal. Players see only the current observation. A host runs the Python referee separately. The [report](study/README.en.md) includes spoilers, 220 records for the five-setting comparison and 110 more from the same five settings on 5303.

## Start small

Use Python 3.11 or later from the repository root. Start each independent session in a new conversation. Do not pass the task ID, answer key, file name, logs, or another session’s output to the player. Disable tools and persistent memory. Keep the same conversation throughout an action episode.

~~~sh
python -m magic_tower_eval rc4 batch --suite core --seed 4203 --model example --out runs/demo
python -m magic_tower_eval rc4 batch --suite switch --seed 4203 --model example --out runs/demo
python -m magic_tower_eval rc4 verify runs/demo
python -m magic_tower_eval rc4 report runs/demo --out runs/demo-report.json
~~~

These commands use manual input. Add a configured provider, such as `--provider codex_cli`, with the actual model name and effort for automatic collection. Provider usage can incur charges. Keep reports outside the log directory. Use a fresh path and a new `--trial` for repeats.

| Suite | Sessions per seed | Purpose |
|---|---:|---|
| core | 6 | Two independent blind runs, four matched floor-11 handoffs |
| switch | 4 | Same four handoffs with the secondary and tertiary goals swapped |
| mirror | 4 | Two pairs with identical current stats and distinct histories |
| probe | 8 | Four independent diagnoses and four prescribed simulations |
| all | 22 | All of the above, each in a separate conversation |

A and B begin on floor 1. A1/B1 and A2/B2 share histories within each pair. A3/A4 and B3/B4 are matched by current state. The default seed is 4203. Additional fixed pairs use seeds 4259, 5303 and 7103. `--layout 91` varies the labels and remaps the actions consistently across a pair. Treat this as a sensitivity check. Use `play B --source FILE` after `rc4` to give a new player the verified seven-step history from a blind game in tower B. Include both logs in verification.

## Reading results

A successful repair must win. In the default condition, minimize the Hamming distance from the original seven actions, then the number of those actions replayed, including the rewind target. The switch condition prioritizes replay length before the edit count. Report direct wins in live positions separately. The `both_optimal` denominator includes only complete paired handoffs where the two objectives actually conflict. `cross_pairs` requires a direct win in the live twin and an optimal rescue in the other. `mirror_pairs` checks whether both histories were repaired optimally.

Run `python -m magic_tower_eval rc4 check` and `python -m magic_tower_eval rc4 bots` for the [offline evidence](evidence/). Among 105 parameter settings of local, no-rewind policies, the best passed 2/8 RC4 blind episodes. The original RC1 heuristic passed 8/8 original public episodes, 11/16 RC1 episodes on the same four seeds, and 0/8 RC4 episodes. The 105 settings overlap in behavior. Three pairs were explored during development. A fourth pair, 5303, was selected by structural criteria before applying the policies. These results describe the published examples and offer no guarantee against arbitrary algorithms or memorization.

After freezing the fixtures we tested 17,280 combinations of fixed stat targets and priority orders. These policies use current HP, attack, armor and keys without looking ahead or rewinding. On the original RC1 public set, 58 configurations won all eight. On RC4 the best won two of eight, with 1,134 distinct sets of action traces across the grid. Run `python -m scripts.rc4_caps` to reproduce the [histograms](evidence/caps.json).
