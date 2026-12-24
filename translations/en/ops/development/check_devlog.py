#!/usr/bin/env python3
"""Check docs/ops/devlog/*.csv The format，Rules can be found here docs/ops/devlog/README.md。

    python3 ops/development/check_devlog.py          # Column, Date, Value,doc Path
    python3 ops/development/check_devlog.py --git    # Additionally, verify the submission number locally git You can find it inside

CI It is a shallow clone，Old submission not found，Therefore --git Run only locally.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEVLOG_DIR = REPO_ROOT / "docs" / "ops" / "devlog"
DOCS_ROOT = REPO_ROOT / "docs"

COLUMNS = [
    "date",
    "branch",
    "commits",
    "area",
    "type",
    "summary",
    "reason",
    "validation",
    "status",
    "follow_up",
    "doc",
]
REQUIRED = ["date", "branch", "area", "type", "summary", "reason", "validation", "status"]
AREAS = {"api", "jobs", "db", "pipeline", "ai", "cli", "contracts", "frontend", "ops", "docs", "security"}
TYPES = {"feat", "fix", "refactor", "test", "docs", "chore", "perf"}
STATUSES = {"in_progress", "merged", "pushed", "abandoned"}
# Join in main The row，doc The files referenced in the document must already be in the repository.
LANDED = {"merged", "pushed"}

FILE_NAME = re.compile(r"^(\d{4}-\d{2})\.csv$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")


def split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(";") if item.strip()]


def check_file(path: Path, docs_root: Path = DOCS_ROOT) -> tuple[list[str], list[str]]:
    """Return (Error, The commit numbers that appear in this file)。"""
    errors: list[str] = []
    commits: list[str] = []
    name = path.name
    month_match = FILE_NAME.match(name)
    if not month_match:
        return [f"{name}: The filename should be YYYY-MM.csv"], commits
    month = month_match.group(1)

    raw = path.read_text(encoding="utf-8")
    if "\r" in raw:
        errors.append(f"{name}: Use the line break function LF")
    rows = list(csv.reader(raw.splitlines()))
    if not rows or rows[0] != COLUMNS:
        return errors + [f"{name}: No. 1 1 The column headings must be {','.join(COLUMNS)}"], commits

    previous_date = ""
    for line_no, row in enumerate(rows[1:], start=2):
        where = f"{name}:{line_no}"
        if len(row) != len(COLUMNS):
            errors.append(f"{where}: There are {len(row)} List，It should be {len(COLUMNS)} List")
            continue
        record = dict(zip(COLUMNS, (cell.strip() for cell in row)))

        for column in REQUIRED:
            if not record[column]:
                errors.append(f"{where}: {column} Cannot be empty")

        date = record["date"]
        if date:
            if not DATE.match(date):
                errors.append(f"{where}: date To write YYYY-MM-DD，Now is the time {date!r}")
            elif not date.startswith(month):
                errors.append(f"{where}: date {date} Not applicable {month}，The wrong file was uploaded")
            elif date < previous_date:
                errors.append(f"{where}: date {date} Compare with the previous line {previous_date} Morning，Sort by date")
            else:
                previous_date = date

        for area in split_list(record["area"]):
            if area not in AREAS:
                errors.append(f"{where}: area {area!r} I don't know，Optional {' '.join(sorted(AREAS))}")
        if record["type"] and record["type"] not in TYPES:
            errors.append(f"{where}: type {record['type']!r} I don't know，Optional {' '.join(sorted(TYPES))}")
        status = record["status"]
        if status and status not in STATUSES:
            errors.append(f"{where}: status {status!r} I don't know，Optional {' '.join(sorted(STATUSES))}")

        for commit in split_list(record["commits"]):
            if COMMIT.match(commit):
                commits.append(commit)
            else:
                errors.append(f"{where}: commits in {commit!r} Unlike a commit number（7–40 Lowercase hexadecimal representation）")

        doc = record["doc"]
        if doc and status in LANDED:
            for item in split_list(doc):
                if not (docs_root / item).is_file():
                    errors.append(f"{where}: doc {item} In docs/ Not found")
    return errors, commits


def missing_commits(commits: list[str], repo_root: Path = REPO_ROOT) -> list[str]:
    missing = []
    for commit in commits:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "cat-file", "-e", f"{commit}^{{commit}}"],
            capture_output=True,
        )
        if result.returncode != 0:
            missing.append(commit)
    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--git", action="store_true", help="Verify the submission number locally git You can find it inside")
    args = parser.parse_args(argv)

    files = sorted(DEVLOG_DIR.glob("*.csv"))
    errors: list[str] = []
    commits: list[str] = []
    for path in files:
        file_errors, file_commits = check_file(path)
        errors += file_errors
        commits += file_commits
    if args.git:
        errors += [f"Submit {commit} Locally git Nothing found" for commit in missing_commits(commits)]

    if errors:
        print("The development log format is incorrect（Rules can be found here docs/ops/devlog/README.md）：", file=sys.stderr)
        for error in errors:
            print(f"  {error}", file=sys.stderr)
        return 1
    print(f"Development Log：{len(files)} one file，Correct format")
    return 0


if __name__ == "__main__":
    sys.exit(main())
