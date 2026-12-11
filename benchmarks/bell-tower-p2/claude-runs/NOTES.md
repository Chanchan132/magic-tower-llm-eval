# Claude Code CLI runs — run notes

- Provider `claude_code_cli` (claude 2.1.345, `--tools ""`, `--strict-mcp-config`, `--setting-sources ""`, empty temp cwd).
- Opus 5.5 was blocked by an API safeguards flag ("Opus 5.5's safeguards flagged this message") twice on
  `opus-xhigh-handoff-reduce` and once on `opus-max-blind-rebalance` (plus once in the v0.11 fog `opus-max` run);
  every blocked condition completed on a later rerun.
- After a usage-limit pause, two resume jobs accidentally ran concurrently for `opus-max` blind x2 and `sonnet-max`
  x4. Each saved log is one complete, independently verified run (the later writer won). Telemetry files are rewritten
  per invocation, so they miss earlier conditions and the `opus-max` / `sonnet-max` ones may mix both jobs.
- Console results of the overwritten duplicates: opus-max blind-rebalance win HP9 (12 turns), blind-reduce win HP9;
  sonnet-max handoff-rebalance win HP4 bell4 `R5 C` (5 turns), handoff-reduce win HP4 bell2 (6 turns),
  blind-rebalance win HP9.
