> English translation of [docs/ops/devlog/README.md](../../../../../docs/ops/devlog/README.md). The Chinese original is authoritative.

# Development Log

Record each development task in a separate row, with one file per month: `2026-10.csv`, `2026-11.csv`, etc.

This log only records information not found in Git: **the reason for the change, how it was validated, whether it was merged, whether it was pushed, and any outstanding tasks.**
For information about which files were modified and the descriptions of each commit, refer to Git. Detailed plans and decisions should be written in `docs/ops/planning/<topic>/YYYYMMDD-topic.md`, and links to these documents should be placed in the `doc` column here.

## When to Write

- Before merging a branch into `main`, add a row to that branch and set the status to `merged`. This row is merged along with the code.
- After pushing, change the status of that row to `pushed`. This small change does not need to be pushed separately; it can be included in the next log entry.
- If work is stopped or abandoned, add a row and set the status to `in_progress` or `abandoned`.  The `follow_up` field should describe where the work was stopped.
- If two branches are being worked on simultaneously and a conflict occurs during merging, keep both rows and sort them by date.

## Columns

All cells should be enclosed in double quotes (just like in `docs/ops/planning/*.csv`), and no line breaks are allowed within the cells.

| Column | Description |
|---|---|
| `date` | The date (YYYY-MM-DD) when the change was merged (or stopped), and must match the month in the filename. |
| `branch` | The name of the branch. |
| `commits` | The commit IDs on the branch, separated by `; `. The commit that created this row does not need to be listed here, so a branch with only one commit will have an empty value in this column. |
| `area` | The area of the code that was modified. See the table below for possible values; multiple areas should be separated by `; `. |
| `type` | One of the following: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`. This should match the commit prefix. |
| `summary` | A brief description of what was done. |
| `reason` | A brief explanation of why the change was made (e.g., user feedback, bug report). |
| `validation` | The tests that were run and the results; if no tests were run, specify that here. |
| `status` | One of the following: `in_progress`, `merged`, `pushed`, `abandoned`. |
| `follow_up` | Any outstanding tasks; leave blank if there are none. |
| `doc` | A link to relevant documentation, relative to the `docs/` directory. Leave blank if no documentation is available; `merged` and `pushed` rows require a file to exist. |

Possible values for `area`: `api` (Rust API), `jobs` (task execution), `db`, `pipeline` (Python pipeline), `ai` (AI service), `cli`, `contracts`, `frontend`, `ops` (development, deployment, CI), `docs`, `security`.

## Checks

```bash
python3 ops/development/check_devlog.py          # Checks the number of columns, date format, valid values, and the existence of the 'doc' path.
python3 ops/development/check_devlog.py --git    # Also checks that the commit IDs can be found in the local Git repository.
```

The CI system uses a shallow clone, so it cannot find older commits. Therefore, the `--git` option is only run locally.