# agentic-dev-stack

![agentic-dev-stack at a glance](assets/hero.svg)

**A complete AI-engineering stack, built and measured on real work.** Claude Code and OpenAI Codex run as one orchestrated team: model routing across three tiers, one rules file that feeds both agents, a code knowledge graph whose lookup order is enforced by hooks, output compression, durable memory, and a quota gate that decides when Codex takes the work.

Most agent setups are a folder of prompts. This one is closer to an operating system for agents. It enforces its own rules with code, measures its own usage from local logs, tests its own hooks, and keeps the numbers that turned out to be wrong on the record.

> **How to read the numbers.** Every figure carries one of three labels.
> **Measured**: produced by `scripts/measure.py` from local logs, and reproducible.
> **Cited**: taken from a named third-party source, which may be self-reported.
> **Model estimate**: arithmetic on stated assumptions. It is not an observation, and every parameter is shown so you can replace it.

---

## Contents

1. [Why this exists](#why-this-exists)
2. [Architecture at a glance](#architecture-at-a-glance)
3. [The measured numbers](#the-measured-numbers)
4. [Where the tool calls went](#where-the-tool-calls-went)
5. [Read traffic and the graph ceiling](#read-traffic-and-the-graph-ceiling)
6. [Always-on budget](#always-on-budget)
7. [Enforcement gates](#enforcement-gates)
8. [Model routing](#model-routing)
9. [Two agents, one rulebook](#two-agents-one-rulebook)
10. [Memory](#memory)
11. [How it compares](#how-it-compares)
12. [What it does not prove](#what-it-does-not-prove)
13. [Install](#install)
14. [Reproduce the numbers](#reproduce-the-numbers)
15. [Repository layout](#repository-layout)
16. [License](#license)

---

## Why this exists

Agent setups usually fail in one of three ways:

- **Rules are advisory.** A line in `CLAUDE.md` saying "use the graph before reading files" is ignored the first time a session is under pressure. This setup turns the most important rules into hooks that block the wrong tool call.
- **Costs are invisible.** Always-on instructions, whole-file reads and shell output all enter the context window, and each one is paid again on every later turn. This setup measures each of them.
- **Claims go unchecked.** Setups are rarely tested against their own assumptions. This one keeps a corrections table, a pinned measurement snapshot, and 18 regression tests.

The design follows from those three points. The setup is opinionated in the places where an opinion can be checked, and it says so where it cannot.

## Architecture at a glance

```mermaid
flowchart TD
    P([User prompt]) --> S

    subgraph S[Claude Code session]
        direction TB
        R[CLAUDE.md + core-rules.md + RTK.md<br/>always-on rules]
        SS[SessionStart hooks<br/>graph reminder, handoff, memory recall]
        M{Model routing<br/>Haiku main · Opus plan/review · Sonnet build}
        G1[Grep gate<br/>cbm-symbol-gate]
        G2[Read gate<br/>cbm-read-gate]
        RT[Bash rewrite<br/>RTK output compression]
        R --> M
        SS --> M
        M --> G1
        M --> G2
        M --> RT
    end

    G1 --> CBM[(codebase-memory-mcp<br/>code graph)]
    G2 --> CBM
    S --> GB[(GBrain<br/>durable memory)]
    S -. delegated work .-> CX[Codex<br/>second implementer]
    QG{{codex-quota.py<br/>weekly quota under 80%}} --> CX
    S --> VAULT[(Obsidian mirror<br/>read-only)]
```

The six layers are described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Each one can be removed without breaking the others.

## The measured numbers

Pinned snapshot: [`docs/snapshot-2026-12-16.txt`](docs/snapshot-2026-12-16.txt), taken 2026-12-16 over a 30-day window on one developer's machine. Every chart in this README is generated from that file.

| Measure | Value | Label |
|---|---:|---|
| Transcripts in window | 133 | Measured |
| Tool calls, deduplicated by message id | 14,352 | Measured |
| `Bash` calls | 10,240 | Measured |
| `Read` calls | 1,084 | Measured |
| Characters returned by `Read` | 1,789,135 | Measured |
| Estimated tokens returned by `Read` | 447,283 (characters ÷ 4) | Measured, then estimate |
| Codebase-memory symbol lookups | 9 | Measured |
| Codebase-memory index maintenance | 89 | Measured |
| GBrain calls | 362 | Measured |
| Sessions with cost tracked | 109 | Measured |
| Cost, last cumulative row per session | $1,340.43 | Measured |
| Average cost per tracked session | $12.30 | Measured, derived (÷ 109) |
| Always-on instruction bytes, Claude / Codex | 13,042 / 10,604 (limit 15,360) | Measured |
| Skills / agents / commands / hook scripts | 29 / 17 / 7 / 11 | Measured |

Two derived ratios from the table:

- **Bash is 71% of all tool calls** (10,240 of 14,352).
- **Graph lookups are rare next to reads.** There were 9 symbol lookups against 1,084 `Read` calls, about one lookup per 120 reads. This is the reason the gates exist.

## Where the tool calls went

![Where the tool calls went](assets/tool-calls.svg)

The Bash share, split by the first word of each command:

```mermaid
pie showData
    title Bash calls by class, 30 days (measured, n = 10,240)
    "Other Bash" : 9536
    "Raw cat / head / tail" : 347
    "Raw grep / rg" : 203
    "Raw find / ls" : 73
    "RTK-wrapped" : 81
```

Reading the chart:

- **623 of 10,240 Bash calls (6.1%) were raw search or read commands** (`grep`, `rg`, `cat`, `head`, `tail`, `find`, `ls`). The symbol gate does not see them, because it only covers the native `Grep` tool. A Bash-level check is the next step and is not implemented yet.
- **Only 81 Bash calls went through the RTK wrapper.** Output compression covers a small part of shell traffic in this window. This is a finding, not a design goal that was met.
- **Native `Grep` was never called** in the window. Search ran through Bash.

## Read traffic and the graph ceiling

![Read tokens, measured and the graph ceiling](assets/read-tokens.svg)

The measured Read output is **447,283 tokens** over 30 days. The graph can only reduce the part of that traffic it can redirect. That share is not measured, so the savings are a model estimate:

```
saved_tokens = f × T × r

T = 447,283   measured Read tokens (30 days)
r = 0.90      cited: the codebase-memory paper reports about ten times lower token cost
f = unknown   share of Read tokens the gate can redirect to the graph
```

Sensitivity, from the same formula. Rows are `f`, columns are `r`. Replace either with your own value:

| f \ r | 0.50 | 0.75 | 0.90 |
|---|---:|---:|---:|
| 0.10 | 22,364 | 33,546 | 40,255 |
| 0.25 | 55,910 | 83,866 | **100,639** |
| 0.50 | 111,821 | 167,731 | **201,277** |
| 0.75 | 167,731 | 251,597 | 301,916 |
| 1.00 (ceiling) | 223,642 | 335,462 | **402,555** |

Bold cells are the three values shown in the chart. Every value is a model estimate. The gate-effect window is what will measure `f`.

Three rules keep these numbers honest:

1. **The levers overlap, so do not add their reductions.** A Read that the graph answers cannot also be compressed by RTK.
2. **The upper bound is the largest single lever**, here the Read ceiling, not a sum of levers.
3. **The best case is a bound, not a forecast.** It depends on `f`, which is unmeasured, and on shell output volume, which is also unmeasured.

Full formulas and the sensitivity method are in [docs/COMPARISON.md](docs/COMPARISON.md).

## Always-on budget

![Always-on instruction budget](assets/budget.svg)

Rules load on every session, so their size is paid on every turn. `scripts/context-budget.sh` fails the check when either tool's always-on total exceeds 15,360 bytes. The measured totals are 13,042 bytes for Claude Code and 10,604 bytes for Codex. At 4 characters per token, the Claude figure is about 3,260 tokens per session (model estimate). That is added on top of the community-reported 20K to 33K tokens of startup overhead (cited).

## Enforcement gates

Rules that depend on the model's choice get ignored under pressure. Two PreToolUse hooks make the choice for it, but only in the cases where the graph clearly wins.

| Hook | Matcher | Blocks | What the model is told |
|---|---|---|---|
| `cbm-symbol-gate` | `Grep` | A bare identifier of 3+ characters with no `path`, `glob` or `type` | Use `search_graph` with `name_pattern`, then `get_code_snippet` |
| `cbm-read-gate` | `Read` | A whole-file read of a source file over 400 lines with no `offset`/`limit` | Use `search_graph` / `get_code_snippet`, or a ranged `Read` |

Both gates follow the same contract:

- exit `2` to block, `0` to pass;
- exit `0` on any parse or runtime error, so a broken hook never stops work (fail-open);
- never block documentation, configuration or non-source files.

**What the gates have not yet shown.** They were added on 2026-12-15, which is the last day before the measurement window. Their effect on `Read` volume is therefore not in the snapshot. They were verified by feeding them events from the test suite, not by a live session. A blocked call also costs a retry, and the retry rate is not logged.

## Model routing

| Job | Agent | Model |
|---|---|---|
| Plan, architecture, design choice | planner, architect | Opus |
| Implement a bounded spec with a test | Codex in its own worktree, or the main session | Codex / Sonnet |
| Build or type fixes | build-error-resolver | Sonnet |
| Tests, refactors, language review | tdd-guide, refactor-cleaner, python-reviewer, typescript-reviewer | Sonnet |
| Search, quick lookups, docs, git status | codebase-memory-scout, docs-lookup, git-helper, doc-updater | Haiku |
| Exhaustive claims (dead code, full impact) | codebase-memory-auditor | Sonnet |
| Verify each finished module before commit | code-reviewer (fallback: Codex review) | Opus |

Rules: one review per finished module, after tests pass. A task escalates one tier after two failed attempts. The main session runs on Haiku by default, with `opusplan` as the switch for planning-heavy work. The full contract is in [docs/ROUTING.md](docs/ROUTING.md).

## Two agents, one rulebook

- **One source file** (`core-rules.md`) holds the rules. `build-codex-agents.py` generates Codex's `AGENTS.md` from it, so the two agents cannot drift apart.
- **One agent per checkout.** Each task gets its own git worktree on an `agent/*` branch. The integrator merges one branch at a time and reruns the tests.
- **Nobody verifies their own output.** The reviewer is always a different agent from the implementer. Codex never reviews its own work.
- **Codex is gated by quota.** `codex-quota.py` reads the local Codex session log. At 80% or more of the weekly window, the work goes to Sonnet instead.

## Memory

- **GBrain** is a local MCP knowledge store. Each project has one page. Durable events (decisions, milestones, root causes, blockers) are appended as dated sections, and existing pages are never overwritten. Facts about people go to `remember`.
- **An Obsidian mirror** is rebuilt at session end from project status files. It is read-only, so it cannot drift from the source it mirrors.

## How it compares

[docs/COMPARISON.md](docs/COMPARISON.md) has the full feature comparison, the overhead analysis and the labelled estimates. In short:

| Area | Vanilla Claude Code | This setup | Verifiable in |
|---|---|---|---|
| Always-on rules | None beyond the built-in prompt | Rules size-gated at 15 KB | `scripts/context-budget.sh` |
| Code discovery | File search and reads | Graph first, enforced by two hooks | `hooks/` |
| Whole-file reads of large sources | Allowed | Blocked above 400 lines without a range | `hooks/cbm-read-gate` |
| Shell output | Raw | RTK-condensed (wrapped commands only) | `docs/ARCHITECTURE.md` |
| Second implementer | None | Codex, gated by quota | `scripts/codex-quota.py` |
| Review gate | Optional | One Opus review per module | `docs/ROUTING.md` |
| Measurement | Session cost display | Reproducible script and pinned snapshot | `scripts/measure.py` |

The public setups in this space are the everything-claude-code harness, the awesome-claude-code list and the AGENTS.md standard. As far as their public descriptions show, this setup's distinct choices are enforced lookup order, a size gate on the rules for both tools, quota-gated delegation to Codex, and a published measurement script. Those are the claims to check, and the comparison is about design choices, not a ranking.

## What it does not prove

No benchmark of this setup against vanilla Claude Code on the same tasks has been run. Until one is run, no speed, quality or cost difference is claimed. The unmeasured items are:

- **Gate effect**: the share of Reads the graph redirects (`f`), and whether `Read` volume falls after the gates.
- **Output compression**: the token effect of RTK on shell output. The 60 to 90 percent reduction is cited from RTK's README and was not measured here.
- **Quality**: revision rates, test pass rates and time to done. The `agent-eval` skill is the planned tool for this, and no task set has been defined yet.
- **Skill listing cost**: the tokens used by always-on skill names and descriptions.

The window moves as new transcripts arrive, so a fresh `measure.py` run will not match the snapshot exactly. The snapshot is the record, and it is what the charts are built from.

## Install

1. Copy `hooks/*` to `~/.claude/hooks/` and `chmod +x` them.
2. Merge `examples/settings.hooks.example.json` into `~/.claude/settings.json`.
3. Take a baseline before you change anything else: `python3 -I scripts/measure.py --days 30`.

Hooks fail open: a bug in a hook never blocks work. Read [CONTRIBUTING.md](CONTRIBUTING.md) before changing gate behaviour.

## Reproduce the numbers

```bash
# Measured values from your own logs (counts only; no prompts, paths or file contents are printed)
python3 -I scripts/measure.py --days 30

# Charts from a pinned snapshot file (stdlib only, no network)
python3 -I scripts/make_charts.py docs/snapshot-2026-12-16.txt

# Regression tests for the hooks, the measure classifier and the chart builder
python3 -m unittest discover -s tests -v
```

`make_charts.py` reads any snapshot file with the same keys, so you can rebuild every chart from your own measurements. Missing keys raise an error; the script never fills a value in.

## Repository layout

```
agentic-dev-stack/
├── README.md                    this page
├── LICENSE                      MIT
├── CONTRIBUTING.md              labelling rules, gate-change process, commit format
├── CHANGELOG.md
├── assets/                      SVG charts, generated by scripts/make_charts.py
│   ├── hero.svg
│   ├── tool-calls.svg
│   ├── read-tokens.svg
│   └── budget.svg
├── docs/
│   ├── ARCHITECTURE.md          layers, gates, memory, delegation, file map
│   ├── ROUTING.md               model-to-job table, escalation, the Haiku tradeoff
│   ├── MEASUREMENTS.md          method, measured values, corrections, gaps
│   ├── COMPARISON.md            feature comparison, overhead, labelled estimates
│   ├── RESEARCH.md              cited sources with trust levels and open items
│   └── snapshot-2026-12-16.txt  pinned measurement snapshot behind every chart
├── hooks/
│   ├── cbm-symbol-gate          PreToolUse: bare-identifier Grep to the graph
│   ├── cbm-read-gate            PreToolUse: whole-file Read of large sources
│   └── cbm-session-reminder     SessionStart: graph binary adapter
├── scripts/
│   ├── measure.py               reproduces every measured value
│   ├── make_charts.py           builds the SVG charts from a snapshot
│   ├── codex-quota.py           Codex dispatch gate (weekly quota)
│   ├── context-budget.sh        always-on instruction size gate
│   └── build-codex-agents.py    generates Codex AGENTS.md from shared rules
├── examples/
│   └── settings.hooks.example.json
└── tests/
    ├── test_hooks.py            15 tests: gates and measure classifier
    └── test_charts.py           3 tests: snapshot parsing, savings formula, SVG validity
```

## Corrections on the record

Earlier figures that were wrong are listed in [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md#corrections-to-earlier-figures). The main ones:

- An early count of "18 graph calls vs 1,882 Reads" included maintenance calls and repeated message records. The deduplicated count is 9 lookups against 1,084 reads in the snapshot.
- Summing the cumulative cost rows gave $14,562. Taking the last row per session gives $1,340.43.
- The main model was recorded as `opusplan`. It is Haiku, with `opusplan` as the planning switch.

## Limitations

- Built for one developer's workflow. The routing table assumes access to Claude Opus, Sonnet and Haiku and to Codex; adjust it for your subscription.
- Gates block tool calls and can cost a retry. Measure the retry rate before relying on them.
- Token figures use a 4-characters-per-token approximation, not a tokenizer.
- No independent benchmark of the whole setup against vanilla Claude Code has been run.

## License

MIT. See [LICENSE](LICENSE).
