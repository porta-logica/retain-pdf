#!/usr/bin/env python3
"""Using old books from my personal collectionHTML "Page Layout" - Complete once（2026-11-28 User-defined：Automatically fill in when opened + Batch command）。

Reading page HTML Layout design for the page scanning engine（``GET /api/v1/jobs/{id}/reader/layout``）。2026-11-28 The previous printed layout has not been removed；
The fix involves re-rendering the engine from scratch，No need to adjust the model, no cost，Translation PDF Switch to the current engine configuration.

This script only uses the backend API，One by one：Question list → Automatic back-end scheduling adjustment registration（``backfill_queued``）Or, request a correction（``generate``）
→ Now I'll start another one once this one is finished.Typst The list will automatically skip the item（Switching engines will change the translation PDF Clearly different），Add ``--include-typst`` Just finished.

    python3 ops/development/backfill_reader_layout.py                    # This development stack（127.0.0.1:41000）
    python3 ops/development/backfill_reader_layout.py --limit 3          # First, fill in the blanks 3 Let's take a look
    python3 ops/development/backfill_reader_layout.py --include-typst    # Typst Also, replace the engine

API key From the environment variables ``RETAINPDF_API_KEY`` Read，Not using the default development stack ``dev-local-key``；Do not print key。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

WAIT_REASONS = {"backfill_queued", "job_active"}


class Api:
    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def call(self, method: str, url: str, body: dict | None = None) -> dict:
        if not url.startswith("http"):
            url = self.base_url + url
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("X-API-Key", self.api_key)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8")).get("data") or {}


def jobs_with_pdf(api: Api) -> list[dict]:
    jobs: list[dict] = []
    offset = 0
    while True:
        page = api.call("GET", f"/api/v1/jobs?limit=100&offset={offset}")
        jobs.extend(item for item in page.get("items") or [] if item.get("output_pdf_ready"))
        if not page.get("has_more"):
            return jobs
        offset += 100


def layout(api: Api, job_id: str) -> dict:
    return api.call("GET", f"/api/v1/jobs/{job_id}/reader/layout")


def wait_for(api: Api, job_id: str, timeout: float, poll: float) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        view = layout(api, job_id)
        if view.get("available") or view.get("reason") not in WAIT_REASONS:
            return view
        if time.monotonic() > deadline:
            return {**view, "reason": "timeout"}
        time.sleep(poll)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--base-url", default=os.environ.get("RETAINPDF_API_URL", "http://127.0.0.1:41000"))
    parser.add_argument("--include-typst", action="store_true", help="Typst Also, the order of the entries should be re-arranged by the engine")
    parser.add_argument("--limit", type=int, default=0, help="Please add a few more copies if possible（0 = All）")
    parser.add_argument("--timeout", type=float, default=1800, help="Wait for at most a few seconds")
    parser.add_argument("--poll", type=float, default=5, help="Ask once every few seconds")
    args = parser.parse_args()
    api = Api(args.base_url, os.environ.get("RETAINPDF_API_KEY", "dev-local-key"))

    try:
        jobs = jobs_with_pdf(api)
    except urllib.error.URLError as error:
        print(f"Unable to connect to the backend {args.base_url}：{error}", file=sys.stderr)
        return 2
    print(f"There is a translation PDF The task {len(jobs)} One")
    tally: dict[str, int] = {}
    started = 0
    for job in jobs:
        job_id = str(job["job_id"])
        name = str(job.get("display_name") or job.get("source_file_name") or "")
        try:
            view = layout(api, job_id)
            reason = "available" if view.get("available") else str(view.get("reason") or "")
            if reason == "available":
                tally["Available"] = tally.get("Available", 0) + 1
                continue
            if args.limit and started >= args.limit:
                tally["It's not my turn（--limit）"] = tally.get("It's not my turn（--limit）", 0) + 1
                continue
            generate = view.get("generate")
            if reason in WAIT_REASONS:
                pass  # The backend has already registered the backup schedule（Or, this one is running），Wait for it
            elif generate and (reason == "not_kept" or (reason == "not_engine_route" and args.include_typst)):
                api.call(generate["method"], generate["url"], generate["body"])
            else:
                key = f"Skip：{reason}"
                tally[key] = tally.get(key, 0) + 1
                print(f"  Skip {job_id} {name}（{reason}）")
                continue
            started += 1
            print(f"  Supplement {job_id} {name} …", flush=True)
            done = wait_for(api, job_id, args.timeout, args.poll)
            result = "Repair" if done.get("available") else f"Not completed：{done.get('reason')}"
            tally[result] = tally.get(result, 0) + 1
            print(f"    {result}", flush=True)
        except urllib.error.HTTPError as error:
            key = f"Error：HTTP {error.code}"
            tally[key] = tally.get(key, 0) + 1
            print(f"  {job_id} {name}：HTTP {error.code} {error.read()[:300]!r}")
    print("Results：" + "，".join(f"{key} {count}" for key, count in sorted(tally.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
