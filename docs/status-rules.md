# Rules for the status table

The table in [README.md](../README.md) is generated from [status.md](status.md) by `tools/status_table.py`.

## Verified
- A tick needs the same output as the original on inputs not used to build the program, apart from the clock and the
  leftover memory listed in [quirks.md](quirks.md).
- Differences are listed beside the row. A row with any listed difference or gap is "parity with notes".
- Windows and macOS need the full unseen set, the same jobs as Linux with the same outputs required. A sample or a
  build that only succeeds earns no tick.

## Stale
- Every result carries the commit and date it was checked at.
- When shared runtime code (the hosts, the lifters, the loader) changes, results from older builds are stale until rerun.

## Updates
- Check runs write their counts to a results file, the table is generated from it, and a person commits it.
- Nothing produced by or from the original tools is committed: counts, commits and dates only.

## How a result gets stamped
- `tools/check.py --tier full` writes [results.json](results.json) on a pass and removes the stamp on a failure.
  A smoke run stamps nothing.
- The stamp holds a hash of everything that can change a verdict or a built program: `native/*.c`, `*.h` and `*.py`,
  `recomp/*.py`, `*.h`, `*.c` and `*.sh`, `tools/*.py` and `tools/*.json`, `tools/checks/*.py`, `tools/jobs/*.py`,
  `validate/*.py` and the `*.sh` files at the root. Files named `test_*` and `selftest*` are left out. Any change to a
  hashed file makes every stamp stale. A recorded pass of a single job is dropped by any change to `tools/recompile.py`.
- A row is ticked only when every stamp it names is current. `docs/status-keys.json` names the stamp keys of a row that
  has more than its program's own, and may state the number of jobs they must count. A row with no stamp at all shows
  ⬜ never stamped, apart from 🕘 awaiting restamp.
- After a run: `python3 tools/status_table.py`, then commit `results.json` and `README.md`.
- A tick needs both a current stamp and a parity status in status.md, which records that the inputs were unseen.

## Not in place yet
- `check.py` cannot tell whether a job set is unseen. status.md still records that by hand.
- Programs with no check in `tools/checks/local.json` cannot be stamped until one is added.
- A change to a tool's own spec or job maker does not make its stamp stale.
- No CI runs the full tier yet. CI checks only that the README matches status.md and results.json.
- There is no macOS build. Porting is a later target ([plan.md](plan.md)).
