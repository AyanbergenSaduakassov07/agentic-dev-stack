# Changelog

All notable changes to this repository. Dates are the date of the change. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses [Semantic Versioning](https://semver.org/) for its hooks and scripts. Documentation-only changes do not bump the version.

## [Unreleased]

- Added `docs/HISTORY.md` and a "Current setup" section: the slimmed setup and why.

### Fixed

- `codex-quota.py` blocks when either the weekly or the five-hour window is at or over the threshold, and returns `2` when a window is missing. It checked only the weekly window before.
- `measure.py --days` now applies to every metric by record timestamp, including cost.
- `measure.py` counts every `tool_use` block. Deduplicating by message id dropped parallel calls, so the pinned snapshot undercounts tool calls.
- `codex-quota.py` ignores a window that has already reset.
- Docs: corrected the rule for combining savings, and the main model (`opusplan`).

### Added

- `tests/test_codex_quota.py` (7 tests), 3 tests for `measure.py`, and a GitHub Actions workflow. The suite now has 31 tests.

- `scripts/make_charts.py`: builds four SVG charts (hero, tool calls, Read tokens, instruction budget) from a snapshot file. Stdlib only. Missing keys raise an error instead of being filled in.
- `docs/snapshot-2026-12-16.txt`: pinned measurement snapshot. Every chart and every figure in the README comes from this file.
- `tests/test_charts.py`: 3 tests for snapshot parsing, the savings formula and SVG validity. The suite now has 18 tests.
- Sensitivity table in `docs/COMPARISON.md`: savings for `f` (redirect share) by `r` (graph reduction), all labelled as model estimates.
- Every figure in the docs carries a label: measured, cited or model estimate.
- `scripts/make_diagrams.py`: builds six SVG figures (Orca workspace, hook pipeline, model routing, memory flow, skill activation, two-agent flow). Stdlib only, deterministic output.
- `tests/test_diagrams.py`: 3 tests. Every SVG is well-formed with a viewBox and title, every box stays inside its canvas, and committed assets match the generator byte for byte. The suite now has 21 tests.

### Changed

- README rewritten as a full description of the setup: workspace, surfaces, rules, skills, agents and routing, hooks (shipped versus local), memory, two-agent flow, engineering practice, measurements, status and open items. Ten figures embedded. The pinned snapshot values and labels are unchanged.
- Figures restyled to one editorial system: paper background, ink text, a single accent for gates and open items, hairline rules, figure numbers. The four snapshot charts use the same palette. No external style guide was applied.
- README rewritten around the snapshot numbers, with embedded charts, a Bash breakdown and a Read ceiling. Earlier snapshot values (1,081 Reads, 446,572 tokens, $1,336.22) are replaced by the 2026-12-16 values.
- `docs/MEASUREMENTS.md` gained a pinned-snapshot note and a budget row.
- Git history was rewritten to remove author contact details from earlier commits.

## [0.1.0] - 2026-12-15

### Added

- Hooks: `cbm-symbol-gate` (blocks bare-identifier Grep without scope), `cbm-read-gate` (blocks whole-file reads of source files over 400 lines), `cbm-session-reminder` (SessionStart adapter for the graph binary).
- Scripts: `codex-quota.py` (Codex dispatch gate at 80% weekly), `context-budget.sh` (15 KB always-on limit), `build-codex-agents.py` (generates Codex `AGENTS.md`), `measure.py` (reproduces the usage figures).
- `examples/settings.hooks.example.json` with portable `$HOME` paths.
- `tests/test_hooks.py`: 15 regression tests for both gates and the measurement classifier.
- Documentation: architecture, routing, measurements with corrections, comparison with vanilla Claude Code, research notes with trust levels.
- `measure.py` reports Read output characters, counted from deduplicated transcripts. Earlier notes had no Read output figure.

### Known limits

- Gates see the `Grep` and `Read` tools only. Searches run through `Bash` are not covered.
- Gate behaviour has been checked with direct events, not in a live session.
- No task-level benchmark against vanilla Claude Code has been run.
