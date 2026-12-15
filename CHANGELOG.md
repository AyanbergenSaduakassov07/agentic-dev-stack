# Changelog

All notable changes to this repository. Dates are the date of the change. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses [Semantic Versioning](https://semver.org/) for its hooks and scripts. Documentation-only changes do not bump the version.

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
