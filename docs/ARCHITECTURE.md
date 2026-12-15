# Architecture

This setup has six layers. Each one does one job, and each can be removed without breaking the others.

```
 user prompt
     │
     ▼
┌─────────────────────────── Claude Code session ───────────────────────────┐
│ CLAUDE.md ──imports──► core-rules.md, RTK.md        (always-on rules)     │
│ SessionStart hooks ──► graph reminder, handoff pointer, model nudge       │
│ UserPromptSubmit hook ──► context-size nudge (warns above 120K tokens)    │
│                                                                            │
│ model routing (haiku main; opus for plan/review; sonnet for build)         │
│        │                                                                   │
│        ▼ tool call                                                         │
│ PreToolUse gates:  Grep → cbm-symbol-gate                                 │
│                    Read → cbm-read-gate (source size, image reads)        │
│                    Bash → cbm-bash-gate (cat of large files, bare grep)   │
│                    Bash → rtk rewrite (output compression)                 │
│        │                                                                   │
│        ▼                                                                   │
│ codebase-memory-mcp  (graph lookups)   GBrain MCP  (durable memory)       │
│ PostToolUse: ruff lint   Stop: cost tracker   SessionEnd: vault sync      │
└────────────────────────────────────────────────────────────────────────────┘
     │
     ▼ delegated work
 Codex (second implementer)  ◄── codex-quota.py gate (weekly quota < 80%)
```

## 1. Rules layer

- `~/.claude/CLAUDE.md` holds the routing table, context habits and the compact-instruction policy. It imports the shared file below.
- `core-rules.md` is the single source of rules for both tools. Codex reads a generated `AGENTS.md`, built by `build-codex-agents.py`. Editing the source and regenerating keeps the two in sync.
- `RTK.md` tells the model how to read condensed command output.

Rules files load every session, so their size is a cost. `context-budget.sh` fails when the always-on total exceeds 15,360 bytes (15 KB) for either tool. The check runs weekly.

## 2. Routing layer

Each agent file sets a `model:` field. The main session model is set in `settings.json`. The table in [ROUTING.md](ROUTING.md) is the contract. The SessionStart nudge warns when a session starts on Opus. Whether the start event carries the model name is not verified in this repository, so the nudge stays silent when the field is absent.

## 3. Code knowledge graph

codebase-memory-mcp parses each repository once into a graph of symbols and call edges, stored locally. Lookups return a symbol's definition, its callers, or a short snippet, instead of a whole file.

Lookup order, enforced by the rules and by the gates:

1. `search_graph` to find a symbol by name.
2. `trace_path` to find callers and impact.
3. `get_code_snippet` to read the function or class body.
4. Grep for literals, configuration and non-code files. Read with `offset`/`limit` when a region is needed.

Indexing rules:

- Every project in use has its own index. Stale indexes for deleted worktrees are removed.
- `.cbmignore` excludes vendored or generated code. One repository dropped from 8,944 nodes to 581 after its vendored subtree was excluded. The figures are from one repository and are not a general benchmark.

## 4. Enforcement gates (PreToolUse, plus two nudges)

Rules that depend on the model's choice get ignored under pressure. These hooks make the choice for it, but only on the cases where the graph clearly wins.

| Hook | Event and matcher | Blocks or adds | Message to model |
|---|---|---|---|
| `cbm-symbol-gate` | PreToolUse, `Grep` | Blocks a bare identifier of 3+ characters with no `path`, `glob` or `type` | Use `search_graph` with `name_pattern`, then `get_code_snippet` |
| `cbm-read-gate` | PreToolUse, `Read` | Blocks a whole-file read of a source file over 400 lines with no `offset`/`limit` | Use `search_graph`/`get_code_snippet`, or a ranged `Read` |
| `cbm-read-gate` (image block) | PreToolUse, `Read` | Blocks `png`, `jpg`, `jpeg`, `webp` and `gif` Reads unless `~/.claude/allow-image-reads` exists | Use `browser_snapshot` or `get_page_text` |
| `cbm-bash-gate` | PreToolUse, `Bash` | Blocks `cat`/`less`/`more` of a source file over 400 lines; blocks `grep`/`rg` with a bare identifier and no path or glob | Use `search_graph` and `get_code_snippet`, or `sed -n 'START,ENDp'` |
| `context-budget-nudge prompt` | UserPromptSubmit | Adds a line above 120K tokens of context (hard line above 200K) | Run `/checkpoint`, then `/clear` before unrelated work |
| `context-budget-nudge start` | SessionStart, `startup` | Adds a line when the session starts on Opus | Run `/model haiku` unless the session is planning |

All blocking gates:

- exit `2` to block, `0` to pass;
- exit `0` on any parse or runtime error (fail-open), so a broken hook never stops work;
- never block documentation, configuration or non-source files.

The nudges never block. They print one line to stdout, which Claude Code adds to the model's context.

Known limits, stated plainly:

- **Bash search was the open path.** Before the Bash gate, the gates saw only `Grep` and `Read`. In the measurement window, Bash ran 17,475 calls with 13,521 raw search or read segments (`grep`, `rg`, `cat`, `head`, `tail`, `find`, `ls`), by the v2 classifier. The Bash gate covers the two cases that clearly beat a graph lookup. It does not cover every raw search.
- **`cd X && cat file` is resolved against the event's working directory**, not `X`. The gate fails open here, so such a dump passes.
- **A `grep` that filters piped output is never blocked**, by design. Only the first command in a pipeline is checked for a dump; a later stage is not.
- **The context nudge counts only the newest assistant usage block.** It does not account for compaction, and it reads the transcript tail (512 KB).
- The gates were verified by feeding them events from the test suite, not by a live session. Run `tests/test_hooks.py` after any edit.

## 5. Output compression (Bash)

The RTK PreToolUse hook rewrites Bash commands to a condensed form. It covers only Bash output. Built-in `Read`, `Grep` and `Glob` results are not rewritten. The Bash gate and the RTK rewrite both match `Bash`. How Claude Code combines their results when both fire is not tested in this repository, so this setup does not rely on it.

## 6. Memory

- **GBrain**: a local MCP knowledge store. Each project has one page. Durable events (decisions, milestones, root causes, blockers) are appended as dated sections, never written over an existing page. Facts about people go to `remember`.
- **Obsidian mirror**: a read-only vault rebuilt from project status files at session end. Cross-project context comes from here when GBrain is thin.

## 7. Delegation and quota

- Bounded implementation tasks can go to Codex. Before dispatch, `codex-quota.py` reads the weekly and five-hour usage windows from the local Codex session log. Exit code `1` at or above 80% weekly usage means: implement with Sonnet instead.
- Review always comes from a different agent from the implementer.
- Two failed attempts on one task escalate one tier. There are no retry loops.

## File map

| Path | Role |
|---|---|
| `hooks/cbm-symbol-gate` | Grep gate |
| `hooks/cbm-read-gate` | Read gate: source size and image reads |
| `hooks/cbm-bash-gate` | Bash gate: large-file `cat` and bare-identifier `grep` |
| `hooks/context-budget-nudge` | UserPromptSubmit context-size nudge and SessionStart model nudge |
| `hooks/cbm-session-reminder` | SessionStart graph reminder (adapter to the MCP binary) |
| `scripts/codex-quota.py` | Codex dispatch gate |
| `scripts/context-budget.sh` | Always-on size gate |
| `scripts/build-codex-agents.py` | Generates Codex `AGENTS.md` from the shared rules |
| `scripts/measure.py` | Reproduces the measurements in [MEASUREMENTS.md](MEASUREMENTS.md) (v2 counting rules) |
| `scripts/make_charts.py` | Builds the SVG charts from a pinned snapshot |
| `examples/settings.hooks.example.json` | Hook registration to merge into `settings.json` |
| `tests/test_hooks.py` | Regression tests for the gates, the nudges and the measure classifier |
| `tests/test_charts.py` | Regression tests for the snapshot parser, the savings formula and the SVG output |
