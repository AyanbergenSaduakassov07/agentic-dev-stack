# agentic-dev-stack

**A complete AI-engineering stack, built and measured on real work.** Claude Code and OpenAI Codex, orchestrated as one team: model routing across three tiers, a single rules file that feeds both agents, a code knowledge graph that enforces its own lookup order, token gates that block wasteful reads, output compression, durable memory, and a quota gate that decides when Codex takes the work.

Most setups are a folder of prompts. This one is an operating system for agents: it measures itself, tests its own enforcement hooks, and publishes the numbers, including the ones that were wrong at first.

- **Enforced, not suggested.** Two PreToolUse gates steer symbol lookups to the graph and stop whole-file reads of large sources. Rules that depend on good intentions fail under pressure; these don't.
- **Measured, with the corrections kept.** `scripts/measure.py` reproduces every figure from local logs. [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md) keeps the earlier mistakes on the record.
- **Two agents, one rulebook.** A single source file generates the Claude and Codex instructions, and a size gate keeps both under budget.
- **Tested.** 15 regression tests cover the gates and the measurement classifier. Hooks fail open, so a bug never stops work.
- **Honest about its limits.** Every number is labelled measured, cited, or model estimate. See [docs/COMPARISON.md](docs/COMPARISON.md). The hook and script files are copies of the files used in daily work, with personal paths removed. The rules files (`CLAUDE.md`, `core-rules.md`) are described rather than included, because they contain personal and project context.

> Read this first: the numbers below are labelled by how they were obtained. **Measured** numbers come from the included `scripts/measure.py`, which reads your own local logs. **Cited** numbers link to third-party sources. **Model estimates** are arithmetic on stated assumptions, not observations.

## What is in the box

| Layer | What it does | Where |
|---|---|---|
| Model routing | Opus for planning and review, Sonnet for bounded implementation, Haiku for lookups, Codex as a second implementer | [docs/ROUTING.md](docs/ROUTING.md) |
| Shared rules | One source file (`core-rules.md`) feeds both Claude and Codex through a generated `AGENTS.md` | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Code knowledge graph | codebase-memory-mcp indexes each repository; symbol lookups go to the graph before any file read | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#code-knowledge-graph) |
| Token gates | PreToolUse hooks steer symbol lookups and whole-file reads to the graph | [hooks/](hooks/) |
| Output compression | RTK wraps shell commands so noisy output is condensed before the model reads it | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#output-compression) |
| Persistent memory | GBrain (local MCP knowledge store) with a write-back rule per project; an Obsidian mirror for cross-project reading | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#memory) |
| Quota gate | Dispatches work to Codex only when its weekly quota is below a threshold | `scripts/codex-quota.py` |
| Budget gate | Fails when always-on instructions exceed 15 KB, so context stays lean | `scripts/context-budget.sh` |

## Measured usage (30-day window, one developer)

Run `python3 -I scripts/measure.py --days 30` on your own machine to reproduce. Snapshot from the author's logs at publication:

| Measure | Value |
|---|---|
| Transcripts in window | 133 |
| Tool calls (deduplicated by message id) | 14,252 |
| `Read` calls | 1,081 |
| Characters returned by `Read` | 1,786,289 (about 447 K tokens at 4 characters per token) |
| Bash calls | 10,201 |
| Codebase-memory **symbol lookups** | 9 |
| Codebase-memory index maintenance | 89 |
| Sessions with cost tracked | 109 |
| Cost, last cumulative row per session | $1,336.22 |

The honest reading: graph lookups were rare before the gates existed. The gates in `hooks/` are the answer to that, and the next measurement window should show whether `Read` volume drops. See [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md) for method, corrections and what is still unmeasured.

## Cited context (third-party)

- Claude Code loads CLAUDE.md, auto memory, MCP tool names and skill descriptions at session start, and tool schemas add substantially more. Community traces report 20K to 33K tokens of overhead before the first prompt. See [docs/RESEARCH.md](docs/RESEARCH.md).
- codebase-memory-mcp reports large token reductions against file-exploration baselines. Its strongest result is a self-published arXiv preprint; independent replication was not found.
- RTK reports 60 to 90 percent reductions in shell output. Its own README says these figures measure shell output, not the bill.

## Model estimates: what the setup could save

Full formulas and the parameter table are in [docs/COMPARISON.md](docs/COMPARISON.md). The short version, with every input labelled:

| Item | Value | Label |
|---|---|---|
| Read output, 30 days | 446,572 tokens (1,786,289 characters ÷ 4) | Measured |
| Share of Reads the graph gate can redirect (`f`) | Unknown; shown at 25%, 50%, 100% | Not measured |
| Graph token reduction (`r`) | 90%, from the cited "ten times lower cost" | Cited |
| Estimated Read tokens saved, 30 days | 100,479 / 200,957 / 401,915 for `f` = 25% / 50% / 100% | Model estimate |
| Always-on instructions, Claude | 13,042 bytes, about 3,260 tokens | Measured, then estimate |
| Average cost per tracked session | $12.26 ($1,336.22 ÷ 109) | Measured, derived |

The levers overlap, so their reductions are not added together. The Read ceiling is the largest single lever. The output-compression effect is not estimated, because the shell output volume was not measured. Replace `f` with a measured value after a window with the gates enabled.

## Repository layout

```
agentic-dev-stack/
├── README.md
├── LICENSE                  MIT
├── CONTRIBUTING.md          labelling rules, gate-change process, commit format
├── CHANGELOG.md
├── .gitignore
├── docs/
│   ├── ARCHITECTURE.md      layers, gates, memory, delegation, file map
│   ├── ROUTING.md           model-to-job table, escalation, the Haiku tradeoff
│   ├── MEASUREMENTS.md      method, measured values, corrections, gaps
│   ├── COMPARISON.md        feature comparison, overhead, labelled estimates
│   └── RESEARCH.md          cited sources with trust levels and open items
├── hooks/
│   ├── cbm-symbol-gate      PreToolUse: bare-identifier Grep to the graph
│   ├── cbm-read-gate        PreToolUse: whole-file Read of large sources
│   └── cbm-session-reminder SessionStart: graph binary adapter
├── scripts/
│   ├── measure.py           reproduces every measured value
│   ├── codex-quota.py       Codex dispatch gate (weekly quota)
│   ├── context-budget.sh    always-on instruction size gate
│   └── build-codex-agents.py generates Codex AGENTS.md from shared rules
├── examples/
│   └── settings.hooks.example.json
└── tests/
    └── test_hooks.py        15 regression tests (gates and measure classifier)
```

## Install (summary)

1. Copy `hooks/*` to `~/.claude/hooks/` and `chmod +x` them.
2. Merge `examples/settings.hooks.example.json` into `~/.claude/settings.json`.
3. Run `python3 -I scripts/measure.py` to take a baseline before you change anything else.

Hooks fail open: a bug in a hook never blocks work. See [CONTRIBUTING.md](CONTRIBUTING.md) before changing gate behaviour.

## Limitations

- Built for one developer's workflow. The routing table assumes access to Claude Opus, Sonnet and Haiku and to Codex; adjust for your subscription.
- Gates block tool calls and can cost a retry. Measure the retry rate before relying on them.
- Token figures use a 4-characters-per-token approximation, not a tokenizer.
- No independent benchmark of the whole setup against vanilla Claude Code on the same tasks has been run.

## License

MIT. See [LICENSE](LICENSE).
