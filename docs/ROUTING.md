# Model routing

Each kind of job goes to the cheapest model that can do it well. The routing is set in two places: the main session model in `settings.json`, and a `model:` field in each agent file.

## Routing table

| Job | Agent or path | Model |
|---|---|---|
| Plan, architecture, design choice | `planner`, `architect` | Opus |
| Implement a bounded spec with a test | Codex in its own worktree, or the main session | Sonnet, or Codex |
| Build and type fixes | `build-error-resolver` | Sonnet |
| Tests, refactors, language review | `tdd-guide`, `refactor-cleaner`, `python-reviewer`, `typescript-reviewer` | Sonnet |
| Search, quick lookups, docs, git status and push | `codebase-memory-scout`, `docs-lookup`, `git-helper`, `doc-updater` | Haiku |
| Exhaustive claims (dead code, full impact, refactor safety) | `codebase-memory-auditor` | Sonnet |
| Verify each finished module before commit | `code-reviewer` (fallback: Codex review) | Opus |
| Main interactive session | `settings.json` `model` | Haiku |

For a planning-heavy session, switch the main model to `opusplan` (Opus in plan mode, Sonnet while executing).

## Rules

- **One review per finished module**, after tests pass. Not per edit.
- **Nobody reviews their own output.** The reviewer is always a different agent from the implementer.
- **Escalate one tier after two failed attempts.** Codex escalates to Sonnet, and Sonnet escalates to Opus. There are no retry loops.
- **Safety guards**: `--no-verify` is blocked by a hook, and lint configuration files are protected from edits by a hook.

## Why this split

- Planning errors are expensive and rare, so they get the strongest model.
- Implementation against a bounded spec with a test is the most frequent task and is checked by the test, so a mid-tier model is enough.
- Lookups are the highest-volume task and need the least reasoning, so they go to the smallest model.
- Review is run once per module, so its higher cost is paid rarely.

## Tradeoff to decide

The main session runs on Haiku, while implementation is routed to Sonnet. A Haiku session that writes code directly will be weaker than a Sonnet session. This setup accepts that for cost, and routes real implementation through Sonnet or Codex instead. Measure the revision rate of Haiku-authored changes before choosing a different default.

## Model IDs

Model aliases are used in agent files (`opus`, `sonnet`, `haiku`) so the routing survives model version changes. Pin exact IDs only when a reproducible benchmark requires it.
