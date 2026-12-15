# Changelog

All notable changes to this repository. Dates are the date of the change. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses [Semantic Versioning](https://semver.org/) for its hooks and scripts. Documentation-only changes do not bump the version.

## [Unreleased]

### Added

- `hooks/cbm-bash-gate` (PreToolUse, `Bash`): blocks `cat`, `less` and `more` of a source file over 400 lines, and `grep`/`rg` with a bare identifier and no path or glob. Splits commands on `&&`, `||` and `;`. Fail-open.
- Image block in `hooks/cbm-read-gate`: blocks `png`, `jpg`, `jpeg`, `webp` and `gif` Reads unless `~/.claude/allow-image-reads` exists. An image stays in context and costs tokens on every later turn.
- `hooks/context-budget-nudge`: a UserPromptSubmit line above 120K tokens of context (hard line above 200K), and a SessionStart line when a session starts on Opus. Never blocks.
- `docs/snapshot-2026-12-16-v2.txt`: pinned measurement snapshot under the v2 counting rules. Every chart and every figure in the README comes from this file. It includes the three budget keys that `make_charts.py` requires.
- `scripts/make_charts.py`: builds four SVG charts (hero, tool calls, Read tokens, instruction budget) from a snapshot file. Stdlib only. Missing keys raise an error instead of being filled in.
- `tests/test_charts.py`: 4 tests for snapshot parsing, the savings formula, the raw-Bash derivation and SVG validity.
- `tests/test_hooks.py`: 40 tests in total, covering the symbol gate, the read gate (including images), the Bash gate, the nudges, and the v2 measure classifier and deduplication.
- Sensitivity table in `docs/COMPARISON.md`: token savings for `f` (redirect share) by `r` (graph reduction), all labelled as model estimates.
- Every figure in the docs carries a label: measured, cited or model estimate.

### Changed

- `scripts/measure.py` now uses the v2 counting rules:
  - a tool call is counted once per tool-use block id (v1 counted once per message id, which dropped calls in streamed messages);
  - a Bash command is split on `&&`, `||` and `;`, and each segment is classified by its first word after any `VAR=value` prefix (v1 read only the first word of the whole command);
  - `Read` output is counted once per tool-use id, and image results are counted separately from text.
- `docs/COMPARISON.md`: the Read figure is a token bound, not a dollar saving. A Read is re-read on every later turn, and `measure.py` does not record turns after a Read, so no dollar figure is computed.
- `docs/MEASUREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/COMPARISON.md` and `README.md` are rewritten around the v2 figures. The v1 snapshot is no longer cited.
- `examples/settings.hooks.example.json` adds the Bash gate and the two context-budget nudges.
- `README.md`: the "Corrections on the record" section now lists the v1 undercount and the withdrawn raw-command share.

### Fixed

- The v1 counter undercounted Bash by about 41% on the same logs (10,293 against 17,478 Bash calls). The rule change accounts for the whole gap.
- The "623 raw search calls, 6.1% of Bash" figure came from the v1 counter and is withdrawn. Under v2 the raw search and read segments are 13,521.
- Image results were not counted anywhere in the Read figures. They are now counted separately and labelled as a model estimate in token terms.

### Superseded

- `docs/snapshot-2026-12-16.txt` is renamed to `docs/snapshot-2026-12-16-v1-superseded.txt`. Its counts are kept for the record and are not used for any figure.

### Known limits

- The Bash gate does not cover every raw search. It blocks the two cases where the graph clearly wins.
- `cd X && cat file` is resolved against the event's working directory, not `X`. The gate fails open here.
- Gate and nudge behaviour has been checked with direct events, not in a live session.
- The SessionStart model nudge depends on the start event carrying the model name, which is not verified in this repository.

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
