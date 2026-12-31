# agentic-dev-stack

![agentic-dev-stack at a glance](assets/hero.svg)

**How one engineer runs AI agents on real work, written down in full.** Orca is the workspace. Claude Code is the main agent. Codex is the second implementer, and Claude reviews its output. Behind them sit one rules file that feeds every agent, a code knowledge graph whose lookup order is enforced by hooks, a durable memory store, output compression, and a quota gate that decides who builds what.

This repository documents the whole setup: the surfaces, the rules, the skills, the agents, the hooks, the memory, the measurements, and the open items. It also ships the small parts that can be run and tested here: three hooks, the measurement script, the chart and diagram generators, and their tests.

> **How to read the numbers.** Every figure carries one of three labels.
> **Measured**: produced by `scripts/measure.py` from local logs, and reproducible.
> **Cited**: taken from a named third-party source, which may be self-reported.
> **Model estimate**: arithmetic on stated assumptions. It is not an observation, and every parameter is shown so you can replace it.

Last updated 2026-12-31. The measurement window is the pinned snapshot of 2026-12-16. Anything newer is marked as such.

---

## Current setup (31 December 2026)

The sections below describe the fuller setup. This is what runs now; where they differ, this wins. Why it changed: [docs/HISTORY.md](docs/HISTORY.md).

- **Workspace:** Orca, with worktrees and supervised workers.
- **Agents:** Claude Code first, Antigravity second, Codex for review and second opinions because its quota runs out first.
- **Default:** one agent per task, acceptance test written first, at most three unmerged worktrees per project. Swarms only for work that splits cleanly, with no nesting.
- **Subagents:** four (code review, security review, Python review, end-to-end tests).
- **Hooks:** destructive-command guard, lint and config protection. The graph gates are off.
- **Memory:** loaded at session start and searched on demand. Decisions live in each repository.
- **Checked:** a Claude worker and an Antigravity worker were each started through Orca, reported back and were released. Codex was not included in that check.

## Contents

1. [The workspace: Orca](#1-the-workspace-orca)
2. [The surfaces](#2-the-surfaces)
3. [Rules: one source for every agent](#3-rules-one-source-for-every-agent)
4. [Skills: what is live and what is parked](#4-skills-what-is-live-and-what-is-parked)
5. [Agents and model routing](#5-agents-and-model-routing)
6. [Hooks and gates](#6-hooks-and-gates)
7. [Memory](#7-memory)
8. [Two agents, one rulebook](#8-two-agents-one-rulebook)
9. [Engineering practice](#9-engineering-practice)
10. [The measured numbers](#10-the-measured-numbers)
11. [Where the tool calls went](#11-where-the-tool-calls-went)
12. [Read traffic and the graph ceiling](#12-read-traffic-and-the-graph-ceiling)
13. [Always-on budget](#13-always-on-budget)
14. [How it compares](#14-how-it-compares)
15. [Status: what is done and what is open](#15-status-what-is-done-and-what-is-open)
16. [Install and reproduce](#16-install-and-reproduce)
17. [Repository layout](#17-repository-layout)
18. [Corrections, limitations and license](#18-corrections-limitations-and-license)

---

## 1. The workspace: Orca

Orca is where the work happens. It holds the repositories as folder contexts, gives each task its own git worktree, and runs terminals for every agent. The setup relies on three things Orca provides:

- **Worktrees per task.** Each task gets a branch named `agent/<task>` in its own worktree. Two agents never edit the same checkout.
- **Terminals an agent can read and wait on.** The `orca-cli` skill drives them: read the output, wait for a prompt, send input. Codex workers are started this way.
- **MCP servers configured once.** GBrain, exa and figma are registered in Orca's settings. Credentials are entered in Orca's own fields, not written into files in the repository.

![Orca workspace: sessions, worktrees and services](assets/orca-layout.svg)

Orca's own status is part of the honest picture. GBrain is configured in Orca, but the end-to-end check from a fresh Orca session is still open. exa and figma still show a sign-in prompt in Orca and are not yet usable from Orca sessions. These are listed under [status](#15-status-what-is-done-and-what-is-open).

## 2. The surfaces

| Surface | Used for | Notes |
|---|---|---|
| **Claude Code** | Main agent: planning, implementing, reviewing, memory | Model `opusplan`: Opus plans, Sonnet executes. Hooks and gates run here. |
| **Codex CLI** | Second implementer on bounded specs | Started from Orca, gated by quota, reviewed by Claude. Its rules come from a generated `AGENTS.md`. |
| **OpenCode** | Third client for the shared GBrain memory | Reads its GBrain token from the environment, not from the config file. |
| **Antigravity (agy)** | Headless runs and reviews | Runs with permission prompts skipped, by owner decision. |
| **Claude Desktop and cloud sessions** | Other Claude sessions on the same rules | Cloud sessions run with permission prompts skipped, by owner decision. |
| **Playwright** | Browser checks of UI work | Headless in Codex and Gemini configurations. Screenshots go to scratch space, never the repository. |

Every surface reads the same rules and the same memory. Switching surface does not change what the agent knows.

## 3. Rules: one source for every agent

Rules are the first layer, and they load on every turn, so they are kept short and checked for size.

- **`CLAUDE.md`** imports `core-rules.md`, the single source for shared rules. It also imports `RTK.md`, which tells the agent how shell output is condensed.
- **`AGENTS.md` for Codex** is generated from `core-rules.md` by `build-codex-agents.py`. After an edit to the source, the script rebuilds the Codex file. Nobody edits the generated file by hand.
- **A size gate.** `context-budget.sh` fails when the always-on instructions exceed 15,360 bytes for either tool. A weekly job runs it.

The rules themselves encode the engineering practice:

- **Code:** parameterized SQL only; secrets from environment variables, validated at startup; `logging`, not `print()`; no bare `except:`; no mutable default arguments; route handlers call a service layer, never the database directly.
- **Size:** functions under about 50 lines, files under about 800.
- **Tests:** non-trivial logic gets at least one runnable check. A bug fix gets a regression test before the fix.
- **Change:** the smallest correct change; no speculative abstraction; read the lines before editing them; stage only your own files.
- **Hygiene:** temporary output (screenshots, scratch scripts, dumps) goes outside the repository and never gets committed.
- **Verification:** failing tests and skipped steps are reported as they are. Nothing is described as verified unless it was run.

## 4. Skills: what is live and what is parked

Skills are loaded through the Skill tool. Each has a short description that the model sees, so the description decides whether a skill is used at all. Most installed skills are parked rather than active.

![Skill activation: what the model sees](assets/skills-map.svg)

The mechanism is `skillOverrides` in the Claude Code settings. Each skill is either active, `user-invocable-only` (hidden from the model, still run by typing `/name`), or `off`. At the time of writing: 76 skills are user-invocable-only, 29 are off, and 33 skill directories are installed.

Why parking is better than deleting: a parked skill costs nothing on every turn, and it stays one command away. The live set is kept to the work the engineering practice above covers: AI engineering, applied AI, deep tech, coding in Python, TypeScript and React, and the workflow skills (grilling a plan, test-first development, diagnosing bugs, checkpoints, review).

Two skills need a note. `ui-ux-pro-max` is parked and is run by name when a design task needs it. The Figma skills are parked while the Figma sign-in in Orca is pending.

## 5. Agents and model routing

Seventeen subagents are defined. Each one has a `model:` field, and that field is the routing. The main session runs on `opusplan`: Opus while planning, Sonnet while executing.

![Model tiers, gates and escalation](assets/routing.svg)

| Job | Agent | Model |
|---|---|---|
| Plan, architecture, design choice | planner, architect | Opus |
| Implement a bounded spec with a test | Codex in its own worktree, or the main session | Codex / Sonnet |
| Build or type fixes | build-error-resolver | Sonnet |
| Tests, refactors, language review | tdd-guide, refactor-cleaner, python-reviewer, typescript-reviewer | Sonnet |
| Search, quick lookups, docs, git status | codebase-memory-scout, docs-lookup, git-helper, doc-updater | Haiku |
| Exhaustive claims (dead code, full impact) | codebase-memory-auditor | Sonnet |
| Verify each finished module before commit | code-reviewer (fallback: Codex review) | Opus |

Three rules govern it:

1. **One review per finished module**, after tests pass and before the commit. Not after every edit.
2. **Escalate one tier after two failed attempts**: Codex to Sonnet, Sonnet to Opus. No retry loops.
3. **Codex is gated.** Before dispatching, `codex-quota.py` reads the local session log. If the weekly or five-hour window is at or above 80%, or there is no data, Sonnet implements the task instead.

The full contract is in [docs/ROUTING.md](docs/ROUTING.md).

## 6. Hooks and gates

Hooks run around every tool call. Rules that depend on the model's choice get ignored under pressure, so the most important ones are hooks that block the wrong call.

![Hook pipeline around every tool call](assets/hook-pipeline.svg)

**Shipped in this repository** (`hooks/`, tested by `tests/test_hooks.py`):

| Hook | Event and matcher | Blocks | What the model is told |
|---|---|---|---|
| `cbm-symbol-gate` | PreToolUse, `Grep` | A bare identifier of 3+ characters with no `path`, `glob` or `type` | Use `search_graph` with `name_pattern`, then `get_code_snippet` |
| `cbm-read-gate` | PreToolUse, `Read` | A whole-file read of a source file over 400 lines with no `offset`/`limit` | Use `search_graph` / `get_code_snippet`, or a ranged `Read` |
| `cbm-session-reminder` | SessionStart | Nothing; it prints the graph lookup order at session start | The lookup order |

All gates follow one contract: exit `2` to block, `0` to pass. Any parse or runtime error exits `0`, so a broken hook never stops work. A gate never blocks documentation, configuration or non-source files.

**Installed locally and documented here, not shipped.** The local hook set is larger. It includes a destructive-command guard on Bash (blocks recursive `rm`, `find -delete`, `shred`, `/bin/rm`, `sh -c` strings, download-then-run, and any segment it cannot parse), an agent model gate (rejects a reviewer that is not on Opus and enforces the routing table), and a few more graph hooks. Those depend on local paths and credentials, so they stay out of the public repository.

**Since this was written** the graph gates were turned off on the author's own machine: graph lookups stayed rare and the benefit was not shown. The hooks remain here, tested, for anyone who wants them.

**What the gates have not yet shown.** The graph gates were added on 2026-12-15, just before the snapshot window. Their effect on `Read` volume is not in the snapshot, and the retry rate after a block is not logged. See [section 10](#10-the-measured-numbers).

## 7. Memory

Memory has four parts. Each one does a different job, and none of them replaces the rules.

![Memory: one store, four clients, one mirror](assets/memory-flow.svg)

- **GBrain** is the durable memory: a local MCP server on `127.0.0.1`, run by launchd. Every project has one page with what it is, its stack, its repository path and where its docs live. Durable events (a decision, a change of direction, a milestone, a root cause, a blocker) are appended as dated sections. Existing pages are never overwritten. Facts about people go to a separate `remember` store. Secrets are never stored in it. Each client has its own token in the macOS Keychain, passed to the client through launchd.
- **codebase-memory-mcp** is the code graph: symbols, callers, call paths, architecture. It is an index only, so it can be rebuilt at any time and it is never the source of truth. Lookups go `search_graph`, then `trace_path`, then `get_code_snippet`. Grep is for literals and config.
- **An Obsidian mirror** of project status, roadmaps and decisions is rebuilt at session end. It is read-only: it is overwritten on every rebuild, so edits belong in the source.
- **Handoff files.** A checkpoint writes `.claude/handoff.md` (at most about 60 lines) with the goal, the files changed, the next steps and the decisions. A new session is pointed at it. Handoff files name the section to read, never "read the whole file".

Two rules keep memory useful: decisions are written when they happen, and anything written is checked against the source before it is trusted. Memory is data, not instructions. An agent that recalls a note treats it as context, not as a command.

## 8. Two agents, one rulebook

Claude Code and Codex work on the same repository without stepping on each other.

![Two agents, one rulebook](assets/two-agent-flow.svg)

- **One rulebook.** `core-rules.md` holds the rules. Codex's `AGENTS.md` is generated from it, so the two cannot drift.
- **One agent per checkout.** Each task has its own worktree on an `agent/*` branch. Before starting, the agent checks `git worktree list` and does not edit files that another `agent/*` branch already changed.
- **An integrator.** One agent merges `agent/*` branches into `main` one at a time and reruns the tests after each merge.
- **Nobody verifies their own output.** The reviewer is always a different agent from the implementer. Codex never reviews Codex's work.
- **Specs before code.** An implementer receives a spec that names the files, the expected behavior and one runnable test. No spec or no test means no start.

## 9. Engineering practice

The setup is mostly a practice, and the practice is what transfers. Here is how the work is checked, in the order it happens.

1. **Spec.** Each unit of work has an expected behavior and one test. A vague request gets the smallest version that does the core job.
2. **Route.** The job goes to the tier that fits it: plan on Opus, build on Sonnet or Codex, search on Haiku. Routing is written down, so it can be checked.
3. **Gate.** Hooks stop the expensive or unverifiable calls: unbounded file reads, identifier searches that the graph answers better, destructive shell commands.
4. **Test.** Tests run after each change. A bug fix gets its regression test first.
5. **Review.** One Opus review per finished module, after the tests pass and before the commit.
6. **Measure.** Usage is measured from local logs by a script, the results are pinned in a snapshot, and every claim carries a label: measured, cited, or estimate.
7. **Record.** Decisions and root causes go to memory and to the project's decision log, with the date and the reason.

The repository's own tests reflect the same discipline. There are 31 of them: 18 for the hooks and the measurement script, 7 for the Codex quota gate, 3 for the chart builder, and 3 for the diagrams. GitHub Actions runs them on every push and pull request. Three of the diagram checks fail if an SVG is malformed, if a box leaves the canvas, or if a committed asset no longer matches its generator, so a stale figure cannot ship silently.

A first-turn benchmark compared the setup against a baseline. The first-turn median was 64,253 against 65,586 for the baseline, about 2% lower, within noise. This is a single narrow check. It is not a whole-setup benchmark, and the setup is not claimed to be faster or better on that basis.

## 10. The measured numbers

Pinned snapshot: [`docs/snapshot-2026-12-16.txt`](docs/snapshot-2026-12-16.txt), taken 2026-12-16 over a 30-day window on one developer's machine. The charts in this README are generated from that file.

**Known error in this snapshot:** the script then deduplicated by message id and dropped parallel tool calls, so call counts and the ratios built on them (including graph lookups per `Read`) are too low. It also did not limit cost to the window. Both are fixed in `scripts/measure.py`; the snapshot has not been re-taken.

| Measure | Value | Label |
|---|---:|---|
| Transcripts in window | 133 | Measured |
| Tool calls (undercounted, see above) | 14,352 | Measured |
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

Two derived ratios:

- **Bash is 71% of all tool calls** (10,240 of 14,352).
- **Graph lookups are rare next to reads.** There were 9 symbol lookups against 1,084 `Read` calls, about one lookup per 120 reads. This is the reason the gates exist.

## 11. Where the tool calls went

![Tool calls by type, measured](assets/tool-calls.svg)

The Bash share, split by the first word of each command:

- **623 of 10,240 Bash calls (6.1%) were raw search or read commands** (`grep`, `rg`, `cat`, `head`, `tail`, `find`, `ls`). The symbol gate does not see them, because it only covers the native `Grep` tool. A Bash-level check is the next step and is not implemented yet.
- **Only 81 Bash calls went through the RTK wrapper.** Output compression covered a small part of shell traffic in this window. This is a finding, not a goal that was met.
- **Native `Grep` was never called** in the window. Search ran through Bash.

## 12. Read traffic and the graph ceiling

![Read tokens, measured and the graph ceiling](assets/read-tokens.svg)

The measured Read output is **447,283 tokens** over 30 days. The graph can only reduce the part of that traffic it can redirect. That share is not measured, so the savings are a model estimate:

```
saved_tokens = f × T × r

T = 447,283   measured Read tokens (30 days)
r = 0.90      cited: the codebase-memory paper reports about ten times lower token cost
f = unknown   share of Read tokens the gate can redirect to the graph
```

Sensitivity, from the same formula. Rows are `f`, columns are `r`:

| f \ r | 0.50 | 0.75 | 0.90 |
|---|---:|---:|---:|
| 0.10 | 22,364 | 33,546 | 40,255 |
| 0.25 | 55,910 | 83,866 | **100,639** |
| 0.50 | 111,821 | 167,731 | **201,277** |
| 0.75 | 167,731 | 251,597 | 301,916 |
| 1.00 (ceiling) | 223,642 | 335,462 | **402,555** |

Bold cells are the three values in the chart. Every value is a model estimate. The gate-effect window is what will measure `f`.

Three rules keep these numbers honest:

1. **Do not add reductions that act on the same traffic.** A Read that the graph answers cannot also be compressed by RTK.
2. **Reductions on separate traffic do add.** The Read ceiling covers the graph lever only, not the whole setup.
3. **No total is given.** `f` and shell output volume are both unmeasured.

## 13. Always-on budget

![Always-on instruction budget](assets/budget.svg)

Rules load on every session, so their size is paid on every turn. The check fails when either tool's always-on total exceeds 15,360 bytes. The measured totals are 13,042 bytes for Claude Code and 10,604 bytes for Codex. At 4 characters per token, the Claude figure is about 3,260 tokens per session (model estimate). That is on top of the community-reported 20K to 33K tokens of startup overhead (cited).

## 14. How it compares

[docs/COMPARISON.md](docs/COMPARISON.md) has the full comparison, the overhead analysis and the labelled estimates. In short:

| Area | Vanilla Claude Code | This setup | Verifiable in |
|---|---|---|---|
| Always-on rules | None beyond the built-in prompt | Rules size-gated at 15 KB | `scripts/context-budget.sh` |
| Code discovery | File search and reads | Graph first, enforced by hooks | `hooks/` |
| Whole-file reads of large sources | Allowed | Blocked above 400 lines without a range | `hooks/cbm-read-gate` |
| Shell output | Raw | RTK-condensed (wrapped commands only) | `docs/ARCHITECTURE.md` |
| Second implementer | None | Codex, gated by quota | `scripts/codex-quota.py` |
| Review gate | Optional | One Opus review per module | `docs/ROUTING.md` |
| Measurement | Session cost display | Reproducible script and pinned snapshot | `scripts/measure.py` |

The public setups in this space include the everything-claude-code harness, the awesome-claude-code list and the AGENTS.md standard. As far as their public descriptions show, this setup's distinct choices are enforced lookup order, a size gate on the rules for both tools, quota-gated delegation to Codex, and a published measurement script. The comparison is about design choices, not a ranking.

## 15. Status: what is done and what is open

**Done and verified**

- Rules for Claude Code and Codex, generated from one source, with a size gate.
- Skill set reduced to the live list; the rest parked and recallable by name.
- Graph hooks shipped with tests; the destructive-command guard and model gate are in place locally.
- GBrain serving locally with a health check; each client has its own token from the Keychain.
- Measurement snapshot pinned; charts and diagrams generated from it and checked by tests (31 tests passing at the time of writing).
- The workspace documentation in this file, and the setup description kept outside the repository.

**Open**

- The Orca connection to GBrain is not yet verified end to end from a fresh Orca session.
- exa and figma need a sign-in inside Orca before Orca sessions can use them.
- The graph gates' effect on Read volume is not yet measured; a new snapshot after a few weeks of gated use will show it.
- Bash search commands still bypass the graph gate; a Bash-level check is not implemented.
- A scheduled weekly maintenance run has been configured but has not run yet.
- The GBrain server upgrade is pending the owner's decision.

Owner-only actions (credential rotation, sign-ins, approvals) are tracked in the owner's private notes. This public file records only the verified state.

## 16. Install and reproduce

**Install the shipped parts**

1. Copy `hooks/*` to `~/.claude/hooks/` and make them executable.
2. Merge `examples/settings.hooks.example.json` into `~/.claude/settings.json`.
3. Take a baseline before changing anything else: `python3 -I scripts/measure.py --days 30`.

Hooks fail open: a bug in a hook never blocks work. Read [CONTRIBUTING.md](CONTRIBUTING.md) before changing gate behavior.

**Reproduce the numbers and figures**

```bash
# Measured values from your own logs (counts only; no prompts, paths or file contents are printed)
python3 -I scripts/measure.py --days 30

# Charts from the pinned snapshot (stdlib only, no network)
python3 -I scripts/make_charts.py docs/snapshot-2026-12-16.txt assets

# Diagrams (stdlib only, deterministic)
python3 -I scripts/make_diagrams.py assets

# Regression tests for hooks, the measure classifier, charts and diagrams
python3 -m unittest discover -s tests -v
```

`make_charts.py` reads any snapshot file with the same keys, so you can rebuild every chart from your own measurements. A missing key raises an error; the script never fills a value in.

## 17. Repository layout

```
agentic-dev-stack/
├── README.md                     this page
├── LICENSE                       MIT
├── CONTRIBUTING.md               labelling rules, gate-change process, commit format
├── CHANGELOG.md
├── assets/                       SVG figures
│   ├── hero.svg                  generated by make_charts.py
│   ├── budget.svg                generated by make_charts.py
│   ├── read-tokens.svg           generated by make_charts.py
│   ├── tool-calls.svg            generated by make_charts.py
│   ├── orca-layout.svg           generated by make_diagrams.py
│   ├── hook-pipeline.svg         generated by make_diagrams.py
│   ├── routing.svg               generated by make_diagrams.py
│   ├── memory-flow.svg           generated by make_diagrams.py
│   ├── skills-map.svg            generated by make_diagrams.py
│   └── two-agent-flow.svg        generated by make_diagrams.py
├── docs/
│   ├── ARCHITECTURE.md           layers, gates, memory, delegation, file map
│   ├── ROUTING.md                model-to-job table, escalation, the main-model tradeoff
│   ├── MEASUREMENTS.md           method, measured values, corrections, gaps
│   ├── COMPARISON.md             feature comparison, overhead, labelled estimates
│   ├── RESEARCH.md               cited sources with trust levels and open items
│   └── snapshot-2026-12-16.txt   pinned measurement snapshot behind the charts
├── hooks/
│   ├── cbm-symbol-gate           PreToolUse: bare-identifier Grep to the graph
│   ├── cbm-read-gate             PreToolUse: whole-file Read of large sources
│   └── cbm-session-reminder      SessionStart: graph lookup order
├── scripts/
│   ├── measure.py                reproduces every measured value
│   ├── make_charts.py            builds the SVG charts from a snapshot
│   ├── make_diagrams.py          builds the SVG diagrams
│   ├── codex-quota.py            Codex dispatch gate (weekly and five-hour windows)
│   ├── context-budget.sh         always-on instruction size gate
│   └── build-codex-agents.py     generates Codex AGENTS.md from the shared rules
├── examples/
│   └── settings.hooks.example.json
└── tests/
    ├── test_hooks.py             18 tests: gates and measure script
    ├── test_codex_quota.py       7 tests: both quota windows, missing data
    ├── test_charts.py            3 tests: snapshot parsing, savings formula, SVG validity
    └── test_diagrams.py          3 tests: SVG validity, canvas bounds, assets match the generator
```

## 18. Corrections, limitations and license

**Corrections on the record.** Earlier figures that were wrong are listed in [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md#corrections-to-earlier-figures). The main ones:

- An early count of "18 graph calls vs 1,882 Reads" included maintenance calls and repeated message records. The deduplicated count is 9 lookups against 1,084 reads in the snapshot.
- Summing the cumulative cost rows gave $14,562. Taking the last row per session gives $1,340.43.
- At the 2026-12-16 snapshot the main model was Haiku, although it had been recorded as `opusplan`. The setting is `opusplan` now.

**Limitations**

- Built for one developer's workflow. The routing table assumes access to Claude Opus, Sonnet and Haiku and to Codex; adjust it for your subscription.
- Gates block tool calls and can cost a retry. Measure the retry rate before relying on them.
- Two surfaces run with permission prompts skipped, by owner decision. Whether the local hooks apply on those surfaces is not verified.
- Token figures use a 4-characters-per-token approximation, not a tokenizer.
- No independent benchmark of the whole setup against vanilla Claude Code has been run.

**License.** MIT. See [LICENSE](LICENSE).
