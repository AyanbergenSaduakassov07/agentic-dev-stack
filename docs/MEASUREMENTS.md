# Measurements

Every number in this document comes from `scripts/measure.py`, run on one developer's machine. Run it on yours:

```bash
python3 -I scripts/measure.py --days 30
```

The script reads only aggregate counts from `~/.claude`. Charts are rebuilt from a pinned snapshot with `scripts/make_charts.py`, so a README image never changes unless its snapshot file does. It does not print prompts, file paths, commands or file contents.

## Method (v2 counting rules, 2026-12-16)

| Step | Rule |
|---|---|
| Window | Transcripts in `~/.claude/projects/*/*.jsonl` modified in the last N days |
| Tool calls | Counted once per `tool_use` block id. A streamed assistant message is written as several lines that share one message id, and each line can carry different content blocks, so deduplicating by message id drops calls. v1 did that |
| Bash segments | A Bash command is split on `&&`, `\|\|` and `;`. Each segment is classified by its first word after any `VAR=value` prefix. A pipe is not searched further: a `grep` that filters another command's output is not a code search |
| Bash classes | `rtk` wrapper, `grep`/`rg`/`ack`, `cat`/`head`/`tail`/`less`/`more`, `sed`/`awk`, `find`/`ls`. Other first words count only in the Bash total |
| Read output | Characters returned by `tool_result` blocks for `Read` tool uses, counted once per tool-use id. Tokens are estimated as text characters divided by 4. Image results are counted separately, because an image costs about 1,500 tokens, not chars ÷ 4 (model estimate) |
| Cost | `~/.claude/metrics/costs.jsonl` is cumulative per session. The last row per `session_id` is the session total. Summing rows double-counts |
| Config | Counts of files in `skills/`, `agents/`, `commands/`, `hooks/`. Names are not printed |

The v1 rules (one count per message id, text-only Read output) are in the git history of `scripts/measure.py`. They are kept only to show the correction below.

## Results

Pinned snapshot: [`docs/snapshot-2026-12-16-v2.txt`](snapshot-2026-12-16-v2.txt), taken 2026-12-16 with the v2 rules. Window: 30 days. The charts in `assets/` are built from this file by `scripts/make_charts.py`. The live window moves as new transcripts arrive, so a fresh `measure.py` run will differ slightly; on the same day a re-run gave 24,196 tool calls against 24,189 in the snapshot. The snapshot is the record.

| Measure | Value |
|---|---|
| Transcripts in window | 133 |
| Tool calls, one per tool-use block id | 24,189 |
| `Read` calls | 1,331 |
| `Read` results that were images | 899 |
| Characters returned by `Read` (text only) | 1,834,848 |
| Estimated text tokens returned by `Read` | 458,712 (characters ÷ 4) |
| `Grep` (native tool) calls | 1 |
| `Bash` calls | 17,475 |
| `Bash` segments via `rtk` wrapper | 1,475 |
| `Bash` segments, raw `grep`/`rg` | 6,687 |
| `Bash` segments, raw `cat`/`head`/`tail` | 3,846 |
| `Bash` segments, raw `sed`/`awk` | 4,904 |
| `Bash` segments, raw `find`/`ls` | 2,988 |
| Codebase-memory symbol lookups (`search_graph`, `get_code_snippet`, `trace_path`, `query_graph`, `get_architecture`) | 8 |
| Codebase-memory index maintenance | 95 |
| GBrain calls | 374 |
| Sessions with cost tracked | 109 |
| Cost, last cumulative row per session | $1,346.97 |
| Average cost per tracked session | $12.36 (derived: $1,346.97 ÷ 109) |
| Always-on instruction bytes, Claude / Codex | 13,042 / 10,604 (limit 15,360) |
| Skills installed | 29 |
| Agents defined | 17 |
| Commands defined | 7 |
| Hook scripts in `~/.claude/hooks` | 13 |

Derived figures:

- Raw search or read segments through Bash (`grep`/`rg`/`cat`/`head`/`tail`/`find`/`ls`): 13,521 segments. Segments are not calls: one Bash call can hold several, so this is not a share of the 17,475 calls. `sed`/`awk` (4,904 segments) are left out of this figure and counted under "other" in the chart.
- Symbol lookups through the graph versus `Read`: 8 to 1,331. About 1 graph lookup per 166 Reads.
- Text tokens per `Read` call: 458,712 ÷ 1,331, about 345 (model estimate).
- Image tokens, if each image costs about 1,500 tokens: 899 × 1,500 ≈ 1,348,500 (model estimate; not in the text figure above).

## What these numbers say

1. **The graph was under-used before the gates.** Symbol lookups were rare. Most symbol discovery went to `Read` and Bash `grep`.
2. **Native `Grep` was almost never used.** One call in the window. Search ran through Bash, so the symbol gate covers little of the search traffic. The Bash gate (added 2026-12-16) targets this path. Its effect is not in the snapshot.
3. **Reads are the largest context cost, and images are a second one.** The text estimate is about 459K tokens over 30 days. The image count (899) is not in that figure. The read gate blocks source reads over 400 lines and, from 2026-12-16, image reads unless opted in.
4. **Cost is dominated by long sessions.** Average cost is $12.36 per session. The cost of a session scales with its context size times its turns.
5. **Bash runs more raw search and read commands than RTK compresses.** 1,475 RTK-wrapped segments against about 13,500 raw search and read segments. The RTK count is a lower bound, because RTK rewrites happen in the hook and do not show in transcripts.

## Corrections to earlier figures

These were stated in earlier notes and are wrong, or were measured with a rule that undercounted. They are listed so the record stays honest.

| Earlier claim | Correct value | Why it was wrong |
|---|---|---|
| Bash calls 10,240 and tool calls 14,352 (v1 snapshot) | Bash calls 17,475 and tool calls 24,189 (v2 snapshot) | v1 kept one tool call per message id, which dropped tool calls in streamed messages. On the same logs and the same day, the v1 rules count 10,293 Bash and 14,513 tool calls, and the v2 rules 17,478 and 24,196. The rule change accounts for the whole gap, so the v1 undercount was about 41% for Bash |
| "623 of 10,240 Bash calls (6.1%) were raw search or read commands" | 13,521 raw search and read segments (v2) | The figure came from the v1 counter, which undercounted calls. It is withdrawn. The v2 figure counts segments, not calls, so it is not a percentage of calls |
| Read count 1,084 and Read tokens 447,283 (v1 snapshot) | 1,331 and 458,712 (v2 snapshot) | Same dedup fix. On the same logs, Read calls went from 1,101 (v1 rules) to 1,333 (v2 rules) |
| Read ceiling 402,555 tokens (v1 snapshot, f = 1) | 412,841 tokens (v2 snapshot, f = 1) | Follows from the Read figure above. It is still a model estimate |
| "18 graph calls vs 1,882 Reads" | 8 lookups vs 1,331 Reads | The first count included maintenance calls and repeated message records |
| Cost of $14,562 | $1,346.97 (last row per session, v2 snapshot) | Hand-summing the cumulative tracker rows counted each session many times. The total moves as sessions are added; earlier snapshots gave $1,336.22 and $1,340.43 |
| Bash `rtk` wrapper count of 104 | 81 under v1, 1,475 under v2 | The earlier count came from an ad-hoc method that was not saved. v1 counted only the first word of the whole command, so `cd X && rtk ...` was missed. Under v2 the count is still a lower bound, because RTK rewrites do not show in transcripts |
| Main model is `opusplan` | Main model is `haiku`, with `opusplan` as a planning option | The `settings.json` value was changed by hand and the record was not updated |

## Not measured yet

- **Gate effect.** The symbol and read gates were added on 2026-12-15, the Bash gate and image block on 2026-12-16. The next 30-day window should show whether `Read` output and raw Bash search fall and graph lookups rise. Compare with the table above.
- **Image cost.** The 1,500-tokens-per-image figure is a model estimate, not a measured value.
- **Token cost of Bash output.** RTK's 60 to 90 percent reduction is cited from its README, and this setup's output volume is not measured.
- **Skill listing cost.** The always-on skill names and descriptions have not been counted in tokens.
- **Quality.** No task set was run against vanilla Claude Code. Revision rates, test pass rates and time to done are not measured. The `agent-eval` skill (head-to-head agent comparison on custom tasks) is the natural tool for this; no task set has been defined yet.
- **Retries caused by gates.** A blocked call costs a retry. The retry rate is not logged.
- **Bash segment accuracy.** The classifier is checked by unit tests on sample commands, not against a hand-labelled sample of real transcripts.

## How to extend

Add a measure to `scripts/measure.py`, add its classifier to `tests/test_hooks.py`, and add a row here with the date and window. Do not add numbers that the script cannot reproduce.
