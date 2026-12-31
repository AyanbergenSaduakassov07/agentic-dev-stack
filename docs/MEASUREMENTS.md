# Measurements

Every number in this document comes from `scripts/measure.py`, run on one developer's machine. Run it on yours:

```bash
python3 -I scripts/measure.py --days 30
```

The script reads only aggregate counts from `~/.claude`. Charts are rebuilt from a pinned snapshot with `scripts/make_charts.py`, so a README image never changes unless its snapshot file does. It does not print prompts, file paths, commands or file contents.

## Method

| Step | Rule |
|---|---|
| Window | Records timestamped in the last N days |
| Deduplication | Tool calls are counted once per `tool_use` id |
| Bash classes | First word of the command: `rtk` wrapper, `grep`/`rg`, `cat`/`head`/`tail`, `find`/`ls`. Commands with other first words are counted only in the Bash total |
| Read output | Characters returned by `tool_result` blocks for `Read` tool uses. Tokens are estimated as characters divided by 4 |
| Cost | `~/.claude/metrics/costs.jsonl` holds a running total per session. Spend in the window is each session's last total in it, minus its last total before it |
| Config | Counts of files in `skills/`, `agents/`, `commands/`, `hooks/`. Names are not printed |

## Results

The pinned snapshot predates a fix to `measure.py`. It selected transcripts by file modification time and summed cost over every tracked session, so its figures, cost in particular, are not strictly limited to 30 days. It also deduplicated by message id, which dropped parallel tool calls, so its call counts and the ratios built on them are too low. The current script filters every metric by record timestamp and counts each `tool_use` id once. The snapshot has not been re-taken.

Pinned snapshot: [`docs/snapshot-2026-12-16.txt`](snapshot-2026-12-16.txt), taken 2026-12-16. Window: 30 days. The charts in `assets/` are built from this file by `scripts/make_charts.py`. The live window moves as new transcripts arrive, so a fresh `measure.py` run will differ; the snapshot is the record.

| Measure | Value |
|---|---|
| Transcripts in window | 133 |
| Tool calls, deduplicated | 14,352 |
| `Read` calls | 1,084 |
| Characters returned by `Read` | 1,789,135 |
| Estimated tokens returned by `Read` | 447,283 (characters ÷ 4) |
| `Grep` (native tool) calls | 0 |
| `Bash` calls | 10,240 |
| `Bash` via `rtk` wrapper | 81 |
| `Bash` raw `grep`/`rg` | 203 |
| `Bash` raw `cat`/`head`/`tail` | 347 |
| `Bash` raw `find`/`ls` | 73 |
| Codebase-memory symbol lookups (`search_graph`, `get_code_snippet`, `trace_path`) | 9 |
| Codebase-memory index maintenance | 89 |
| GBrain calls | 362 |
| Sessions with cost tracked | 109 |
| Cost, last cumulative row per session | $1,340.43 |
| Average cost per tracked session | $12.30 (derived: $1,340.43 ÷ 109) |
| Always-on instruction bytes, Claude / Codex | 13,042 / 10,604 (limit 15,360) |
| Skills installed | 29 |
| Agents defined | 17 |
| Commands defined | 7 |
| Hook scripts | 11 |

Derived figures:

- Raw search or read through Bash (`grep`/`rg`/`cat`/`head`/`tail`/`find`/`ls`): 623 calls, 6.1% of Bash calls.
- Symbol lookups through the graph versus `Read`: 9 to 1,084. About 1 graph lookup per 120 Reads.

## What these numbers say

1. **The graph was under-used before the gates.** Symbol lookups were rare. Most symbol discovery went to `Read` and `Bash` grep.
2. **Native `Grep` was never used.** Search ran through Bash. The symbol gate therefore covers a small part of search traffic. A Bash-level check is the next step, and is not yet implemented.
3. **Reads are the largest context cost.** The Read output estimate is about 447K tokens over 30 days. The read gate targets whole-file reads of large source files.
4. **Cost is dominated by long sessions.** Average cost is $12.30 per session. The cost of a session scales with its context size times its turns.

## Corrections to earlier figures

These were stated in earlier notes and are wrong. They are listed so the record stays honest.

| Earlier claim | Correct value | Why it was wrong |
|---|---|---|
| "18 graph calls vs 1,882 Reads" | 9 lookups vs 1,081 Reads | The first count included maintenance calls and repeated message records. The deduplicated count is above |
| Cost of $14,562 | $1,336.22 | Hand-summing the cumulative tracker rows counted each session many times |
| Bash `rtk` wrapper count of 104 | 81 | The earlier count came from an ad-hoc method that was not saved, so it cannot be reproduced. The script's count (first word is `rtk`) is the reproducible one |
| Main model is `opusplan` | Main model was `haiku` at the time (it is `opusplan` now) | The `settings.json` value was changed by hand and the record was not updated |

## Not measured yet

- **Gate effect.** The gates were added on the measurement day (2026-12-15), so this window is mostly before them. The next 30-day window should show whether `Read` output falls and graph lookups rise. Compare with the table above.
- **Token cost of Bash output.** RTK's 60 to 90 percent reduction is cited from its README, and this setup's output volume is not measured.
- **Skill listing cost.** The always-on skill names and descriptions have not been counted in tokens.
- **Quality.** No task set was run against vanilla Claude Code. Revision rates, test pass rates and time to done are not measured. The `agent-eval` skill (head-to-head agent comparison on custom tasks) is the natural tool for this; no task set has been defined yet.
- **Retries caused by gates.** A blocked call costs a retry. The retry rate is not logged.

## How to extend

Add a measure to `scripts/measure.py`, add its classifier to `tests/test_hooks.py`, and add a row here with the date and window. Do not add numbers that the script cannot reproduce.
