#!/usr/bin/env python3
"""Interface Usage Report：Before deleting the old address，Have there been any updates on these addresses recently?；Also, as written on the registration form“Who is using it?”（`by(…)`，
2026-11-22 Start）And reconciliation with actual usage.

rust_api Count the number of API calls based on the route template（`backend/api/src/app/route_usage.rs`），Dropped
`<data_root>/diagnostics/route-usage.json`。 This script handles both the counting and the interface registration table（In the routing file:
`crate::endpoints!` Table）Align，List each old address（It was written at the end of the line `old "<New address>"` those）Number of times called：

    python3 ops/development/route_usage_report.py                    # Automatic search data/**/diagnostics/route-usage.json
    python3 ops/development/route_usage_report.py data/diagnostics/route-usage.json
    python3 ops/development/route_usage_report.py --json             # Machine-readable
    python3 ops/development/route_usage_report.py --reset data/diagnostics/route-usage.json          # What would "只打印" do?
    python3 ops/development/route_usage_report.py --reset data/diagnostics/route-usage.json --yes    # Truly zero

Source code for the read-only registration table（Regular expression parsing），Not dependent on cargo，It also doesn't include running applications.

Zero（--reset）Important considerations，Let's start by looking at... route_usage.rs How was this file written?：
- Read this file once when the application starts，Subsequently, the count continues to accumulate in memory；
- Every 60 Instantly write the entire count from memory back to the file（Temporary file + rename），No need to write once when shutting down；
- Therefore, clearing the data while running doesn't work：The next time the disk is written to, the old count stored in memory will overwrite the new file.
**The application must be stopped first，Reset again，Restart**；The first thing I read when the file was opened was the new file content，Starting from scratch.
The script will check the file for `updated_at`：Not enough 120 Just a few seconds ago, it was still updating，The application is likely still running in the background，Reject zero-COVID policy
（I did indeed stop, and I also wanted to achieve zero，Add `--even-if-running`）。
Zero = Rename and save the original file in the same directory `route-usage.<UTC Timestamp>.json`，Write it again `since` For now,
`routes` A new, empty file. Without `--yes` Only print the plan.

Reconcile（“Who is using it?”And the number of calls）：
- Written `by(none)`（Not called）However, it is still in use：Most likely, the registration was done incorrectly，Or, they can be manually adjusted during development；
- I wrote code that was intended to be called from various files, but it was never actually called in any of those files：The caller might be in a different environment（The data directory for the desktop installation package is not located here）、
  It might no longer be needed. Just a reminder，It might not always be wrong.

HEAD Request：axum Regarding GET Automatic routing HEAD，Record in the quantity column `HEAD /Path`. It merges the report with the one located on the same path GET Count，
Don't treat it as"Not listed on the registration form"。

Errors and slow performance（2026-11-24 Start）：There are too many configuration files `route_stats`（Classification of status codes for each interface `status`、Time-based bucketing `latency_ms`，
See route_usage.rs），The report lists 5xx Or, there may be more than 1 The interface for handling requests with a one-second delay. This feature was not present in the previous version of the file，This section is empty.
Real-time monitoring of error rate,P95 Use `GET /metrics` Proceed Prometheus（docs/api/08-Debugging and diagnostics/04-Operational metrics.md）。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ROUTER_DIR_REL = Path("backend") / "api" / "src" / "app" / "router"
USAGE_FILE_NAME = "route-usage.json"
RUNNING_WINDOW_SECONDS = 120

METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")

# An entry in the registration form：  GET "/Path" => Module::Processing function, signed by(web, cli) [unlimited_body] owner(jobs) old "/New path";
# Instructions are provided below `///` Inside，First, remove all comments from the code.
ENDPOINT_RE = re.compile(
    r"\b(?P<method>" + "|".join(METHODS) + r")\s+"
    r'"(?P<path>[^"]*)"\s*=>\s*'
    r"(?P<handler>[\w:]+)\s*,\s*"
    r"(?P<access>\w+)\s*"
    r"(?:by\((?P<users>[^)]*)\))?\s*"
    r"(?:\[(?P<flags>[^\]]*)\])?\s*"
    r"(?:owner\((?P<owner>\w+)\))?\s*"
    r'(?:old\s+"(?P<old>[^"]*)")?\s*;'
)
# More than 1 Time-based bucketting（route_usage.rs of LATENCY_BUCKET_KEYS）
SLOW_BUCKETS = ("le_5000", "gt_5000")
# Header：    owner: jobs;
TABLE_OWNER_RE = re.compile(r"^\s*owner:\s*(?P<owner>\w+)\s*;", re.MULTILINE)


class Endpoint:
    def __init__(self, method: str, path: str, handler: str, access: str,
                 flags: list[str], replaced_by: str | None, router_file: str,
                 users: list[str] | None = None, owner: str = "") -> None:
        self.method = method
        self.path = path
        self.handler = handler
        self.access = access
        self.flags = flags
        self.replaced_by = replaced_by
        self.router_file = router_file
        self.users = users or []
        self.owner = owner

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"


# ---------------------------------------------------------------- Registration Form

def strip_comments(text: str) -> str:
    """Remove `//`、`///`、`//!` Note: The addresses in the registration form do not include `//`，Cutting off rows is sufficient."""
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def parse_endpoint_file(path: Path, rel: str) -> list[Endpoint]:
    text = strip_comments(path.read_text(encoding="utf-8"))
    table_owner = TABLE_OWNER_RE.search(text)
    found = []
    for match in ENDPOINT_RE.finditer(text):
        flags = [flag.strip() for flag in (match.group("flags") or "").split(",") if flag.strip()]
        users = [user.strip() for user in (match.group("users") or "").split(",") if user.strip()]
        found.append(Endpoint(
            method=match.group("method"),
            path=match.group("path"),
            handler=match.group("handler"),
            access=match.group("access"),
            flags=flags,
            replaced_by=match.group("old"),
            router_file=rel,
            users=users,
            owner=match.group("owner") or (table_owner.group("owner") if table_owner else ""),
        ))
    return found


def load_registry(router_dir: Path, repo_root: Path) -> list[Endpoint]:
    endpoints: list[Endpoint] = []
    for source in sorted(router_dir.rglob("*.rs")):
        try:
            rel = source.relative_to(repo_root).as_posix()
        except ValueError:
            rel = source.as_posix()
        endpoints.extend(parse_endpoint_file(source, rel))
    return endpoints


# ---------------------------------------------------------------- Quantity file

def discover_usage_files(repo_root: Path) -> list[Path]:
    return sorted((repo_root / "data").glob(f"**/diagnostics/{USAGE_FILE_NAME}"))


def load_usage(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    routes = data.get("routes") or {}
    route_stats = data.get("route_stats") or {}
    return {
        "path": path,
        "since": data.get("since", ""),
        "updated_at": data.get("updated_at", ""),
        "routes": {str(key): int(value) for key, value in routes.items()},
        # 2026-11-24 Started；The previous file was empty
        "route_stats": {
            str(key): {
                "status": {str(k): int(v) for k, v in (value.get("status") or {}).items()},
                "latency_ms": {str(k): int(v) for k, v in (value.get("latency_ms") or {}).items()},
            }
            for key, value in route_stats.items()
        },
    }


def label_for(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return path.as_posix()


# ---------------------------------------------------------------- Report

def build_report(usages: list[dict], labels: list[str], registry: list[Endpoint]) -> dict:
    registered = {endpoint.key for endpoint in registry}
    paths_by_method: dict[str, set[str]] = {}
    for endpoint in registry:
        paths_by_method.setdefault(endpoint.path, set()).add(endpoint.method)

    def effective_counts(usage: dict) -> dict[str, int]:
        """HEAD Merging paths with the same name GET；The rest are in their original condition."""
        counts: dict[str, int] = {}
        for key, value in usage["routes"].items():
            method, _, path = key.partition(" ")
            if method == "HEAD" and "GET" in paths_by_method.get(path, set()):
                key = f"GET {path}"
            counts[key] = counts.get(key, 0) + value
        return counts

    per_file = [effective_counts(usage) for usage in usages]

    def counts_of(key: str) -> list[int]:
        return [counts.get(key, 0) for counts in per_file]

    def replacement_info(endpoint: Endpoint) -> dict:
        new_path = endpoint.replaced_by or ""
        same_method = f"{endpoint.method} {new_path}"
        if same_method in registered:
            key, counts = same_method, counts_of(same_method)
        else:
            # New address: New method（Or, it might be a typo）：Add up all the methods that have been registered on this path
            methods = sorted(paths_by_method.get(new_path, set()))
            keys = [f"{method} {new_path}" for method in methods]
            counts = [sum(per_file[i].get(k, 0) for k in keys) for i in range(len(per_file))]
            key = " / ".join(keys) if keys else same_method
        return {"key": key, "path": new_path, "counts": counts, "total": sum(counts),
                "registered": key in registered or bool(paths_by_method.get(new_path))}

    old_entries = []
    for endpoint in registry:
        if endpoint.replaced_by is None:
            continue
        counts = counts_of(endpoint.key)
        old_entries.append({
            "method": endpoint.method,
            "path": endpoint.path,
            "key": endpoint.key,
            "router_file": endpoint.router_file,
            "counts": counts,
            "total": sum(counts),
            "replacement": replacement_info(endpoint),
        })

    unknown: dict[str, list[int]] = {}
    for counts in per_file:
        for key in counts:
            if key not in registered and key not in unknown:
                unknown[key] = counts_of(key)
    unknown_entries = [
        {"key": key, "counts": counts, "total": sum(counts)}
        for key, counts in sorted(unknown.items())
    ]

    # Reconcile：Registered“Who is using it?”And the number of calls
    declared_none_but_called = []
    declared_used_but_silent = []
    for endpoint in registry:
        if not endpoint.users:
            continue
        counts = counts_of(endpoint.key)
        entry = {"key": endpoint.key, "users": endpoint.users, "owner": endpoint.owner,
                 "router_file": endpoint.router_file, "counts": counts, "total": sum(counts)}
        if endpoint.users == ["none"] and entry["total"] > 0:
            declared_none_but_called.append(entry)
        elif endpoint.users not in (["none"], ["multiuser"]) and entry["total"] == 0 and usages:
            declared_used_but_silent.append(entry)

    # Errors and slow performance：For each document route_stats Combined，HEAD Merging paths with the same name GET
    merged: dict[str, dict[str, int]] = {}
    for usage in usages:
        for key, stats in usage.get("route_stats", {}).items():
            method, _, path = key.partition(" ")
            if method == "HEAD" and "GET" in paths_by_method.get(path, set()):
                key = f"GET {path}"
            entry = merged.setdefault(key, {"requests": 0, "4xx": 0, "5xx": 0, "slow": 0})
            entry["requests"] += usage["routes"].get(f"{method} {path}", 0)
            entry["4xx"] += stats["status"].get("4xx", 0)
            entry["5xx"] += stats["status"].get("5xx", 0)
            entry["slow"] += sum(stats["latency_ms"].get(bucket, 0) for bucket in SLOW_BUCKETS)
    errors_and_slow = sorted(
        ({"key": key, **entry} for key, entry in merged.items() if entry["5xx"] or entry["slow"]),
        key=lambda e: (-e["5xx"], -e["slow"], e["key"]),
    )

    with_calls = sorted((e for e in old_entries if e["total"] > 0),
                        key=lambda e: (-e["total"], e["key"]))
    zero_calls = sorted((e for e in old_entries if e["total"] == 0), key=lambda e: e["key"])

    return {
        "files": [
            {
                "path": label,
                "since": usage["since"],
                "updated_at": usage["updated_at"],
                "route_count": len(usage["routes"]),
                "total_calls": sum(usage["routes"].values()),
            }
            for usage, label in zip(usages, labels)
        ],
        "registry": {
            "endpoints": len(registry),
            "old_endpoints": len(old_entries),
        },
        "with_calls": with_calls,
        "zero_calls": zero_calls,
        "unknown_routes": unknown_entries,
        "declared_none_but_called": sorted(declared_none_but_called, key=lambda e: (-e["total"], e["key"])),
        "declared_used_but_silent": sorted(declared_used_but_silent, key=lambda e: e["key"]),
        "errors_and_slow": errors_and_slow,
    }


def format_counts(counts: list[int]) -> str:
    if len(counts) == 1:
        return str(counts[0])
    return " ".join(f"#{i + 1}={n}" for i, n in enumerate(counts))


def render_text(report: dict) -> str:
    out: list[str] = []
    files = report["files"]
    out.append("== Quantity file ==")
    if not files:
        out.append("  （Not using a file）")
    for index, info in enumerate(files, start=1):
        out.append(f"  [#{index}] {info['path']}")
        out.append(f"      since {info['since'] or '-'}   updated_at {info['updated_at'] or '-'}"
                   f"   Routing {info['route_count']} Line   Total calls {info['total_calls']}")
    registry = report["registry"]
    out.append("")
    out.append(f"Registration Form：{registry['endpoints']} One interface，Among them, the old address {registry['old_endpoints']} One")

    out.append("")
    out.append(f"== Also, call usage（{len(report['with_calls'])} One，Sort by total, from highest to lowest）==")
    if not report["with_calls"]:
        out.append("  （None）")
    for entry in report["with_calls"]:
        out.extend(_render_old_entry(entry, with_counts=True))

    out.append("")
    out.append(f"== Zero calls（{len(report['zero_calls'])} One）==")
    if not report["zero_calls"]:
        out.append("  （None）")
    for entry in report["zero_calls"]:
        out.extend(_render_old_entry(entry, with_counts=False))

    out.append("")
    out.append(f"== Routes that are present in the quantity but not in the register（{len(report['unknown_routes'])} One，Deleted, renamed, or outdated data）==")
    if not report["unknown_routes"]:
        out.append("  （None）")
    for entry in report["unknown_routes"]:
        out.append(f"  {entry['total']:>7}  {format_counts(entry['counts'])}  {entry['key']}")

    out.append("")
    out.append(f"== Registration by(none) However, it can be called（{len(report['declared_none_but_called'])} One：Incorrect registration，Or, manually adjusted during development）==")
    if not report["declared_none_but_called"]:
        out.append("  （None）")
    for entry in report["declared_none_but_called"]:
        out.append(f"  {entry['total']:>7}  {format_counts(entry['counts'])}  {entry['key']}  [{entry['owner']}]")

    out.append("")
    out.append(f"== The registration shows that the caller is present, but the usage files show zero calls（{len(report['declared_used_but_silent'])} One：The caller might be in a different environment，Or, they may no longer be in use）==")
    if not report["declared_used_but_silent"]:
        out.append("  （None）")
    for entry in report["declared_used_but_silent"]:
        out.append(f"  {entry['key']}  by({', '.join(entry['users'])})  [{entry['owner']}]")

    out.append("")
    out.append(f"== There are 5xx Or more than 1 API with a latency of one second（{len(report['errors_and_slow'])} One；Only count 2026-11-24 Things to remember）==")
    if not report["errors_and_slow"]:
        out.append("  （None）")
    for entry in report["errors_and_slow"]:
        out.append(f"  5xx {entry['5xx']:>5}  >1s {entry['slow']:>5}  4xx {entry['4xx']:>5}"
                   f"  Together {entry['requests']:>7}  {entry['key']}")
    return "\n".join(out) + "\n"


def _render_old_entry(entry: dict, *, with_counts: bool) -> list[str]:
    replacement = entry["replacement"]
    lines = []
    if with_counts:
        lines.append(f"  {entry['total']:>7}  {format_counts(entry['counts'])}  {entry['key']}")
    else:
        lines.append(f"  {entry['key']}")
    note = "" if replacement["registered"] else "（The new address is not listed on the registration form）"
    lines.append(f"           New address {replacement['key']}  Calling the new address Total {replacement['total']}"
                 f" ({format_counts(replacement['counts'])}){note}")
    lines.append(f"           Routing file {entry['router_file']}")
    return lines


# ---------------------------------------------------------------- Zero

def parse_iso(text: str) -> datetime | None:
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def reset_usage_file(path: Path, *, yes: bool, even_if_running: bool,
                     now: datetime | None = None, out=None) -> int:
    out = out or sys.stdout
    now = now or datetime.now(timezone.utc)
    if not path.is_file():
        print(f"Error：Unable to find the usage file {path}", file=sys.stderr)
        return 2
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"Error：Unable to read {path}：{error}", file=sys.stderr)
        return 2

    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    archive = path.with_name(f"{path.stem}.{stamp}{path.suffix}")
    routes = data.get("routes") or {}
    since = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    updated = parse_iso(data.get("updated_at", ""))
    age = (now - updated).total_seconds() if updated else None
    looks_running = age is not None and age < RUNNING_WINDOW_SECONDS

    print(f"Zero {path}", file=out)
    print(f"  Current：since {data.get('since', '-')}，updated_at {data.get('updated_at', '-')}，"
          f"Routing {len(routes)} Line，Total calls {sum(int(v) for v in routes.values())}", file=out)
    print(f"  Archive for:：{archive}", file=out)
    print(f"  New file：since {since}，routes Empty", file=out)
    print("  Prerequisites：rust_api It must have already been turned off——It operates every 60 Rewrite the entire file using the count in memory，"
          "If the "zero" state is reset, it will be overwritten.", file=out)

    if looks_running and not even_if_running:
        print(f"Decline：updated_at Only {int(age)} Just now，The application is likely still running."
              "First, stop the app, then reset it；It has indeed stopped adding --even-if-running。", file=sys.stderr)
        return 2
    if archive.exists():
        print(f"Decline：Archived file {archive} Already exists", file=sys.stderr)
        return 2
    if not yes:
        print("（Not added --yes，Nothing has been changed. Add it after verifying that it is correct --yes Actually executed.）", file=out)
        return 0

    shutil.copy2(path, archive)
    if archive.read_bytes() != path.read_bytes():
        print("Error：The archived content and the original file are inconsistent，No reset", file=sys.stderr)
        archive.unlink(missing_ok=True)
        return 2
    fresh = {"since": since, "updated_at": since, "routes": {}}
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(fresh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    print("Reset. Starts counting from zero after the application is launched.", file=out)
    return 0


# ---------------------------------------------------------------- Entrance

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Interface Usage Report：Take route-usage.json Match the interface registration form（Has anyone checked the old address yet?；Registered“Who is using it?”And reconciliation with actual usage）。",
        epilog="You must shut down the system before performing a zero-day patch rust_api，Please refer to the instructions at the beginning of the script.",
    )
    parser.add_argument("usage", nargs="*", type=Path,
                        help="Quantity file，Multiple；If they refuse, I'll find another way <Warehouse root>/data/**/diagnostics/route-usage.json")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT,
                        help="Warehouse root（Find data/ Using route files），The default is the repository where the script is located")
    parser.add_argument("--router-dir", type=Path, default=None,
                        help=f"Directory where the registration form is located，Default <Warehouse root>/{ROUTER_DIR_REL.as_posix()}")
    parser.add_argument("--reset", type=Path, metavar="FILE",
                        help="Save this usage file and reset it（Print only the plan，Add --yes Just executed）；The application must be stopped")
    parser.add_argument("--yes", action="store_true", help="--reset The plan is actually being implemented")
    parser.add_argument("--even-if-running", action="store_true",
                        help="--reset Time，Even if updated_at Very new and still ongoing（Use the following to confirm that the application has stopped:）")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = args.repo_root.resolve()

    if args.reset:
        return reset_usage_file(args.reset, yes=args.yes, even_if_running=args.even_if_running)
    if args.yes or args.even_if_running:
        print("Error：--yes、--even-if-running Only with --reset Let's use them together", file=sys.stderr)
        return 2

    router_dir = (args.router_dir or repo_root / ROUTER_DIR_REL)
    if not router_dir.is_dir():
        print(f"Error：Unable to find the directory for the registration form {router_dir}", file=sys.stderr)
        return 2
    registry = load_registry(router_dir, repo_root)
    if not registry:
        print(f"Error：{router_dir} No interface was successfully parsed，The format of the registration form may have changed", file=sys.stderr)
        return 2

    paths = args.usage or discover_usage_files(repo_root)
    usages, labels = [], []
    for path in paths:
        try:
            usages.append(load_usage(path))
        except (OSError, ValueError, AttributeError) as error:
            print(f"Error：Unable to read {path}：{error}", file=sys.stderr)
            return 2
        labels.append(label_for(path, repo_root))

    report = build_report(usages, labels, registry)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(render_text(report))
        if not paths:
            print(f"\nNote：{repo_root / 'data'} Not found diagnostics/{USAGE_FILE_NAME}，"
                  "You can directly specify the file path in the command.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
