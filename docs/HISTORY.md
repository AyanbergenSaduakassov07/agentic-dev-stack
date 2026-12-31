# How this setup got here, and why

A decision record, written from the working notes. Dates are as recorded in those notes.

## Phase 1: build it up (to mid December 2026)

Claude Code, Codex and Antigravity were connected to one local memory server (GBrain) and a code graph (codebase-memory). One rules file generated the others. Hooks were added for rules the models tended to skip: graph lookup before file reads, and blocks on destructive shell commands. Work was split across git worktrees with an independent review before commit.

**Why:** three tools with separate rules and memories drift apart, and prose rules get ignored under pressure.

## Phase 2: measure and audit (15 to 28 December)

- A measurement script was written after two hand-made figures turned out wrong (see [MEASUREMENTS.md](MEASUREMENTS.md#corrections-to-earlier-figures)).
- The first audit graded the setup B. Weak points: one reviewer as a single point of failure, slow merging of agent branches, duplicated rules.
- Free models were added as a fallback, for non-sensitive code only, because their terms may allow prompts to be used.

## Phase 3: hardening (31 December)

- Per-client memory tokens moved into the macOS Keychain.
- The destructive-command guard was rewritten after probes bypassed it.
- The Codex quota gate learned to watch both usage windows.
- About seventy skills were hidden from the model to keep context small.

## Phase 4: an outside audit (31 December)

A review by another model found real defects in this repository: the quota gate checked one window, the usage script filtered dates inconsistently, the savings rule was wrong, and there was no CI. Fixing them exposed two more: the gate stayed blocked after a window reset, and tool calls were undercounted because parallel calls share a message id.

**Lesson:** tests written by the author pass; an independent reviewer finds what they miss.

## Phase 5: subtraction (31 December)

The honest finding was that the setup had more machinery than the work needed.

| Removed | Why |
|---|---|
| Code-graph gates and reminders | Graph lookups stayed rare and no benefit was shown |
| Memory lookup on every prompt | It added unrelated facts and cost context |
| 13 of 17 agents, rules that spawned agents automatically | One session does most tasks |
| Unused connectors, automatic note mirroring | Nothing depended on them |

Kept: the destructive-command guard, linting, one review per finished module, shared memory on demand, worktrees.

Alternatives (Paperclip, Multica, cmux, Paradev, Agent Orchestrator) were considered from their descriptions and not tried. The decision was to stay on Orca: it already covered worktrees and supervised workers, and nothing showed that switching would help.

The setup is now frozen for 30 days. The test is what ships and how much has to be redone.
