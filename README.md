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
16. [Corrections on the record](#corrections-on-the-record)
17. [License](#license)

---

## Why this exists

Agent setups usually fail in one of three ways:

- **Rules are advisory.** A line in `CLAUDE.md` saying "use the graph before reading files" is ignored the first time a session is under pressure. This setup turns the most important rules into hooks that block the wrong tool call.
- **Costs are invisible.** Always-on instructions, whole-file reads and shell output all enter the context window, and each one is paid again on every later turn. This setup measures each of them.
- **Claims go unchecked.** Setups are rarely tested against their own assumptions. This one keeps a corrections table, a pinned measurement snapshot, and 44 regression tests.

The design follows from those three points. The setup is opinionated in the places where an opinion can be checked, and it says so where it cannot.

## Architecture at a glance

```mermaid
flowchart TD
    P([User prompt]) --> S

    subgraph S[Claude Code session]
        direction TB
        R[CLAUDE.md + core-rules.md + RTK.md<br/>always-on rules]
        SS[SessionStart hooks<br/>graph reminder, handoff, model nudge]
        UP[UserPromptSubmit hook<br/>context-size nudge]
        M{Model routing<br/>Haiku main · Opus plan/review · Sonnet build}
        G1[Grep gate<br/>cbm-symbol-gate]
        G2[Read gate<br/>cbm-read-gate, incl. image block]
        G3[Bash gate<br/>cbm-bash-gate]
        RT[Bash rewrite<br/>RTK output compression]
        R --> M
        SS --> M
        UP --> M
        M --> G1
        M --> G2
        M --> G3
        M --> RT
    end

    G1 --> CBM[(codebase-memory-mcp<br/>code graph)]
    G2 --> CBM
    G3 --> CBM
    S --> GB[(GBrain<br/>durable memory)]
    S -. delegated work .-> CX[Codex<br/>second implementer]
    QG{{codex-quota.py<br/>weekly quota under 80%}} --> CX
    S --> VAULT[(Obsidian mirror<br/>read-only)]
```

The layers are described in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Each one can be removed without breaking the others.

## The measured numbers

Pinned snapshot: [`docs/snapshot-2026-12-16-v2.txt`](docs/snapshot-2026-12-16-v2.txt), taken 2026-12-16 over a 30-day window on one developer's machine with the v2 counting rules. Every chart in this README is generated from that file. The earlier v1 snapshot is kept as [`docs/snapshot-2026-12-16-v1-superseded.txt`](docs/snapshot-2026-12-16-v1-superseded.txt) and is not used for any figure here.

| Measure | Value | Label |
|---|---:|---|
| Transcripts in window | 133 | Measured |
| Tool calls, one per tool-use block id | 24,189 | Measured |
| `Bash` calls | 17,475 | Measured |
| `Read` calls | 1,331 | Measured |
| `Read` results that were images | 899 | Measured |
| Characters returned by `Read` (text only) | 1,834,848 | Measured |
| Tokens returned by `Read` (text, characters ÷ 4) | 458,712 | Measured, then estimate |
| Codebase-memory symbol lookups | 8 | Measured |
| Codebase-memory index maintenance | 95 | Measured |
| GBrain calls | 374 | Measured |
| Sessions with cost tracked | 109 | Measured |
| Cost, last cumulative row per session | $1,346.97 | Measured |
| Average cost per tracked session | $12.36 | Measured, derived (÷ 109) |
| Always-on instruction bytes, Claude / Codex | 13,042 / 10,604 (limit 15,360) | Measured |
| Skills / agents / commands / hook scripts | 29 / 17 / 7 / 13 | Measured |

Derived ratios from the table:

- **Bash is 72% of all tool calls** (17,475 of 24,189).
- **Graph lookups are rare next to reads.** There were 8 symbol lookups against 1,331 `Read` calls, about one lookup per 166 reads. This is the reason the gates exist.
- **Image reads are a cost the token count misses.** 899 `Read` results were images. The token figure above counts text only. At a model estimate of 1,500 tokens per image, the images would add about 1.35 million tokens over the window (model estimate).

## Where the tool calls went

![Where the tool calls went](assets/tool-calls.svg)

Bash commands, split by the first word of each segment (measured, v2 rules):

| Class | Segments | Note |
|---|---:|---|
| RTK-wrapped (`rtk ...`) | 1,475 | Lower bound: RTK rewrites run through the hook and do not show in transcripts |
| `grep` / `rg` | 6,687 | Raw search through Bash |
| `cat` / `head` / `tail` / `less` / `more` | 3,846 | Raw reads through Bash |
| `sed` / `awk` | 4,904 | Ranged reads and transforms; the chart counts these under "other" |
| `find` / `ls` | 2,988 | Raw listing through Bash |

A Bash call is split on `&&`, `||` and `;`, and each segment is classified by its first word. One call can hold several segments, so these are segment counts and do not sum to the 17,475 Bash calls. A pipe is not searched further: a `grep` that filters another command's output is not counted as a code search. The chart's "other Bash" bar is a subtraction and is approximate for the same reason.

Reading the table:

- **Raw search and read through Bash is the largest Bash class.** `grep`, `rg`, `cat`, `head`, `tail`, `find` and `ls` make up 13,521 segments. The symbol gate does not see them, because it only covers the native `Grep` tool. The Bash gate was added to close this path; its effect is not in this snapshot yet.
- **Only 1,475 segments were RTK-wrapped.** Output compression covers a small part of shell traffic in this window. This is a finding, not a design goal that was met.
- **Native `Grep` was called once** in the window. Search ran through Bash.

## Read traffic and the graph ceiling

![Read tokens, measured and the graph ceiling](assets/read-tokens.svg)

The measured `Read` output is **458,712 text tokens** over 30 days (images excluded). The graph can only reduce the part of that traffic it can redirect. That share is not measured, so the savings are a model estimate:

```
saved_tokens = f × T × r

T = 458,712   measured Read text tokens (30 days)
r = 0.90      cited: the codebase-memory paper reports about ten times lower token cost
f = unknown   share of Read tokens the gate can redirect to the graph
```

Sensitivity, from the same formula. Rows are `f`, columns are `r`. Replace either with your own value:

| f \ r | 0.50 | 0.75 | 0.90 |
|---|---:|---:|---:|
| 0.10 | 22,936 | 34,403 | 41,284 |
| 0.25 | 57,339 | 86,008 | **103,210** |
| 0.50 | 114,678 | 172,017 | **206,420** |
| 0.75 | 172,017 | 258,026 | 309,631 |
| 1.00 (ceiling) | 229,356 | 344,034 | **412,841** |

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

Rules that depend on the model's choice get ignored under pressure. PreToolUse hooks make the choice for it, but only in the cases where the graph clearly wins. Two nudge hooks add context without blocking.

| Hook | Event | Blocks or adds | What the model is told |
|---|---|---|---|
| `cbm-symbol-gate` | PreToolUse, `Grep` | Blocks a bare identifier of 3+ characters with no `path`, `glob` or `type` | Use `search_graph` with `name_pattern`, then `get_code_snippet` |
| `cbm-read-gate` | PreToolUse, `Read` | Blocks a whole-file read of a source file over 400 lines with no `offset`/`limit` | Use `search_graph` / `get_code_snippet`, or a ranged `Read` |
| `cbm-read-gate` (image block) | PreToolUse, `Read` | Blocks `png`, `jpg`, `webp` and `gif` Reads unless `~/.claude/allow-image-reads` exists | Use `browser_snapshot` or `get_page_text`; an image costs tokens on every later turn |
| `cbm-bash-gate` | PreToolUse, `Bash` | Blocks `cat`/`less`/`more` of a source file over 400 lines, and a bare-identifier `grep`/`rg` with no path or glob | Use `search_graph` and `get_code_snippet`, or `sed -n 'START,ENDp'` |
| `context-budget-nudge prompt` | UserPromptSubmit | Adds a line when the session context passes 120K tokens (hard line at 200K) | Run `/checkpoint`, then `/clear` before unrelated work |
| `context-budget-nudge start` | SessionStart | Adds a line when the session starts on Opus | Run `/model haiku` unless the session is planning |

All blocking gates follow the same contract:

- exit `2` to block, `0` to pass;
- exit `0` on any parse or runtime error, so a broken hook never stops work (fail-open);
- never block documentation, configuration or non-source files.

**What the gates have not yet shown.** The symbol and read gates were added on 2026-12-15. The Bash gate, the image block and the nudges were added on 2026-12-16. None of their effect on tool volume is in the snapshot. They were verified by feeding them events in the test suite, not by a live session. A blocked call also costs a retry, and the retry rate is not logged.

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

Rules: one review per finished module, after tests pass. A task escalates one tier after two failed attempts. The main session is set to Haiku, with `opusplan` as the switch for planning-heavy work. The configured default is not what the sessions ran on: Opus sessions made up most recent entries in the logs, so the routing policy is an open decision, and the start-of-session nudge exists to make the choice visible. The full contract is in [docs/ROUTING.md](docs/ROUTING.md).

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
| Code discovery | File search and reads | Graph first, enforced by three hooks | `hooks/` |
| Whole-file reads of large sources | Allowed | Blocked above 400 lines without a range | `hooks/cbm-read-gate` |
| Raw shell reads of large sources | Allowed | Blocked above 400 lines; bare-identifier search redirected | `hooks/cbm-bash-gate` |
| Image Reads | Allowed | Blocked unless opted in | `hooks/cbm-read-gate` |
| Shell output | Raw | RTK-condensed (wrapped commands only) | `docs/ARCHITECTURE.md` |
| Second implementer | None | Codex, gated by quota | `scripts/codex-quota.py` |
| Review gate | Optional | One Opus review per module | `docs/ROUTING.md` |
| Measurement | Session cost display | Reproducible script and pinned snapshot | `scripts/measure.py` |

The public setups in this space are the everything-claude-code harness, the awesome-claude-code list and the AGENTS.md standard. As far as their public descriptions show, this setup's distinct choices are enforced lookup order, a size gate on the rules for both tools, quota-gated delegation to Codex, and a published measurement script. Those are the claims to check, and the comparison is about design choices, not a ranking.

## What it does not prove

No benchmark of this setup against vanilla Claude Code on the same tasks has been run. Until one is run, no speed, quality or cost difference is claimed. The unmeasured items are:

- **Gate effect**: the share of Reads the graph redirects (`f`), and whether tool volume falls after the gates.
- **Output compression**: the token effect of RTK on shell output. The 60 to 90 percent reduction is cited from RTK's README and was not measured here.
- **Image cost**: the 1,500-token figure per image is a model estimate, not a measured value.
- **Quality**: revision rates, test pass rates and time to done. The `agent-eval` skill is the planned tool for this, and no task set has been defined yet.
- **Skill listing cost**: the tokens used by always-on skill names and descriptions.

The window moves as new transcripts arrive, so a fresh `measure.py` run will not match the snapshot exactly. On 2026-12-16, a re-run of the v2 rules gave 24,196 tool calls against 24,189 in the snapshot. The snapshot is the record, and it is what the charts are built from.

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
python3 -I scripts/make_charts.py docs/snapshot-2026-12-16-v2.txt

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
│   ├── ARCHITECTURE.md                 layers, gates, memory, delegation, file map
│   ├── ROUTING.md                      model-to-job table, escalation, the Haiku tradeoff
│   ├── MEASUREMENTS.md                 method, measured values, corrections, gaps
│   ├── COMPARISON.md                   feature comparison, overhead, labelled estimates
│   ├── RESEARCH.md                     cited sources with trust levels and open items
│   ├── snapshot-2026-12-16-v2.txt      pinned measurement snapshot behind every chart
│   └── snapshot-2026-12-16-v1-superseded.txt   earlier snapshot, undercounted (kept for the record)
├── hooks/
│   ├── cbm-symbol-gate          PreToolUse Grep: bare-identifier search to the graph
│   ├── cbm-read-gate            PreToolUse Read: whole-file reads of large sources, image Reads
│   ├── cbm-bash-gate            PreToolUse Bash: cat of large sources, bare-identifier grep
│   ├── context-budget-nudge     UserPromptSubmit and SessionStart: context size and model nudges
│   └── cbm-session-reminder     SessionStart: graph binary adapter
├── scripts/
│   ├── measure.py               reproduces every measured value (v2 counting rules)
│   ├── make_charts.py           builds the SVG charts from a snapshot
│   ├── codex-quota.py           Codex dispatch gate (weekly quota)
│   ├── context-budget.sh        always-on instruction size gate
│   └── build-codex-agents.py    generates Codex AGENTS.md from shared rules
├── examples/
│   └── settings.hooks.example.json
└── tests/
    ├── test_hooks.py            40 tests: gates, nudges and the measure classifier
    └── test_charts.py           4 tests: snapshot parsing, savings formula, raw Bash segments, SVG validity
```

## Corrections on the record

Earlier figures that were wrong are listed in [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md#corrections-to-earlier-figures). The main ones:

- **The v1 counter undercounted Bash by about 41%.** It kept one tool call per message id, which dropped the tool calls in streamed messages. On the same logs, on the same day, the v1 rules count 10,293 Bash calls and 14,513 tool calls, and the v2 rules count 17,478 and 24,196. The rule change accounts for the whole gap. The v1 snapshot is kept, marked superseded, and no figure here comes from it.
- **The "623 raw search calls, 6.1% of Bash" figure is withdrawn.** It came from the v1 counter. Under v2 the raw search and read segments are 13,521.
- **Read counts rose with the same fix.** On the same logs, `Read` calls went from 1,101 (v1 rules) to 1,333 (v2 rules).
- **Images were not in the token estimate.** The 899 image results were counted separately from the text estimate, and the estimate now says so.
- **An early count of "18 graph calls vs 1,882 Reads" included maintenance calls and repeated message records.** The deduplicated count is 8 lookups against 1,331 reads.
- **Summing the cumulative cost rows gave $14,562.** Taking the last row per session gives $1,346.97.
- **The main model was recorded as `opusplan`.** It is Haiku, with `opusplan` as the planning switch.

## Limitations

- Built for one developer's workflow. The routing table assumes access to Claude Opus, Sonnet and Haiku and to Codex; adjust it for your subscription.
- Gates block tool calls and can cost a retry. Measure the retry rate before relying on them.
- Token figures use a 4-characters-per-token approximation, not a tokenizer. Image tokens use a model estimate of 1,500 per image.
- The Bash gate resolves the file of `cd X && cat file` against the session directory, not `X`. It fails open, so this limit lets a dump through rather than blocking work.
- No independent benchmark of the whole setup against vanilla Claude Code has been run.

## License

MIT. See [LICENSE](LICENSE).
