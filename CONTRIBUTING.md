# Contributing

Thanks for looking. This repository documents a working setup, so changes should keep the documentation honest about what was measured and what was not.

## Ground rules

1. **Label every number.** Use one of three labels: *measured* (reproducible with `scripts/measure.py`), *cited* (with a link and a trust note), or *model estimate* (with its formula and every parameter shown). Do not present an estimate as a measurement.
2. **Reproduce before you publish.** A new measured value needs a command that produces it. Add the command to `scripts/measure.py` first.
3. **No personal or client data.** No names, email addresses, client or employer project names, absolute home paths, tokens or keys. Use `$HOME` and generic names such as `project-a`.
4. **Hooks fail open.** Any hook must exit `0` on bad input or internal error. A broken hook must never stop work.
5. **Tests for logic.** Non-trivial logic changes need a test in `tests/`. Run the suite before opening a change:

   ```bash
   python3 -m unittest discover -s tests -v
   ```

## Changing a gate

Gate behaviour is the part most likely to surprise a user. Before changing `cbm-symbol-gate` or `cbm-read-gate`:

- Add a failing test for the case you want to change.
- Say in the pull request what the gate now blocks and what it now allows.
- Include the measurement window that motivated the change.

## Commit messages

Use the Conventional Commits prefix: `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `perf`, `ci`. One logical change per commit.

```
docs: correct Read ceiling after dedup fix

The earlier figure counted repeated message records. Recount with
scripts/measure.py and update MEASUREMENTS.md.
```

## Pull requests

- Describe the change, the test that covers it, and any measured effect.
- If a number changed, show the old and new values and the command that produced them.
- Keep documentation in step with code. A change to a gate updates `docs/ARCHITECTURE.md`.

## Reporting problems

Open an issue with: the hook name, the event JSON with paths and content removed, the exit code, and the stderr message.
