# Architecture

This setup has six layers. Each one does one job, and each can be removed without breaking the others.

```
 user prompt
     │
     ▼
┌─────────────────────────── Claude Code session ───────────────────────────┐
│ CLAUDE.md ──imports──► core-rules.md, RTK.md        (always-on rules)     │
│ SessionStart hooks ──► graph reminder, handoff pointer, memory recall     │
│                                                                            │
│ model routing (opusplan main; opus plan/review; sonnet build)           │
│        │                                                                   │
│        ▼ tool call                                                         │
│ PreToolUse gates:  Grep → cbm-symbol-gate   Read → cbm-read-gate          │
│                    Bash → rtk rewrite (output compression)                 │
│        │                                                                   │
│        ▼                                                                   │
│ codebase-memory-mcp  (graph lookups)   GBrain MCP  (durable memory)       │
│ PostToolUse: ruff lint   Stop: cost tracker   SessionEnd: vault sync      │
└────────────────────────────────────────────────────────────────────────────┘
     │
     ▼ delegated work
 Codex (second implementer)  ◄── codex-quota.py gate (weekly and 5 h < 80%)
```

## 1. Rules layer

- `~/.claude/CLAUDE.md` holds the routing table, context habits and the compact-instruction policy. It imports the shared file below.
- `core-rules.md` is the single source of rules for both tools. Codex reads a generated `AGENTS.md`, built by `build-codex-agents.py`. Editing the source and regenerating keeps the two in sync.
- `RTK.md` tells the model how to read condensed command output.

Rules files load every session, so their size is a cost. `context-budget.sh` fails when the always-on total exceeds 15,360 bytes (15 KB) for either tool. The check runs weekly.

## 2. Routing layer

Each agent file sets a `model:` field. The main session model is set in `settings.json`. The table in [ROUTING.md](ROUTING.md) is the contract.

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

## 4. Enforcement gates (PreToolUse)

Rules that depend on the model's choice get ignored under pressure. These two hooks make the choice for it, but only on the cases where the graph clearly wins.

| Hook | Matcher | Blocks | Message to model |
|---|---|---|---|
| `cbm-symbol-gate` | `Grep` | A bare identifier of 3+ characters with no `path`, `glob` or `type` | Use `search_graph` with `name_pattern`, then `get_code_snippet` |
| `cbm-read-gate` | `Read` | A whole-file read of a source file over 400 lines with no `offset`/`limit` | Use `search_graph`/`get_code_snippet`, or a ranged `Read` |

Both gates:

- exit `2` to block, `0` to pass;
- exit `0` on any parse or runtime error (fail-open), so a broken hook never stops work;
- never block documentation, configuration or non-source files.

Known limits, stated plainly:

- The gates see only the `Grep` and `Read` tools. Search done through `Bash` (`grep`, `rg`, `cat`, `head`, `find`) passes through. In the measurement window, Bash ran 10,240 calls, and 623 of them were raw search or read commands.
- The gates were verified by feeding them events from the test suite, not by a live session. Run `tests/test_hooks.py` after any edit.

## 5. Output compression (Bash)

The RTK PreToolUse hook rewrites Bash commands to a condensed form. It covers only Bash output. Built-in `Read`, `Grep` and `Glob` results are not rewritten.

## 6. Memory

- **GBrain**: a local MCP knowledge store. Each project has one page. Durable events (decisions, milestones, root causes, blockers) are appended as dated sections, never written over an existing page. Facts about people go to `remember`.
- **Obsidian mirror**: a read-only vault rebuilt from project status files at session end. Cross-project context comes from here when GBrain is thin.

## 7. Delegation and quota

- Bounded implementation tasks can go to Codex. Before dispatch, `codex-quota.py` reads the weekly and five-hour usage windows from the local Codex session log. Exit code `1` (either window at or above 80%) or `2` (no complete record) means: implement with Sonnet instead.
- Review always comes from a different agent from the implementer.
- Two failed attempts on one task escalate one tier. There are no retry loops.

## File map

| Path | Role |
|---|---|
| `hooks/cbm-symbol-gate` | Grep gate |
| `hooks/cbm-read-gate` | Read gate |
| `hooks/cbm-session-reminder` | SessionStart graph reminder (adapter to the MCP binary) |
| `scripts/codex-quota.py` | Codex dispatch gate |
| `scripts/context-budget.sh` | Always-on size gate |
| `scripts/build-codex-agents.py` | Generates Codex `AGENTS.md` from the shared rules |
| `scripts/measure.py` | Reproduces the measurements in [MEASUREMENTS.md](MEASUREMENTS.md) |
| `examples/settings.hooks.example.json` | Hook registration to merge into `settings.json` |
| `tests/test_hooks.py` | Regression tests for the gates and the measure classifier |
