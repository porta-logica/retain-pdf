> English translation of [docs/ops/planning/api-reorg/20261017-旧地址用量报表.md](../../../../../../docs/ops/planning/api-reorg/20261017-旧地址用量报表.md). The Chinese original is authoritative.

# Old Address Usage Report

> Date: 2026-10-17
> Branch: `ops/route-usage-report`
> Tool: `ops/development/route_usage_report.py`

## Purpose

After the API refactoring, many endpoints have new addresses. The old addresses were initially preserved (in the "Old Address" column of the API documentation).
There are currently 58 old addresses listed. Before deleting them, we need to know if anyone is still using them. Static code analysis cannot determine this because the frontend addresses are constructed dynamically, and the complete URL cannot be found in the source code; this caused a misjudgment in `internal/agent/operations` in the past.

The application is already counting the usage of each endpoint based on a **route template** (`backend/api/src/app/route_usage.rs`),
and the results are stored in `<data_root>/diagnostics/route-usage.json`. This script compares the usage counts with the registration table and generates a report.

## How to Run

In the repository root:

```bash
python3 ops/development/route_usage_report.py                     # Automatically finds data/**/diagnostics/route-usage.json
python3 ops/development/route_usage_report.py data/diagnostics/route-usage.json   # Specifies the file (can be multiple)
python3 ops/development/route_usage_report.py --json              # Machine-readable output
```

This script only uses standard libraries, does not depend on Cargo, and does not connect to the running application. The registration table is read directly using regular expressions from the `crate::endpoints!` declaration in the `backend/api/src/app/router/` directory. The tests verify that the parsed endpoints correspond one-to-one with the entries in `backend/api/docs/routes.txt`. If the format of the registration table changes, this test will fail.

Report Contents:

- For each usage file: `since`, `updated_at`, number of routes, total number of calls.
- For each old address (method, path, new address, file where the route is defined), the number of calls in each file, and the number of calls to its new address.
- Two sections: "Still in Use" (sorted by total calls from highest to lowest) and "Zero Calls".
- A separate column for "Routes present in usage data but not in the registration table": These are likely leftover data from addresses that have been deleted or renamed.

Conventions:

- The data directories and usage files are different for single-user, multi-user, and `single-check` environments, so they are separated by file and not merged.
- Axum automatically handles GET routes as HEAD requests. The usage data records this as `HEAD /path`, and the report includes this in the same path's GET count.
- If the new address of an old address only specifies the path and not the method (e.g., the new address for `POST /ocr/jobs` is `/jobs`),
  the number of calls to the new address is the sum of the calls recorded for all methods registered at that path.

## How to Reset

```bash
python3 ops/development/route_usage_report.py --reset data/diagnostics/route-usage.json          # Prints what will be done
python3 ops/development/route_usage_report.py --reset data/diagnostics/route-usage.json --yes    # Executes the reset
```

Executing the reset = renaming the original file to `route-usage.<UTC timestamp>.json` in the same directory, and creating a new file with `since` set to the current time and `routes` set to an empty list.

**The application must be stopped first.** The `route_usage.rs` file is written as follows: It is read once at startup, and subsequent counts are incremented in memory;
The entire count in memory is written back to the file every 60 seconds, and is not written when the application is shut down. If the application is running while the reset is performed, the old counts in memory will overwrite the new file.
The script checks the `updated_at` timestamp: it will refuse to execute if the file was updated within the last 120 seconds. You must ensure the application is stopped before running the reset, or use the `--even-if-running` flag.
Note: Counts from the last few minutes before shutdown are lost, which does not affect the "Is it in use?" question.

## Standard Process

1. Stop the application, reset the usage files in each data directory (using `--reset … --yes`), and then restart the application.
2. Use the application for a few days (covering common operations on various frontend pages, AI services, and desktop applications).
3. Run the report and examine the "Still in Use" and "Zero Calls" sections.
4. Send the list of "Zero Calls" to the frontend team for confirmation. The frontend addresses are constructed dynamically, so "zero calls" only indicates that no one has used that specific address during that time, and does not necessarily mean there are no users. The frontend team should verify and add any accidentally missing paths.
5. Delete the old addresses after confirmation: Delete the corresponding entry in the registration table, update the processing function, update the documentation, and take a snapshot of the API in the same branch.

The old addresses that are "Still in Use" should not be deleted immediately. Instead, the frontend team should update them to the new addresses, and then a new round of reset and testing should be performed after the change.

## Limitations

- The data from a few days only covers what has been done in the last few days. Features used only monthly may show zero calls, so the list must be reviewed by the frontend team, not simply deleted after running the report.
- Only registered route templates are counted. Requests that do not match a route (404) are not counted.
- The counts do not distinguish between different calling clients. Calls from the AI service, the desktop application, and the browser are all combined.