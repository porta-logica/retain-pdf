"""Old address usage report（ops/development/route_usage_report.py）。

The registration forms and usage records all use fake data created in the temporary directory；Only the first one will read the actual routing file from the repository，
Protect"Parsed API and API inventory snapshot routes.txt One-to-one correspondence"——The format of the registration form has changed，
The report will be quietly and subtly reduced，This will initially be red.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve().parents[1] / "route_usage_report.py"
_spec = importlib.util.spec_from_file_location("route_usage_report", SCRIPT)
report_mod = importlib.util.module_from_spec(_spec)
sys.modules["route_usage_report"] = report_mod
_spec.loader.exec_module(report_mod)

ROUTER_SOURCE = '''\
//! Fake routing file.

use crate::app::AppState;

crate::endpoints! {
    state: AppState;
    /// Task Details
    GET "/api/v1/jobs/:job_id" => lifecycle::get_job, signed;
    /// Create task（// The comments in the documentation should not be considered as interfaces：GET "/api/v1/ghost" => x::y, signed;）
    POST "/api/v1/jobs" => lifecycle::create_job, signed [unlimited_body];
    /// Translation PDF
    GET "/api/v1/jobs/:job_id/pdf" => files::download_pdf, signed old "/api/v1/jobs/:job_id/files/output/*name";
    GET "/api/v1/jobs/:job_id/files/output/*name" => files::job_output_file, signed;
    /// Old OCR Create task
    POST "/api/v1/ocr/jobs" => ocr::create, closed [unlimited_body, other_flag]
        old "/api/v1/jobs";
    DELETE "/api/v1/jobs/:job_id/cache" => lifecycle::clear, admin
        old "/api/v1/jobs/:job_id/clear";
}
'''

SECOND_SOURCE = '''\
pub(super) mod worker {
    crate::endpoints! {
        state: AppState;
        GET "/api/v1/jobs/:job_id/events" => progress::events, signed old "/api/v1/jobs/:job_id/progress/events";
        GET "/api/v1/jobs/:job_id/progress/events" => progress::events, signed;
        GET "/api/v1/jobs/:job_id/live" => progress::live, signed old "/api/v1/jobs/:job_id/gone";
    }
}
'''


def make_repo(tmp_path: Path) -> Path:
    router = tmp_path / "backend" / "api" / "src" / "app" / "router"
    (router / "jobs").mkdir(parents=True)
    (router / "jobs" / "files.rs").write_text(ROUTER_SOURCE, encoding="utf-8")
    (router / "progress.rs").write_text(SECOND_SOURCE, encoding="utf-8")
    return tmp_path


def write_usage(path: Path, routes: dict[str, int], *, since="2026-10-10T00:00:00Z",
                updated_at="2026-10-12T00:00:00Z") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"since": since, "updated_at": updated_at, "routes": routes},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run_json(repo: Path, *usage: Path, capsys) -> dict:
    code = report_mod.main(["--repo-root", str(repo), "--json", *map(str, usage)])
    assert code == 0
    return json.loads(capsys.readouterr().out)


# ------------------------------------------------------------ Analysis

def test_the_real_router_sources_match_the_route_manifest() -> None:
    registry = report_mod.load_registry(REPO_ROOT / report_mod.ROUTER_DIR_REL, REPO_ROOT)
    parsed = {(e.method, e.path) for e in registry}
    manifest = set()
    for line in (REPO_ROOT / "backend/api/docs/routes.txt").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            method, path, *_ = line.split()
            manifest.add((method, path))
    assert parsed == manifest


def test_parses_flags_old_and_multiple_methods(tmp_path: Path) -> None:
    repo = make_repo(tmp_path)
    registry = report_mod.load_registry(repo / report_mod.ROUTER_DIR_REL, repo)
    by_key = {e.key: e for e in registry}

    assert by_key["GET /api/v1/jobs/:job_id"].replaced_by is None
    assert by_key["POST /api/v1/jobs"].flags == ["unlimited_body"]
    assert by_key["POST /api/v1/jobs"].access == "signed"

    old = by_key["GET /api/v1/jobs/:job_id/pdf"]
    assert old.replaced_by == "/api/v1/jobs/:job_id/files/output/*name"
    assert old.handler == "files::download_pdf"
    assert old.router_file == "backend/api/src/app/router/jobs/files.rs"

    # Multiple options,old Write the next line on the following line
    ocr = by_key["POST /api/v1/ocr/jobs"]
    assert ocr.flags == ["unlimited_body", "other_flag"]
    assert ocr.replaced_by == "/api/v1/jobs"
    assert by_key["DELETE /api/v1/jobs/:job_id/cache"].replaced_by == "/api/v1/jobs/:job_id/clear"

    # Record multiple methods along the same path；In the comments"Interface"Not included；Nested mod The tables in the file also need to be parsed
    assert "GET /api/v1/ghost" not in by_key
    assert "GET /api/v1/jobs/:job_id/events" in by_key
    assert len(registry) == 9


# ------------------------------------------------------------ Report Grouping

def test_report_groups_old_endpoints_by_usage(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    first = write_usage(tmp_path / "data" / "diagnostics" / "route-usage.json", {
        "GET /api/v1/jobs/:job_id/pdf": 3,
        "GET /api/v1/jobs/:job_id/files/output/*name": 10,
        "GET /api/v1/jobs/:job_id/events": 1,
        "POST /api/v1/jobs": 4,
    })
    second = write_usage(tmp_path / "data" / "multi-user" / "diagnostics" / "route-usage.json", {
        "GET /api/v1/jobs/:job_id/pdf": 5,
        "GET /api/v1/jobs/:job_id/events": 20,
    }, since="2026-10-11T00:00:00Z")

    report = run_json(repo, first, second, capsys=capsys)

    assert [f["since"] for f in report["files"]] == ["2026-10-10T00:00:00Z", "2026-10-11T00:00:00Z"]
    assert [f["route_count"] for f in report["files"]] == [4, 2]
    assert [f["total_calls"] for f in report["files"]] == [18, 25]
    assert report["registry"] == {"endpoints": 9, "old_endpoints": 5}

    with_calls = report["with_calls"]
    assert [e["key"] for e in with_calls] == [
        "GET /api/v1/jobs/:job_id/events",   # 21
        "GET /api/v1/jobs/:job_id/pdf",      # 8
    ]
    pdf = with_calls[1]
    assert pdf["counts"] == [3, 5]
    assert pdf["total"] == 8
    assert pdf["replacement"]["key"] == "GET /api/v1/jobs/:job_id/files/output/*name"
    assert pdf["replacement"]["counts"] == [10, 0]
    assert pdf["replacement"]["total"] == 10

    zero = [e["key"] for e in report["zero_calls"]]
    assert zero == [
        "DELETE /api/v1/jobs/:job_id/cache",
        "GET /api/v1/jobs/:job_id/live",
        "POST /api/v1/ocr/jobs",
    ]


def test_replacement_with_a_different_method_sums_the_methods_of_that_path(tmp_path: Path, capsys) -> None:
    """POST /ocr/jobs The new address is written as: /jobs，No method is written：Calculate the total based on the methods listed on this path."""
    repo = make_repo(tmp_path)
    usage = write_usage(tmp_path / "u.json", {
        "POST /api/v1/jobs": 6,
        "GET /api/v1/jobs": 0,
    })
    report = run_json(repo, usage, capsys=capsys)
    ocr = next(e for e in report["zero_calls"] if e["key"] == "POST /api/v1/ocr/jobs")
    assert ocr["replacement"]["key"] == "POST /api/v1/jobs"
    assert ocr["replacement"]["total"] == 6


def test_missing_replacement_is_flagged(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    usage = write_usage(tmp_path / "u.json", {})
    report = run_json(repo, usage, capsys=capsys)
    live = next(e for e in report["zero_calls"] if e["key"] == "GET /api/v1/jobs/:job_id/live")
    assert live["replacement"]["registered"] is False


def test_head_requests_count_toward_the_get_route(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    usage = write_usage(tmp_path / "u.json", {
        "GET /api/v1/jobs/:job_id/pdf": 2,
        "HEAD /api/v1/jobs/:job_id/pdf": 3,
    })
    report = run_json(repo, usage, capsys=capsys)
    assert report["with_calls"][0]["total"] == 5
    assert report["unknown_routes"] == []


def test_unknown_routes_are_listed_separately(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    first = write_usage(tmp_path / "a.json", {
        "GET /api/v1/removed": 7,
        "GET /api/v1/jobs/:job_id": 1,
        "PUT /api/v1/jobs/:job_id": 2,       # Address has been registered，The method is not registered：It also doesn't appear on the registration list
    })
    second = write_usage(tmp_path / "b.json", {"GET /api/v1/removed": 1, "GET /api/v1/other": 2})
    report = run_json(repo, first, second, capsys=capsys)

    unknown = {e["key"]: e for e in report["unknown_routes"]}
    assert set(unknown) == {"GET /api/v1/removed", "GET /api/v1/other", "PUT /api/v1/jobs/:job_id"}
    assert unknown["GET /api/v1/removed"]["counts"] == [7, 1]
    assert unknown["GET /api/v1/removed"]["total"] == 8
    # No grouping of addresses that were previously associated with the old address
    assert all(not e["key"].startswith("GET /api/v1/removed") for e in report["with_calls"])
    assert all(not e["key"].startswith("GET /api/v1/removed") for e in report["zero_calls"])


def test_route_stats_list_errors_and_slow_routes(tmp_path: Path, capsys) -> None:
    """2026-11-24 The number of "usage quantity" documents has increased route_stats；Previous files（This item is missing）It can still be read."""
    repo = make_repo(tmp_path)
    usage = tmp_path / "u.json"
    usage.write_text(json.dumps({
        "since": "2026-11-24T00:00:00Z",
        "updated_at": "2026-11-24T01:00:00Z",
        "routes": {"GET /api/v1/jobs/:job_id": 10, "HEAD /api/v1/jobs/:job_id": 2, "POST /api/v1/jobs": 3},
        "route_stats": {
            "GET /api/v1/jobs/:job_id": {"status": {"2xx": 8, "5xx": 2}, "latency_ms": {"le_50": 9, "gt_5000": 1},
                                          "latency_us_sum": 6000000},
            "HEAD /api/v1/jobs/:job_id": {"status": {"2xx": 2}, "latency_ms": {"le_5000": 1, "le_50": 1}},
            "POST /api/v1/jobs": {"status": {"2xx": 3}, "latency_ms": {"le_200": 3}},
        },
    }), encoding="utf-8")
    old = write_usage(tmp_path / "old.json", {"GET /api/v1/jobs/:job_id": 5})
    report = run_json(repo, usage, old, capsys=capsys)
    assert report["errors_and_slow"] == [
        {"key": "GET /api/v1/jobs/:job_id", "requests": 12, "4xx": 0, "5xx": 2, "slow": 2},
    ]
    assert report["files"][0]["total_calls"] == 15

    assert report_mod.main(["--repo-root", str(repo), str(usage)]) == 0
    text = capsys.readouterr().out
    assert "== There are 5xx Or more than 1 API with a latency of one second（1 One" in text


def test_text_output_has_chinese_sections(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    usage = write_usage(tmp_path / "u.json", {"GET /api/v1/jobs/:job_id/pdf": 3, "GET /api/v1/gone": 1})
    assert report_mod.main(["--repo-root", str(repo), str(usage)]) == 0
    text = capsys.readouterr().out
    for heading in ("== Quantity file ==", "== Also, call usage（1 One", "== Zero calls（4 One）==", "Routes that are not listed on the registration form（1 One"):
        assert heading in text
    assert "GET /api/v1/jobs/:job_id/pdf" in text
    assert "GET /api/v1/gone" in text


def test_usage_files_are_discovered_under_data(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    write_usage(tmp_path / "data" / "diagnostics" / "route-usage.json", {"GET /api/v1/jobs/:job_id/pdf": 1})
    write_usage(tmp_path / "data" / "multi-user" / "diagnostics" / "route-usage.json", {})
    # Archived files should not be considered usage files
    write_usage(tmp_path / "data" / "diagnostics" / "route-usage.20261001T000000Z.json", {"GET /x": 9})
    report = run_json(repo, capsys=capsys)
    assert [f["path"] for f in report["files"]] == [
        "data/diagnostics/route-usage.json",
        "data/multi-user/diagnostics/route-usage.json",
    ]


def test_broken_usage_file_is_an_error(tmp_path: Path, capsys) -> None:
    repo = make_repo(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert report_mod.main(["--repo-root", str(repo), str(bad)]) == 2
    assert "Unable to read" in capsys.readouterr().err


# ------------------------------------------------------------ Zero

NOW = datetime(2026, 10, 17, 12, 0, 0, tzinfo=timezone.utc)


def reset(path: Path, *, yes: bool, even_if_running: bool = False) -> int:
    return report_mod.reset_usage_file(path, yes=yes, even_if_running=even_if_running, now=NOW)


def test_reset_without_yes_changes_nothing(tmp_path: Path, capsys) -> None:
    path = write_usage(tmp_path / "diagnostics" / "route-usage.json", {"GET /a": 5})
    before = path.read_bytes()
    assert reset(path, yes=False) == 0
    out = capsys.readouterr().out
    assert "route-usage.20261017T120000Z.json" in out
    assert "Not added --yes" in out
    assert path.read_bytes() == before
    assert sorted(p.name for p in path.parent.iterdir()) == ["route-usage.json"]


def test_reset_with_yes_archives_and_writes_a_fresh_file(tmp_path: Path) -> None:
    path = write_usage(tmp_path / "diagnostics" / "route-usage.json", {"GET /a": 5, "POST /b": 2})
    original = path.read_bytes()

    assert reset(path, yes=True) == 0

    archive = path.parent / "route-usage.20261017T120000Z.json"
    assert archive.read_bytes() == original
    fresh = json.loads(path.read_text(encoding="utf-8"))
    assert fresh == {"since": "2026-10-17T12:00:00Z", "updated_at": "2026-10-17T12:00:00Z", "routes": {}}
    assert sorted(p.name for p in path.parent.iterdir()) == [
        "route-usage.20261017T120000Z.json", "route-usage.json",
    ]


def test_reset_refuses_a_file_that_was_just_updated(tmp_path: Path, capsys) -> None:
    """Every time the app is running 60 Rewrite the file once again：updated_at The fact that it's brand new indicates that it's still in operation，The "zero" will be overwritten."""
    path = write_usage(tmp_path / "route-usage.json", {"GET /a": 5}, updated_at="2026-10-17T11:59:30Z")
    before = path.read_bytes()

    assert reset(path, yes=True) == 2
    assert "It seems like it's still in progress" in capsys.readouterr().err
    assert path.read_bytes() == before
    assert [p.name for p in tmp_path.iterdir()] == ["route-usage.json"]

    assert reset(path, yes=True, even_if_running=True) == 0
    assert json.loads(path.read_text(encoding="utf-8"))["routes"] == {}


def test_reset_missing_file_and_existing_archive(tmp_path: Path, capsys) -> None:
    assert reset(tmp_path / "nope.json", yes=True) == 2
    path = write_usage(tmp_path / "route-usage.json", {"GET /a": 1})
    (tmp_path / "route-usage.20261017T120000Z.json").write_text("{}", encoding="utf-8")
    assert reset(path, yes=True) == 2
    assert json.loads(path.read_text(encoding="utf-8"))["routes"] == {"GET /a": 1}


def test_reset_via_command_line_needs_yes(tmp_path: Path, capsys) -> None:
    path = write_usage(tmp_path / "route-usage.json", {"GET /a": 1})
    assert report_mod.main(["--reset", str(path)]) == 0
    assert json.loads(path.read_text(encoding="utf-8"))["routes"] == {"GET /a": 1}
    assert report_mod.main(["--yes"]) == 2


# ------------------------------------------------------------ Who is using it?（by(…)、owner，2026-11-22）

OWNED_SOURCE = '''\
crate::endpoints! {
    state: AppState;
    owner: jobs;
    /// Task Details
    GET "/api/v1/jobs/:job_id" => lifecycle::get_job, signed by(web, cli);
    /// Upload
    POST "/api/v1/uploads" => uploads::upload, signed by(web) [unlimited_body] owner(ingest);
    /// The backend was added first
    POST "/api/v1/jobs/:job_id/ask" => lifecycle::ask, admin by(none) [large_body];
    /// Multi-user version
    POST "/api/v1/auth/login" => accounts::login, public by(multiuser) owner(accounts);
    GET "/api/v1/jobs/:job_id/old" => lifecycle::get_job, signed by(none)
        old "/api/v1/jobs/:job_id";
}
'''


def make_owned_repo(tmp_path: Path) -> Path:
    router = tmp_path / "backend" / "api" / "src" / "app" / "router"
    router.mkdir(parents=True)
    (router / "jobs.rs").write_text(OWNED_SOURCE, encoding="utf-8")
    return tmp_path


def test_parses_users_and_owner(tmp_path: Path) -> None:
    repo = make_owned_repo(tmp_path)
    by_key = {e.key: e for e in report_mod.load_registry(repo / report_mod.ROUTER_DIR_REL, repo)}
    assert len(by_key) == 5
    assert (by_key["GET /api/v1/jobs/:job_id"].users, by_key["GET /api/v1/jobs/:job_id"].owner) == (["web", "cli"], "jobs")
    upload = by_key["POST /api/v1/uploads"]
    assert (upload.users, upload.owner, upload.flags) == (["web"], "ingest", ["unlimited_body"])
    assert by_key["POST /api/v1/jobs/:job_id/ask"].flags == ["large_body"]
    assert by_key["GET /api/v1/jobs/:job_id/old"].replaced_by == "/api/v1/jobs/:job_id"


def test_declared_users_are_checked_against_calls(tmp_path: Path, capsys) -> None:
    repo = make_owned_repo(tmp_path)
    usage = write_usage(repo / "data" / "diagnostics" / "route-usage.json",
                        {"GET /api/v1/jobs/:job_id": 9, "POST /api/v1/jobs/:job_id/ask": 2})
    report = run_json(repo, usage, capsys=capsys)
    assert [e["key"] for e in report["declared_none_but_called"]] == ["POST /api/v1/jobs/:job_id/ask"]
    # However, there are no callers：Please only provide the names of genuine callers；none、multiuser Not included
    assert [e["key"] for e in report["declared_used_but_silent"]] == ["POST /api/v1/uploads"]
    code = report_mod.main(["--repo-root", str(repo), str(usage)])
    assert code == 0
    text = capsys.readouterr().out
    assert "Registration by(none) However, it can be called（1 One" in text and "POST /api/v1/uploads  by(web)  [ingest]" in text
