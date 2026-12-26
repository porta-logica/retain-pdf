#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import re
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = REPO_ROOT / "src"

# 2026-07 workspace Split：The following modules have been moved to crates/*，The internal relative structure remains unchanged.
# This script uses the old "src/<module>/..." Literal interpretation as a logical path：abs_src() Responsible for mapping to
# New Home，rel() Responsible for reverse mapping back to the logical path——Check logic and allowlist None of them need to be changed.
_CRATE_OF_MODULE = {
    "job_runner": "../packages/retainpdf-runner",
    "db": "../../database/retainpdf-db",
    "job_events": "../packages/retainpdf-data",
    "worker_command": "../packages/retainpdf-data",
    "ocr_provider": "../packages/retainpdf-data",
    "models": "../packages/retainpdf-core",
    "storage_paths": "../packages/retainpdf-core",
    "config": "../packages/retainpdf-core",
    "job_failure": "../packages/retainpdf-core",
    "job_failure_structured": "../packages/retainpdf-core",
    "job_failure_support": "../packages/retainpdf-core",
    # 2026-10-16 挪进 API Common base for packages in various fields.
    "error": "../packages/retainpdf-api-base",
    "job_loading": "../packages/retainpdf-api-base",
}

# Failure categories can arise from two sources：Python Assembly line structured_errors.py（worker Strike
# `structured failure json:`，Rust If parsing is successful, directly return，None of the local test branches are running）
# And Rust of job_failure.rs（Structured JSON Only protect against loss when it occurs）。 Restore the directory by following the original instructions
# The latter one，Therefore, the former 7 The values are all in the "unidentified failure type" category，"The retry will start from the beginning"——
# A lie：The "Restore" button is completely ignored by the categorization system，Only render the necessary components. This door lock attaches both lists together.
FAILURE_CATALOGUE_LABEL = "src/job_failure_catalogue.rs"
FAILURE_CATALOGUE_PATH = (
    REPO_ROOT.parent / "packages" / "retainpdf-core" / "src" / "job_failure_catalogue.rs"
)
PYTHON_STRUCTURED_ERRORS = (
    REPO_ROOT.parent / "pipeline" / "retainpdf_pipeline" / "foundation" / "shared" / "structured_errors.py"
)
PYTHON_FAILURE_CODE_PATTERN = re.compile(r'^\s*error_type = "([a-z0-9_]+)"', re.MULTILINE)
CATALOGUE_KEY_PATTERN = re.compile(r'^\s*\("([a-z0-9_]+)", FailureRecovery \{', re.MULTILINE)

ALL_SRC_ROOTS = (
    SRC_ROOT,
    REPO_ROOT.parent.parent / "database" / "retainpdf-db" / "src",
    REPO_ROOT.parent / "packages" / "retainpdf-core" / "src",
    REPO_ROOT.parent / "packages" / "retainpdf-data" / "src",
    REPO_ROOT.parent / "packages" / "retainpdf-runner" / "src",
    REPO_ROOT.parent / "packages" / "retainpdf-api-base" / "src",
)


# Task breakdown, and library preparation（2026-10-16）：The rules for both of these areas should always be written in a logical path format `src/services/<Domain>/...`，
# The actual location is recorded here. The value is: None Indicates that it is still rust_api of services/<Domain>/ Down；When modifying the independent package, only this one change should be made，For example
#     "jobs": lambda: extracted_domain_root("jobs") / "src",
# After the renovation, the building's facade looks like this: mod.rs Become lib.rs，abs_src() And rel() Scan files using the index scan_logical()，
# Don't do it directly scan_rs_files(SRC_ROOT / ...)，Otherwise, the area that has been cleared will not be cleaned properly，The rules will silently do nothing.
# Tasks, Library 2026-10-17 They were moved separately to retainpdf-jobs、retainpdf-library。
DOMAIN_MOUNTS: dict = {
    "jobs": lambda: extracted_domain_root("jobs") / "src",
    "library": lambda: extracted_domain_root("library") / "src",
}


def mounted_domain_root(domain: str) -> Path:
    target = DOMAIN_MOUNTS[domain]
    return SRC_ROOT / "services" / domain if target is None else target()


def _mounted_facade(domain: str) -> str:
    return "mod.rs" if DOMAIN_MOUNTS[domain] is None else "lib.rs"


def abs_src(rel_path: Path) -> Path:
    parts = rel_path.parts
    if len(parts) >= 3 and parts[:2] == ("src", "services") and parts[2] in DOMAIN_MOUNTS:
        rest = Path(*parts[3:]) if len(parts) > 3 else Path()
        if rest == Path("mod.rs"):
            rest = Path(_mounted_facade(parts[2]))
        return mounted_domain_root(parts[2]) / rest
    key = parts[1].removesuffix(".rs") if len(parts) > 1 else ""
    crate = _CRATE_OF_MODULE.get(key)
    return (REPO_ROOT / crate / rel_path) if crate else (REPO_ROOT / rel_path)


def _mounted_elsewhere() -> list[Path]:
    """DOMAIN_MOUNTS I have already moved it to the inside rust_api The actual directory for the relevant field."""
    return [
        mounted_domain_root(domain)
        for domain in sorted(DOMAIN_MOUNTS)
        if not mounted_domain_root(domain).resolve().is_relative_to(SRC_ROOT.resolve())
    ]


def scan_logical(logical_root: Path) -> list[Path]:
    """All under logical paths .rs File，Including registration DOMAIN_MOUNTS It has already been moved to another area."""
    root = abs_src(logical_root)
    paths = set(scan_rs_files(root)) if root.is_dir() else set()
    for domain in sorted(DOMAIN_MOUNTS):
        mounted = mounted_domain_root(domain)
        if (Path("src/services") / domain).is_relative_to(logical_root) and not mounted.resolve().is_relative_to(
            root.resolve()
        ):
            paths.update(scan_rs_files(mounted))
    return sorted(paths)


def scan_all_rs_files() -> list:
    out = []
    for root in ALL_SRC_ROOTS:
        out.extend(scan_rs_files(root))
    for root in _mounted_elsewhere():
        out.extend(scan_rs_files(root))
    return out


# 2026-11-02 Clear：Previously registered 14 one file 13 a APPSTATE_GUARDED_DIRS Outside（This inspection doesn't seem to be effective at all），The remaining one
# （src/services/jobs/support.rs）I haven't been doing that anymore AppState It is permissible to shorten the list, but not to expand it，If an item expires, an error will occur（report_stale_allowlist）。
ALLOWED_APPSTATE_FILES: set[Path] = set()

# ADR-002 Phase 2：The shell can only be accessed during the task execution.job_runner Yes jobsd The land，
# The only two places where it can be cited are: InProcess The assembly point at the destination and the joint itself——One more
# File references，This means"The drop-off point does not affect the upper layer"This guarantee was quietly broken.
# （Pure OS The process tools have been moved to retainpdf-proc，Use crate::process::，It doesn't exceed the limits.）
JOB_RUNNER_IMPORT_ALLOWLIST = {
    Path("src/app/jobs.rs"),
    Path("src/services/jobs/runtime_gateway.rs"),
}

APPSTATE_GUARDED_DIRS = [
    Path("src/services"),
    Path("src/job_runner"),
    Path("src/ocr_provider"),
]

# 2026-11-02 Clear：The three registered documents are no longer cited crate::job_runner:: Done.
ROUTE_RUNNER_IMPORT_ALLOWLIST: set[Path] = set()

ROUTE_RAW_EXTRACTOR_ALLOWLIST = {
    Path("src/routes/common/extractors.rs"),
}

ROUTE_STATE_RESOURCE_ALLOWLIST = {
    Path("src/routes/common/ai.rs"),
    Path("src/routes/common/auth.rs"),
    Path("src/routes/common/credentials.rs"),
    Path("src/routes/common/fonts.rs"),
    Path("src/routes/common/runtime_assets.rs"),
    Path("src/routes/common/platform_settings.rs"),
    Path("src/routes/common/glossaries.rs"),
    Path("src/routes/common/job_data.rs"),
    Path("src/routes/common/quality.rs"),
    Path("src/routes/common/usage.rs"),
    Path("src/routes/common/health.rs"),
    Path("src/routes/common/jobs.rs"),
    Path("src/routes/common/library.rs"),
    Path("src/routes/common/providers.rs"),
    Path("src/routes/common/uploads.rs"),
}

ROUTE_SERVICE_IMPORT_ALLOWLIST = {
    # Questions on the reading page agent List,ACP Bridge（The logic is in providers of acp，2026-11-25）
    Path("src/routes/ai.rs"): (
        "crate::services::providers",
    ),
    Path("src/routes/model_requests.rs"): (
        "crate::services::providers",
    ),
    Path("src/routes/glossaries.rs"): (
        "crate::services::glossaries",
    ),
    Path("src/routes/sync.rs"): (
        "crate::services::platform",
    ),
    Path("src/routes/backups.rs"): (
        "crate::services::platform",
    ),
    Path("src/routes/health.rs"): (
        "crate::services::platform",
    ),
    # GET /metrics：Runtime count and /health Use the same one build_health_view。
    Path("src/routes/metrics.rs"): (
        "crate::services::platform",
    ),
    Path("src/routes/credentials.rs"): (
        "crate::services::providers",
    ),
    # Library thick routes migrate to library_api in PR2–PR5; allowlist is
    # ready so partial moves do not require revisiting this file each PR.
    Path("src/routes/library_data.rs"): (
        "crate::services::library",
    ),
    Path("src/routes/collections.rs"): (
        "crate::services::library",
    ),
    Path("src/routes/tags.rs"): (
        "crate::services::library",
    ),
    # Q&A records for questions asked on the reading page（Book bag ask_threads，2026-11-25）
    Path("src/routes/ask_threads.rs"): (
        "crate::services::library",
    ),
    # Main and secondary dialogue, and memory questions on the reading page（Book bag ask_conversations、ask_memories，2026-11-26）
    Path("src/routes/ask_conversations.rs"): (
        "crate::services::library",
    ),
    # Reading page notes（2026-11-29，Book catalog item number: 5c Step）
    Path("src/routes/notes.rs"): (
        "crate::services::library",
    ),
    # AI Control tree（2026-11-29）：The nodes are located in the library ai_control，Control the session in providers of acp::control
    Path("src/routes/ai_control.rs"): (
        "crate::services::library",
        "crate::services::providers",
    ),
    Path("src/routes/uploads.rs"): (
        "crate::services::ingest",
    ),
    Path("src/routes/common/uploads.rs"): (
        "crate::services::ingest::UploadApiDeps",
    ),
    Path("src/routes/common/glossaries.rs"): (
        "crate::services::glossaries::GlossaryApiDeps",
    ),
    Path("src/routes/common/sync.rs"): (
        "crate::services::platform::SyncApiDeps",
    ),
    Path("src/routes/common/backups.rs"): (
        "crate::services::platform::BackupApiDeps",
    ),
    Path("src/routes/common/health.rs"): (
        "crate::services::platform::HealthApiDeps",
    ),
    Path("src/routes/common/jobs.rs"): (
        "crate::app::{build_jobs_facade_from_state, AppState}",
        "crate::services::jobs::{JobDeletion, JobDownloads, JobQueries, JobsFacade}",
    ),
    Path("src/routes/common/library.rs"): (
        "crate::services::library::LibraryDeps",
    ),
    # Download-only routes only services::jobs Given FileDownload Form the response，How do I find a specific file? services::jobs of open Inside.
    Path("src/routes/download_response/files.rs"): (
        "crate::services::jobs::FileDownload",
    ),
    # /jobs/:id/files/<Group>/<File name>：The route only refers to groups，Translation of filenames in services::jobs。
    Path("src/routes/jobs/files.rs"): (
        "crate::services::jobs::FileGroup",
    ),
    Path("src/routes/providers.rs"): (
        "crate::services::providers",
    ),
    Path("src/routes/fonts.rs"): (
        "crate::services::platform",
    ),
    Path("src/routes/runtime_assets.rs"): (
        "crate::services::platform",
    ),
    Path("src/routes/common/providers.rs"): (
        "crate::services::providers::ProviderApiDeps",
    ),
    # ACP Bridge backend configuration（Questions on the reading page，2026-11-25）
    Path("src/routes/common/ai.rs"): (
        "crate::services::providers",
    ),
    Path("src/routes/common/fonts.rs"): (
        "crate::services::platform::FontApiDeps",
    ),
    Path("src/routes/common/runtime_assets.rs"): (
        "crate::services::platform::RuntimeAssetsApiDeps",
    ),
    # Report：Each of the quality reports and the models used for individual tasks have their own specific services.
    Path("src/routes/jobs/reports.rs"): (
        "crate::services::jobs",
    ),
    Path("src/routes/jobs/data.rs"): (
        "crate::services::jobs",
    ),
    Path("src/routes/common/job_data.rs"): (
        "crate::services::jobs::JobDataApiDeps",
    ),
    Path("src/routes/token_usage.rs"): (
        "crate::services::jobs",
    ),
    Path("src/routes/common/quality.rs"): (
        "crate::services::jobs::QualityApiDeps",
    ),
    Path("src/routes/common/usage.rs"): (
        "crate::services::jobs::UsageApiDeps",
    ),
    Path("src/routes/accounts.rs"): (
        "crate::services::accounts",
    ),
    Path("src/routes/admin_users.rs"): (
        "crate::services::accounts",
    ),
    Path("src/routes/admin_invites.rs"): (
        "crate::services::accounts",
    ),
    Path("src/routes/admin_platform.rs"): (
        "crate::services::accounts",
    ),
    Path("src/routes/common/platform_settings.rs"): (
        "crate::services::accounts::PlatformSettingsApiDeps",
    ),
    Path("src/routes/common/accounts.rs"): (
        "crate::services::accounts::AccountsService",
    ),
}

ROUTE_QUALIFIED_SERVICE_ACCESS_ALLOWLIST: set[Path] = set()

ARTIFACT_BOUNDARY_FILES = {
    Path("src/storage_paths.rs"),
    Path("src/routes/jobs/files.rs"),
}
# File package retainpdf-files List of products and packaging，Relative path to the package src/。
FILES_ARTIFACT_BOUNDARY_FILES = (
    Path("artifacts/mod.rs"),
    Path("artifacts/bundle.rs"),
    Path("artifacts/registry.rs"),
    Path("artifacts/response.rs"),
    Path("artifacts/presentation.rs"),
)

PROVIDER_RAW_INTERNAL_TOKENS = (
    "layoutParsingResults",
    "prunedResult",
    "block_label",
)
OCR_FLOW_ROOT = abs_src(Path("src/job_runner/ocr_flow"))
OCR_FLOW_ORCHESTRATOR_FILE = Path("src/job_runner/ocr_flow/mod.rs")
OCR_FLOW_ALLOWED_RAW_TOKEN_FILES = {
    Path("src/job_runner/ocr_flow/paddle_markdown.rs"),
}
DOWNLOADS_ROOT = Path("src/services/jobs/files/downloads")
STAGE_VIEW_CONSUMER_ROOTS = (
    Path("src/services/jobs/presentation"),
)
WORKER_COMMAND_FACADE = abs_src(Path("src/worker_command.rs"))

# These leaves need persistence only, even if they are split into submodules.
PERSIST_ONLY_RUNNER_MODULES = (
    Path("src/job_runner/ocr_flow/bundle_events"),
    Path("src/job_runner/render_flow_artifacts"),
    Path("src/job_runner/translation_flow_artifacts"),
)

def rel(path: Path) -> Path:
    resolved = path.resolve()
    for domain in sorted(DOMAIN_MOUNTS):
        root = mounted_domain_root(domain).resolve()
        if resolved.is_relative_to(root):
            rest = resolved.relative_to(root)
            if rest == Path(_mounted_facade(domain)):
                rest = Path("mod.rs")
            return Path("src/services") / domain / rest
    for root in ALL_SRC_ROOTS[1:]:
        if path.resolve().is_relative_to(root.resolve()):
            return Path("src") / path.resolve().relative_to(root.resolve())
    relative = path.relative_to(REPO_ROOT)
    parts = relative.parts
    if len(parts) > 2 and parts[0] == "crates":
        # crates/<name>/src/... → src/...（Logical path，With allowlist Align）
        return Path(*parts[2:])
    return relative


def scan_rs_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.rs")
        if path.is_file() and ".ipynb_checkpoints" not in path.parts
    )


def report_stale_allowlist(
    errors: list[str],
    name: str,
    entries,
    scanned: dict[Path, Path],
    still_needs,
    what: str,
) -> None:
    """If any of the items on the list have expired, please report it：This scan couldn't detect it（The file has been deleted/moved，Or, they may simply not be within the range of the sweep），Or, it may no longer be doing things that are subject to exemptions.

    Previously, there was only KNOWN_REQUEST_PAYLOAD_WRITERS Will notify about expired，The other list only shows increases, not decreases：2026-11-02 Detected ALLOWED_APPSTATE_FILES
    14 All the links are brokenROUTE_RUNNER_IMPORT_ALLOWLIST 3 All the expiration dates have passed.`scanned`：This scan covers {Logical path: Actual file}。
    """
    for rel_path in sorted(entries):
        path = scanned.get(rel_path)
        if path is None:
            errors.append(f"{rel_path}: listed in {name} but this check does not scan it (moved, deleted or out of scope); remove it")
        elif not still_needs(path):
            errors.append(f"{rel_path}: no longer {what}; remove it from {name}")


def check_appstate_boundaries(errors: list[str]) -> None:
    scanned: dict[Path, Path] = {}
    for guarded_dir in APPSTATE_GUARDED_DIRS:
        for path in scan_logical(guarded_dir):
            rel_path = rel(path)
            scanned[rel_path] = path
            if rel_path in ALLOWED_APPSTATE_FILES:
                continue
            text = rust_boundary_source(path)
            if "AppState" in text:
                errors.append(
                    f"{rel_path}: forbidden AppState usage outside route/app assembly or test whitelist"
                )
    report_stale_allowlist(
        errors, "ALLOWED_APPSTATE_FILES", ALLOWED_APPSTATE_FILES, scanned,
        lambda path: "AppState" in rust_boundary_source(path), "uses AppState",
    )


def check_route_runner_dependency(errors: list[str]) -> None:
    scanned: dict[Path, Path] = {}
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        scanned[rel_path] = path
        if rel_path in ROUTE_RUNNER_IMPORT_ALLOWLIST:
            continue
        text = path.read_text(encoding="utf-8")
        if "crate::job_runner::" in text:
            errors.append(f"{rel_path}: routes must not depend directly on crate::job_runner")
    report_stale_allowlist(
        errors, "ROUTE_RUNNER_IMPORT_ALLOWLIST", ROUTE_RUNNER_IMPORT_ALLOWLIST, scanned,
        lambda path: "crate::job_runner::" in path.read_text(encoding="utf-8"), "imports crate::job_runner::",
    )


def check_route_input_extractors(errors: list[str]) -> None:
    raw_extractors = ("Json", "Query", "Path", "Multipart")
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        if rel_path in ROUTE_RAW_EXTRACTOR_ALLOWLIST:
            continue
        text = route_source_without_tests(path)
        direct = set(
            re.findall(
                r"axum::extract::(?:rejection::)?(Json|Query|Path|Multipart)\b",
                text,
            )
        )
        # `use axum::extract::{Path, ..};` And embedded in `use axum::{extract::{Path, ..}, ..};` All of them are included
        # （Previously, the internal interface of the model executor was unintentionally exposed through nested syntax）。
        for import_body in re.findall(r"\bextract::\{(.*?)\}", text, re.DOTALL):
            for extractor in raw_extractors:
                if re.search(rf"\b{extractor}\b", import_body):
                    direct.add(extractor)
        if direct:
            names = ", ".join(sorted(direct))
            errors.append(
                f"{rel_path}: raw Axum input extractor(s) {names} bypass the JSON error contract; use ApiJson/ApiQuery/ApiPath/ApiMultipart"
            )


def check_multipart_field_buffering(errors: list[str]) -> None:
    """Keep multipart payload limits at the stream boundary, before allocation."""
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        if rel_path == Path("src/routes/common/extractors.rs"):
            continue
        text = route_source_without_tests(path)
        if re.search(r"\bfield\s*\.\s*(?:bytes|text)\s*\(", text):
            errors.append(
                f"{rel_path}: multipart fields must use the bounded helpers in routes/common/extractors.rs; direct field.bytes()/field.text() buffering is forbidden"
            )


def check_jobs_route_deps_dedup(errors: list[str]) -> None:
    # Classes that are read-only can only use read-only dependencies；A combination of reading and writing activities，Only the write operations listed（And their responses helper）
    # You can take the complete task package.
    narrow_modules = (
        Path("src/routes/jobs/files"),
        Path("src/routes/jobs/reports"),
        Path("src/routes/jobs/reader"),
        Path("src/routes/jobs/data"),
        Path("src/routes/download_response"),
    )
    mixed_modules = {
        # delete_job：Before demolition, the complete facade must be removed runner（cancel_before_delete）。
        Path("src/routes/jobs/lifecycle"): {"create_job", "create_ocr_job", "delete_job"},
        Path("src/routes/jobs/actions"): {
            "get_stage_actions",
            "stage_actions_response",
            "cancel_job",
            "cancel_ocr_job",
            "cancel_job_response",
            "resume_job",
            "resume_job_response",
            "retry_stage",
            "retry_stage_response",
            "resolve_ocr_ambiguity",
            "resolve_ocr_ambiguity_response",
            # Agree AI Tasks that have been submitted and exceeded the allocated budget are now being initiated（2026-12-02）：To launch the mission，Using the entire facade.
            "approve_job",
        },
        # The version that can be read while flipping through and the single-page reading version represent the running state，To have a complete facade.
        Path("src/routes/jobs/progress"): {
            "get_live_translation_layout",
            "get_live_translation_page",
        },
        Path("src/routes/jobs/translations"): {
            "replay_translation_item_route",
            "replay_translation_item_response",
            "revise_translation_item_route",
            "revise_translation_item_response",
        },
    }
    full_capabilities = r"build_jobs_route_deps|build_jobs_facade_from_state|jobs_facade|JobsFacade|JobsRouteDeps"
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        text = rust_boundary_source(path)
        if path.is_relative_to(SRC_ROOT / "routes" / "jobs") and re.search(r"\bfn\s+route_deps\s*\(", text):
            errors.append(
                f"{rel_path}: local jobs route_deps helper is forbidden; use build_jobs_route_deps"
            )
        if any(is_rust_module_path(rel_path, module) for module in narrow_modules):
            if re.search(rf"\b(?:{full_capabilities})\b", text):
                errors.append(f"{rel_path}: read/download routes must use narrow dependencies")
        elif commands := next((commands for module, commands in mixed_modules.items()
                               if is_rust_module_path(rel_path, module)), None):
            # Imports are shared with the explicit command handlers. Inspect
            # function bodies, including local helpers, rather than the file.
            aliases = re.findall(rf"\b(?:{full_capabilities})\s+as\s+(\w+)", text)
            forbidden = "|".join([full_capabilities, *aliases])
            for name, body in rust_function_bodies(text):
                if name not in commands and re.search(rf"\b(?:{forbidden})\b", body):
                    errors.append(f"{rel_path}:{name}: query handlers must use query-only dependencies")


def route_source_without_tests(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text.split("\n#[cfg(test)]", 1)[0]


def is_rust_module_path(path: Path, module: Path) -> bool:
    """Cover both foo.rs and foo/{mod,child,...}.rs after module splits."""
    return path == module.with_suffix(".rs") or path.is_relative_to(module)


RUST_LEXICAL_TOKEN = re.compile(r'''//|/\*|(?:br|cr|r)\#*"|(?:b|c)?"|b?'(?:\\(?:u\{[^}]*\}|x[0-9a-fA-F]{2}|.)|[^'\\\n])' ''', re.VERBOSE)


def rust_lexical_spans(text: str):
    """Yield (token, start, end) for each comment and literal, handling nested block comments."""
    cursor = 0
    while match := RUST_LEXICAL_TOKEN.search(text, cursor):
        start, end = match.span()
        value = match.group()
        if value == "//":
            end = text.find("\n", end)
            end = len(text) if end < 0 else end
        elif value == "/*":
            depth = 1
            while depth and end < len(text):
                next_token = re.search(r"/\*|\*/", text[end:])
                if next_token is None:
                    end = len(text)
                    break
                depth += 1 if next_token.group() == "/*" else -1
                end += next_token.end()
        elif value.endswith('"'):
            if "r" in value:
                closing = '"' + "#" * value.count("#")
                closing_at = text.find(closing, end)
                end = len(text) if closing_at < 0 else closing_at + len(closing)
            else:
                closing = re.search(r'(?s)(?:\\.|[^"\\])*"', text[end:])
                end = len(text) if closing is None else end + closing.end()
        yield value, start, end
        cursor = end


def rust_code_only(text: str) -> str:
    """Mask comments and literals, preserving offsets and nested block comments.

    These guards inspect Rust identifiers and braces, not strings or comments.
    Masking literals also keeps URLs and raw strings from confusing // or {}.
    """
    result = list(text)
    for _, start, end in rust_lexical_spans(text):
        result[start:end] = ["\n" if char == "\n" else " " for char in text[start:end]]
    return "".join(result)


def rust_string_literals(text: str) -> list[str]:
    """String literals of `text` outside comments (raw strings included, char literals not)."""
    return [text[start:end] for token, start, end in rust_lexical_spans(text) if token.endswith('"')]


def rust_boundary_source(path: Path) -> str:
    return rust_code_only(path.read_text(encoding="utf-8")).split("\n#[cfg(test)]", 1)[0]


def rust_function_bodies(code: str):
    """Read named function bodies from literal/comment-masked route source."""
    for match in re.finditer(r"\bfn\s+(\w+)\b[^;{]*\{", code):
        depth = 1
        end = match.end()
        while depth and end < len(code):
            depth += (code[end] == "{") - (code[end] == "}")
            end += 1
        yield match.group(1), code[match.end():end - 1]


def _touches_state_resources(text: str) -> bool:
    return bool(
        "state.db" in text
        or "state.config" in text
        or re.search(r"\bdeps\.[A-Za-z_][A-Za-z0-9_]*\.db\b", text)
    )


def check_route_state_resource_access(errors: list[str]) -> None:
    scanned: dict[Path, Path] = {}
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        scanned[rel_path] = path
        if rel_path in ROUTE_STATE_RESOURCE_ALLOWLIST:
            continue
        text = route_source_without_tests(path)
        if _touches_state_resources(text):
            errors.append(
                f"{rel_path}: routes must not access database/config resources directly; use route deps builders and application facades"
            )
    report_stale_allowlist(
        errors, "ROUTE_STATE_RESOURCE_ALLOWLIST", ROUTE_STATE_RESOURCE_ALLOWLIST, scanned,
        lambda path: _touches_state_resources(route_source_without_tests(path)), "touches state.db / state.config",
    )


def check_route_service_imports(errors: list[str]) -> None:
    pattern = re.compile(r"^use crate::services::[^\n;]+", re.MULTILINE)
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        text = rust_boundary_source(path)
        imports = pattern.findall(text)
        allowed_prefixes = ROUTE_SERVICE_IMPORT_ALLOWLIST.get(rel_path, ())
        for item in imports:
            service_path = item.removeprefix("use ").strip()
            if any(
                service_path.startswith(prefix)
                and (prefix.endswith("::") or re.match(r"(?:$|::|\s)", service_path[len(prefix):]))
                for prefix in allowed_prefixes
            ):
                continue
            errors.append(
                f"{rel_path}: routes must not import internal services directly ({service_path})"
            )

        if rel_path in ROUTE_QUALIFIED_SERVICE_ACCESS_ALLOWLIST:
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            if "crate::services::" not in line or line.lstrip().startswith("use "):
                continue
            errors.append(
                f"{rel_path}:{line_number}: fully-qualified service access bypasses the route facade allowlist; import an approved application facade"
            )


def check_route_model_boundary(errors: list[str]) -> None:
    internal_model_tokens = (
        "JobSnapshot",
        "JobRuntimeState",
        "JobRecord",
        "ResolvedJobSpec",
        "JobArtifacts",
        "JobFailureInfo",
    )
    model_import_pattern = re.compile(r"^use crate::models::([^\n;]+)", re.MULTILINE)
    for path in scan_rs_files(SRC_ROOT / "routes"):
        rel_path = rel(path)
        text = route_source_without_tests(path)
        for line in re.findall(r"^use crate::models(?:::|::\{)[^\n;]+", text, re.MULTILINE):
            if not any(
                allowed in line
                for allowed in (
                    "crate::models::api",
                    "crate::models::domain",
                    "crate::models::request",
                )
            ):
                errors.append(
                    f"{rel_path}: routes must import models through models::api/domain/request facades ({line})"
                )
        for imported in model_import_pattern.findall(text):
            for token in internal_model_tokens:
                if re.search(rf"\b{re.escape(token)}\b", imported):
                    errors.append(
                        f"{rel_path}: routes must not import internal job model {token}; use API view DTOs or services facade"
                    )
        if "crate::storage_paths::resolve_" in text:
            errors.append(
                f"{rel_path}: routes must not choose storage path resolvers directly; use service download kinds/facades"
            )


def check_service_model_facade_boundaries(errors: list[str]) -> None:
    scoped_roots = (
        abs_src(Path("src/job_events")),
        abs_src(Path("src/job_events.rs")),
        abs_src(Path("src/db")),
        abs_src(Path("src/db.rs")),
        abs_src(Path("src/storage_paths")),
        abs_src(Path("src/storage_paths.rs")),
        abs_src(Path("src/worker_command")),
        abs_src(Path("src/worker_command.rs")),
        SRC_ROOT / "app" / "state.rs",
        abs_src(Path("src/ocr_provider")),
        abs_src(Path("src/job_runner")) / "mod.rs",
        abs_src(Path("src/job_runner")) / "lifecycle.rs",
        abs_src(Path("src/job_runner")) / "process_runner",
        abs_src(Path("src/job_runner")) / "process_runner.rs",
        abs_src(Path("src/job_runner")) / "stdout_parser",
        abs_src(Path("src/job_runner")) / "process_contract.rs",
        abs_src(Path("src/job_runner")) / "stage_contract.rs",
        abs_src(Path("src/job_runner")) / "runtime_state.rs",
        abs_src(Path("src/job_runner")) / "worker_process.rs",
        abs_src(Path("src/job_runner")) / "execution_queue.rs",
        abs_src(Path("src/job_runner")) / "translation_flow.rs",
        abs_src(Path("src/job_runner")) / "translation_flow_artifacts.rs",
        abs_src(Path("src/job_runner")) / "translation_flow_child.rs",
        abs_src(Path("src/job_runner")) / "translation_flow_executor.rs",
        abs_src(Path("src/job_runner")) / "translation_flow_stage.rs",
        abs_src(Path("src/job_runner")) / "translation_flow_support.rs",
        abs_src(Path("src/job_runner")) / "render_flow.rs",
        abs_src(Path("src/job_runner")) / "render_flow_artifacts.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "mod.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "bundle_download.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "bundle_download_retry.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "bundle_events.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "bundle_ready_wait.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "mineru.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "mineru_polling.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "mineru_retry.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "mineru_status_handlers.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "paddle.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "paddle_errors.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "provider_result.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "provider_transport.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "status.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "support.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "transport.rs",
        abs_src(Path("src/job_runner")) / "ocr_flow" / "workspace.rs",
        abs_src(Path("src/job_failure.rs")),
        abs_src(Path("src/job_failure_support.rs")),
        abs_src(Path("src/job_failure_structured.rs")),
        abs_src(Path("src/services/jobs/lifecycle/snapshot_factory.rs")),
        abs_src(Path("src/services/jobs/lifecycle/validation.rs")),
        abs_src(Path("src/services/jobs/lifecycle/launcher.rs")),
        abs_src(Path("src/services/jobs/files/downloads")),
        abs_src(Path("src/services/jobs/files/downloads.rs")),
        abs_src(Path("src/services/jobs/lifecycle/creation")),
        abs_src(Path("src/services/jobs/lifecycle/submission.rs")),
        abs_src(Path("src/services/jobs/presentation")),
        abs_src(Path("src/services/jobs/actions/cancel.rs")),
        abs_src(Path("src/services/jobs/translations")),
        abs_src(Path("src/services/jobs/reports")),
        abs_src(Path("src/services/jobs/facade.rs")),
        abs_src(Path("src/services/jobs/deps")),
        abs_src(Path("src/services/jobs/progress/live_translation_queries.rs")),
        abs_src(Path("src/services/jobs/reader/markdown.rs")),
                abs_src(Path("src/services/jobs/actions/cancel_submission.rs")),
        abs_src(Path("src/services/jobs/actions/rerun.rs")),
        abs_src(Path("src/services/jobs/actions/stage_retry.rs")),
        abs_src(Path("src/services/jobs/actions/stage_retry_overrides.rs")),
        abs_src(Path("src/services/jobs/actions/stage_retry_request.rs")),
        abs_src(Path("src/services/jobs/actions/stage_retry_view.rs")),
        abs_src(Path("src/services/jobs/progress/live_stage")),
        abs_src(Path("src/services/jobs/progress/live_stage.rs")),
        abs_src(Path("src/services/jobs/reader/reader_regions")),
        abs_src(Path("src/services/jobs/reader/reader_regions.rs")),
        abs_src(Path("src/services/jobs/query.rs")),
        abs_src(Path("src/services/jobs/lifecycle/queries.rs")),
        abs_src(Path("src/services/jobs/progress/queries.rs")),
        abs_src(Path("src/services/jobs/files/queries.rs")),
        abs_src(Path("src/services/jobs/reader/queries.rs")),
        abs_src(Path("src/services/jobs/actions/resume_plan.rs")),
        abs_src(Path("src/services/jobs/actions/stage_plan.rs")),
        abs_src(Path("src/services/jobs/progress/stage_view.rs")),
        abs_src(Path("src/services/jobs/summary_loaders")),
        abs_src(Path("src/services/jobs/summary_loaders.rs")),
        abs_src(Path("src/services/jobs/support.rs")),
        abs_src(Path("src/services/library")),
        abs_src(Path("src/services/library/api.rs")),
    )
    for root in scoped_roots:
        paths = [root] if root.is_file() else scan_rs_files(root)
        for path in paths:
            rel_path = rel(path)
            if path.name == "tests.rs":
                continue
            text = route_source_without_tests(path)
            # The tasks were broken down into packages, and then I wrote about them `retainpdf_core::models`，Please check both versions（2026-10-17）。
            for line in re.findall(r"^use (?:crate|retainpdf_core)::models(?:::|::\{)[^\n;]+", text, re.MULTILINE):
                if not any(
                    allowed in line
                    for allowed in (
                        "::models::api",
                        "::models::domain",
                        "::models::request",
                    )
                ):
                    errors.append(
                        f"{rel_path}: migrated service modules must import models through models::api/domain/request facades ({line})"
                    )


def check_jobs_dependency_boundaries(errors: list[str]) -> None:
    root = abs_src(Path("src/services/jobs/deps"))
    paths = scan_rs_files(root)
    narrow_modules = (
        abs_src(Path("src/services/jobs/query")),
        abs_src(Path("src/services/jobs/files/downloads")),
        abs_src(Path("src/services/jobs/lifecycle/queries")),
        abs_src(Path("src/services/jobs/progress/queries")),
        abs_src(Path("src/services/jobs/files/queries")),
        abs_src(Path("src/services/jobs/reader/queries")),
        abs_src(Path("src/services/jobs/reports/queries")),
        abs_src(Path("src/services/jobs/translations/queries")),
        # It turns out that query/、downloads/ Inside，Only the read-only parts, categorized and extracted.
        abs_src(Path("src/services/jobs/reports/failure")),
        abs_src(Path("src/services/jobs/actions/resume_plan")),
        abs_src(Path("src/services/jobs/reader/markdown")),
    )
    for module in narrow_modules:
        paths.extend(scan_rs_files(module))
        if module.with_suffix(".rs").is_file():
            paths.append(module.with_suffix(".rs"))
    for path in paths:
        text = rust_boundary_source(path)
        if re.search(r"\b(?:AppState|AppConfig|from_env)\b|\benv\s*::\s*var\s*\(", text):
            errors.append(f"{rel(path)}: jobs dependencies must be explicitly assembled from narrow capabilities")
        if (is_rust_module_path(path, root / "query") or any(
            is_rust_module_path(path, module) for module in narrow_modules
        )) and re.search(
            r"\b(?:JobsFacade|CommandJobsDeps|JobSubmitDeps|JobRuntime|RuntimeControl|JobLaunchDeps|JobRuntimeLauncher|UploadService)\b", text
        ):
            errors.append(f"{rel(path)}: query dependencies must not acquire submission or runtime control capabilities")
        if any(is_rust_module_path(path, module) for module in narrow_modules) and re.search(r"\b(?:ReplayDeps|QueryJobsDeps)\b", text):
            errors.append(f"{rel(path)}: read/download dependencies must not acquire replay capabilities")
    if (abs_src(Path("src/services/jobs/lifecycle/creation/context.rs"))).exists():
        errors.append("jobs/creation/context.rs: shared dependencies belong in jobs/deps")


def check_runtime_ownership(errors: list[str]) -> None:
    # Health check（Platform Package）Don't read the supervisor yourself：routes/common/health.rs When building dependencies, pass the "good state" information HealthApiDeps。
    allowed = {Path("src/app/server.rs"), Path("src/app/state.rs"),
               Path("src/routes/common/health.rs")}
    for path in scan_logical(Path("src")):
        relative = rel(path)
        text = route_source_without_tests(path)
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.DOTALL)
        if path.is_relative_to(SRC_ROOT / "runtime"):
            if re.search(r"\b(?:services|routes|AppState)\b", text):
                errors.append(f"{relative}: runtime must not depend on business services or HTTP assembly state")
        elif relative not in allowed and not path.is_relative_to(SRC_ROOT / "api_tests"):
            if re.search(r"\bjobsd_supervisor\b", text):
                errors.append(f"{relative}: supervisor access belongs to app assembly and explicit health consumers")
    for name in ("jobsd_supervisor",):
        if (SRC_ROOT / "services" / f"{name}.rs").exists():
            errors.append(f"services/{name}.rs: supervisor implementation belongs in runtime")


def check_upload_boundaries(errors: list[str]) -> None:
    """The upload module only returns information about itself UploadError、Do not read environment variables.

    It's located at the entrance retainpdf-ingest Inside：Beyond the facade, beyond reliance on tasks and routing, beyond AppState，The compiler has already been implemented；
    HTTP Incorrect conversions are written in the entry package lib.rs，`uploads/api.rs` This is the external access point for uploading，You can also use AppError。
    """
    crate_root = extracted_domain_root("ingest")
    upload_root = crate_root / "src" / "uploads"
    for path in scan_rs_files(upload_root):
        label = Path(EXTRACTED_DOMAINS["ingest"]) / path.relative_to(crate_root)
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.DOTALL)
        if path != upload_root / "api.rs" and re.search(r"\bAppError\b", text):
            errors.append(
                f"{label}: uploads must return UploadError; HTTP error mapping belongs outside the domain"
            )
        if re.search(r"\bfrom_env\s*\(|\benv\s*::\s*(?:var|var_os|vars|vars_os)\s*\(", text):
            errors.append(
                f"{label}: uploads must receive startup configuration explicitly, not read environment"
            )


def check_process_runtime_deps_usage(errors: list[str]) -> None:
    legacy_pattern = "ProcessRuntimeDeps::from_state("
    new_pattern = "ProcessRuntimeDeps::new("
    allowed_new_callers = {
        Path("src/app/jobs.rs"),
        Path("src/job_runner/process_runner.rs"),
    }
    for path in scan_all_rs_files():
        rel_path = rel(path)
        text = path.read_text(encoding="utf-8")
        if legacy_pattern in text:
            errors.append(
                f"{rel_path}: ProcessRuntimeDeps::from_state is reserved for job_runner internals; use build_process_runtime_deps or narrower deps builders"
            )
        if new_pattern in text and rel_path not in allowed_new_callers:
            errors.append(
                f"{rel_path}: ProcessRuntimeDeps::new must stay in app assembly or explicit tests; do not assemble runtime deps in random modules"
            )


def check_job_persist_deps_usage(errors: list[str]) -> None:
    allowed = {
        Path("src/job_runner/mod.rs"),
        Path("src/job_runner/runtime_deps.rs"),
        Path("src/job_runner/process_runner/execution.rs"),
        Path("src/job_runner/process_runner/io_support.rs"),
        Path("src/job_runner/process_runner/startup.rs"),
        Path("src/job_runner/process_runner/timeout_support.rs"),
    }
    for path in scan_all_rs_files():
        rel_path = rel(path)
        if path.stem == "tests" or path.stem.endswith("_tests"):
            continue
        text = rust_boundary_source(path)
        if any(is_rust_module_path(rel_path, module) for module in PERSIST_ONLY_RUNNER_MODULES):
            if re.search(
                r"\b(?:ProcessRuntimeDeps|AppState|AppConfig|JobRuntime|JobRuntimeLauncher|RuntimeControl|JobDriverRegistry|Semaphore)\b",
                text,
            ):
                errors.append(
                    f"{rel_path}: persistence-only runner leaves must use JobPersistDeps, not full runtime or execution capabilities"
                )
            continue
        if any(is_rust_module_path(rel_path, module.with_suffix("")) for module in allowed):
            continue
        if re.search(r"\bJobPersistDeps\b", text):
            errors.append(
                f"{rel_path}: JobPersistDeps is a leaf helper boundary; keep it out of unrelated modules"
            )


def check_shared_artifact_presentation(errors: list[str]) -> None:
    # Bookcase projector for the Book Library（book_projection）2026-10-22 Along with the bookshelf interface, it was also deleted，The rules "Tasks should not rely on it" were also removed.
    # Product display（What are the names of each item in the list, and what are the corresponding links?）In the package retainpdf-files of artifacts/presentation。
    files_root = extracted_domain_root("files")
    for path in scan_rs_files(files_root / "src"):
        if path.stem == "tests" or path.stem.endswith("_tests"):
            continue
        in_crate = path.relative_to(files_root / "src")
        relative = Path(EXTRACTED_DOMAINS["files"]) / "src" / in_crate
        text = rust_boundary_source(path)
        if is_rust_module_path(in_crate, Path("artifacts/presentation")):
            if re.search(
                r"\b(?:jobs|book_projection|library|AppState|AppConfig|JobSnapshot|Db|storage_paths|ocr_provider|fs|File|OpenOptions|Command|process|reqwest)\b",
                text,
            ):
                errors.append(
                    f"{relative}: shared artifact presentation must consume artifact view data, not business services or runtime/storage dependencies"
                )
            for token in PROVIDER_RAW_INTERNAL_TOKENS:
                if token in route_source_without_tests(path):
                    errors.append(f"{relative}: shared artifact presentation must not interpret provider raw token '{token}'")


def check_runtime_deps_module_boundary(errors: list[str]) -> None:
    for path in scan_rs_files(abs_src(Path("src/job_runner"))):
        rel_path = rel(path)
        if rel_path in {
            Path("src/job_runner/mod.rs"),
            Path("src/job_runner/runtime_deps.rs"),
        }:
            continue
        text = path.read_text(encoding="utf-8")
        if "struct ProcessRuntimeDeps" in text or "struct JobPersistDeps" in text:
            errors.append(
                f"{rel_path}: runtime deps structs must live in src/job_runner/runtime_deps.rs"
            )


def check_state_recovery_boundary(errors: list[str]) -> None:
    state_path = REPO_ROOT / "src/app/state.rs"
    text = state_path.read_text(encoding="utf-8")
    if "fn reconcile_stale_running_jobs(" in text:
        errors.append(
            "src/app/state.rs: stale running job recovery must stay in src/job_runner/startup_recovery.rs"
        )

    # The investigation revealed src/app/state_recovery.rs He passed away a long time ago（This half-hour has yielded absolutely no results）；Restore in job_runner of startup_recovery.rs。
    recovery_path = abs_src(Path("src/job_runner/startup_recovery.rs"))
    recovery_text = recovery_path.read_text(encoding="utf-8")
    if "fn reconcile_stale_running_jobs(" not in recovery_text:
        errors.append(
            "src/job_runner/startup_recovery.rs: expected reconcile_stale_running_jobs(...) helper is missing"
        )


def check_lifecycle_helper_boundaries(errors: list[str]) -> None:
    path = abs_src(Path("src/job_runner/lifecycle.rs"))
    text = path.read_text(encoding="utf-8")
    required_helpers = (
        "should_skip_job_execution",
        "persist_queued_job",
        "dispatch_workflow",
        "persist_failed_job",
        "clear_job_cancel_request",
    )
    for helper in required_helpers:
        if helper not in text:
            errors.append(
                f"src/job_runner/lifecycle.rs: expected lifecycle helper '{helper}' is missing"
            )


def check_provider_markdown_fallback(errors: list[str]) -> None:
    allowed = {
        Path("src/storage_paths.rs"),
        Path("src/job_runner/ocr_flow/markdown_bundle.rs"),
        Path("src/job_runner/ocr_flow/bundle_download.rs"),
    }
    for path in scan_all_rs_files():
        rel_path = rel(path)
        if rel_path in allowed:
            continue
        text = path.read_text(encoding="utf-8")
        if "provider_raw_dir" not in text:
            continue
        if '.join("full.md")' in text or '.join("images")' in text:
            errors.append(
                f"{rel_path}: published markdown artifacts must not be reconstructed from provider_raw_dir"
            )


def check_artifact_boundary_layer(errors: list[str]) -> None:
    files_root = extracted_domain_root("files")
    targets = [(rel_path, abs_src(rel_path)) for rel_path in sorted(ARTIFACT_BOUNDARY_FILES)]
    targets += [
        (Path(EXTRACTED_DOMAINS["files"]) / "src" / rel_path, files_root / "src" / rel_path)
        for rel_path in FILES_ARTIFACT_BOUNDARY_FILES
    ]
    for rel_path, path in targets:
        text = path.read_text(encoding="utf-8")
        # The package name is written on the package：retainpdf_data::ocr_provider。
        if re.search(r"\b(?:crate|retainpdf_data)::ocr_provider::", text):
            errors.append(
                f"{rel_path}: artifact/download boundary must not depend directly on ocr_provider"
            )
        for token in PROVIDER_RAW_INTERNAL_TOKENS:
            if token in text:
                errors.append(
                    f"{rel_path}: artifact/download boundary must not understand provider raw internal token '{token}'"
                )


def check_downloads_do_not_generate_artifacts(errors: list[str]) -> None:
    for path in scan_rs_files(abs_src(DOWNLOADS_ROOT)):
        rel_path = rel(path)
        text = path.read_text(encoding="utf-8")
        if "std::process::Command" in text or "Command::new(" in text:
            errors.append(
                f"{rel_path}: downloads layer must not spawn artifact generators; use services::files::derived_artifacts"
            )
        if "import fitz" in text or "qpdf" in text:
            errors.append(
                f"{rel_path}: downloads layer must not embed PDF generation scripts; use services::files::derived_artifacts"
            )

    downloads_facade = abs_src(Path("src/services/jobs/files/downloads.rs"))
    text = route_source_without_tests(downloads_facade)
    for token in (
        # `crate::storage_paths::`，The task package includes: `retainpdf_core::storage_paths::`。
        "storage_paths::",
        "load_supported_job",
        "resolve_source_pdf",
        "resolve_output_pdf",
    ):
        if token in text:
            errors.append(
                f"{rel(downloads_facade)}: downloads facade must stay thin; move concrete download behavior into services/jobs/files/downloads/* ({token})"
            )


def check_stage_view_projection_boundary(errors: list[str]) -> None:
    allowed = {
        Path("src/services/jobs/presentation/detail_projection.rs"),
        Path("src/services/jobs/presentation/listing.rs"),
    }
    forbidden_tokens = (
        "public_stage_for_raw_stage(",
        "build_progress_view(",
        "progress_current",
        "progress_total",
        "background_stages.iter()",
    )
    for root in STAGE_VIEW_CONSUMER_ROOTS:
        for path in scan_rs_files(abs_src(root)):
            rel_path = rel(path)
            text = route_source_without_tests(path)
            if "JobDetailView" not in text and "JobListItemView" not in text:
                continue
            if rel_path not in allowed:
                continue
            if "build_job_stage_view(" not in text:
                errors.append(
                    f"{rel_path}: stage/progress presentation must use services::jobs::progress::stage_view::build_job_stage_view"
                )
            for token in forbidden_tokens:
                if token in text:
                    errors.append(
                        f"{rel_path}: stage/progress fallback belongs in services::jobs::progress::stage_view, found '{token}'"
                    )


def check_job_readiness_boundary(errors: list[str]) -> None:
    scoped_roots = (
        abs_src(Path("src/services/jobs/presentation")),
    )
    for root in scoped_roots:
        for path in scan_rs_files(root):
            rel_path = rel(path)
            text = route_source_without_tests(path)
            if re.search(
                r"\breadiness\s*\([^;]*resolve_output_pdf\s*,\s*resolve_markdown_path",
                text,
                re.DOTALL,
            ):
                errors.append(
                    f"{rel_path}: presentation must use services::jobs::job_readiness instead of wiring storage resolvers"
                )


def check_translation_debug_boundary(errors: list[str]) -> None:
    debug_root = abs_src(Path("src/services/jobs/translations"))
    query_translation_debug = debug_root / "queries.rs"
    command_translation_debug = debug_root / "edits.rs"
    artifact_module = debug_root / "artifacts.rs"
    if not artifact_module.exists():
        errors.append(
            "src/services/jobs/translations/artifacts.rs: expected translation debug artifact reader boundary is missing"
        )
    if not command_translation_debug.exists():
        errors.append(
            "src/services/jobs/translations/edits.rs: expected translation debug command facade is missing"
        )

    projection_files = (
        debug_root / "index.rs",
        debug_root / "item.rs",
        abs_src(Path("src/services/jobs/reports/translation_reports.rs")),
    )
    for path in projection_files:
        rel_path = rel(path)
        text = route_source_without_tests(path)
        if "super::index::load_manifest_pages" in text:
            errors.append(
                f"{rel_path}: debug projection must read manifest pages through translations::artifacts, not translations::index"
            )
        if path.name in {"index.rs", "item.rs"} and "resolve_translation_manifest" in text:
            errors.append(
                f"{rel_path}: translation manifest path resolution belongs in translations/artifacts.rs"
            )
        if path.name == "index.rs" and "resolve_translation_debug_index" in text:
            errors.append(
                f"{rel_path}: translation debug index file resolution belongs in translations/artifacts.rs"
            )

    if query_translation_debug.exists():
        text = route_source_without_tests(query_translation_debug)
        for token in (
            "replay_translation_item",
            "TranslationReplayView",
            "Command::new(",
            "tokio::process::Command",
        ):
            if token in text:
                errors.append(
                    f"{rel(query_translation_debug)}: query facade must not execute replay actions ({token}); use translations/edits.rs"
                )


def check_reader_regions_boundary(errors: list[str]) -> None:
    reader_projection = abs_src(Path("src/services/jobs/reader/reader_regions.rs"))
    reader_artifacts = abs_src(Path("src/services/jobs/reader/reader_regions/artifacts.rs"))
    if not reader_artifacts.exists():
        errors.append(
            "src/services/jobs/reader/reader_regions/artifacts.rs: expected reader artifact reader boundary is missing"
        )
        return
    text = route_source_without_tests(reader_projection)
    for token in (
        "resolve_translation_manifest",
        "resolve_normalized_document",
        "std::fs::read_to_string",
        "serde_json::from_str",
    ):
        if token in text:
            errors.append(
                f"{rel(reader_projection)}: reader projection must not read/parse source artifacts directly ({token}); use reader_regions/artifacts.rs"
            )


def check_summary_loaders_boundary(errors: list[str]) -> None:
    summary_root = abs_src(Path("src/services/jobs/summary_loaders"))
    shared = summary_root / "shared.rs"
    if not shared.exists():
        errors.append(
            "src/services/jobs/summary_loaders/shared.rs: expected summary artifact reader boundary is missing"
        )
        return
    for name in ("glossary.rs", "invocation.rs"):
        path = summary_root / name
        text = route_source_without_tests(path)
        for token in ("resolve_translation_manifest", "resolve_data_path", "read_json_value("):
            if token in text:
                errors.append(
                    f"{rel(path)}: summary loaders must read shared summary artifacts through summary_loaders/shared.rs ({token})"
                )


# The task queue has two concurrent writers：driver（Implementation Phase）With users（Cancel）。`cas_persist_job_*`
# This is the correct original data for this warehouse——"Only write when I'm in the current state, or when I think I am". And
# `persist_runtime_job_with_resources` It covers the entire range without any conditions：driver Holding onto something from a few minutes ago
# Memory snapshot overwrites the entire row，Silently deletes the text that the user has just written canceled. This is a lost update，
# Symptoms are:"The "cancel" button did not work"，See PR #100–#103。
#
# The only legitimate exceptions are:"Create a new line"：Back then DB There isn't a line like this in this section，CAS There's nothing to defend，However, I would
# When retrying due to the remaining final state, the write operation is rejected, causing the retry to get stuck. An exception must be handled at the call point using the following code:
# Explicitly declare markers，Clearly explain the reason，Let it be review Can be seen from the picture.
UNCONDITIONAL_JOB_WRITE = "persist_runtime_job_with_resources("
UNCONDITIONAL_JOB_WRITE_MARKER = "ALLOW-UNCONDITIONAL-JOB-WRITE:"


def check_failure_catalogue_covers_python_codes(errors: list[str]) -> None:
    if not FAILURE_CATALOGUE_PATH.exists():
        errors.append(f"{FAILURE_CATALOGUE_LABEL}: The directory has been deleted，The "failed category" will include all兜底文案")
        return
    if not PYTHON_STRUCTURED_ERRORS.exists():
        errors.append(
            f"{FAILURE_CATALOGUE_LABEL}: Not found Python Sources of failure in the lateral direction"
            f"（{PYTHON_STRUCTURED_ERRORS.name}），Unable to verify the recovery directory coverage rate"
        )
        return

    catalogue_keys = set(
        CATALOGUE_KEY_PATTERN.findall(FAILURE_CATALOGUE_PATH.read_text(encoding="utf-8"))
    )
    if not catalogue_keys:
        errors.append(
            f"{FAILURE_CATALOGUE_LABEL}: No directory entry was successfully parsed——"
            f"CATALOGUE The writing style has changed, but this access card hasn't been updated，It can now withstand anything"
        )
        return

    python_codes = set(
        PYTHON_FAILURE_CODE_PATTERN.findall(PYTHON_STRUCTURED_ERRORS.read_text(encoding="utf-8"))
    )
    if not python_codes:
        errors.append(
            f"{FAILURE_CATALOGUE_LABEL}: From {PYTHON_STRUCTURED_ERRORS.name} Inside error_type "
            f"None of them have been deciphered——The way assignment is done has changed, but this access control system hasn't been updated"
        )
        return

    for code in sorted(python_codes - catalogue_keys):
        errors.append(
            f'{FAILURE_CATALOGUE_LABEL}: structured_errors.py It will emit "{code}"，However, it was not registered in the directory.'
            f"Users will see "Unknown failure type"，"The retry will start from the beginning"——However, this statement is usually false，"
            f"The "Restore" button does not filter by category CATALOGUE Riga, Latvia."
        )


def check_unconditional_job_writes(errors: list[str]) -> None:
    for path in scan_rs_files(abs_src(Path("src/job_runner"))):
        rel_path = rel(path)
        if path.name.endswith("_tests.rs"):
            continue
        text = route_source_without_tests(path)
        lines = text.split("\n")
        for index, line in enumerate(lines):
            if UNCONDITIONAL_JOB_WRITE not in line:
                continue
            if line.lstrip().startswith(("//", "///", "//!")):
                continue
            window = "\n".join(lines[max(0, index - 8) : index])
            if UNCONDITIONAL_JOB_WRITE_MARKER in window:
                continue
            errors.append(
                f"{rel_path}:{index + 1}: driver The following steps are required to complete the task: cas_persist_job_with_resources，"
                f"Otherwise, it will overwrite the user's cancellation running（lost update）。"
                f"If we are indeed establishing a new branch，Add comments above the call site `{UNCONDITIONAL_JOB_WRITE_MARKER} <Reasons>`"
            )


def check_ocr_flow_boundaries(errors: list[str]) -> None:
    for path in scan_rs_files(OCR_FLOW_ROOT):
        rel_path = rel(path)
        text = path.read_text(encoding="utf-8")

        if rel_path != OCR_FLOW_ORCHESTRATOR_FILE:
            if "build_normalize_ocr_command(" in text:
                errors.append(
                    f"{rel_path}: only src/job_runner/ocr_flow/mod.rs may assemble normalize stage command"
                )
            if "execute_process_job(" in text:
                errors.append(
                    f"{rel_path}: only src/job_runner/ocr_flow/mod.rs may hand OCR child flow back to process runner"
                )
            if "MineruClient::new(" in text or "PaddleClient::new(" in text:
                errors.append(
                    f"{rel_path}: only src/job_runner/ocr_flow/mod.rs may assemble provider clients for OCR flow dispatch"
                )

        if "crate::routes::" in text:
            errors.append(
                f"{rel_path}: ocr_flow must not depend on routes"
            )
        if "crate::services::jobs::presentation" in text:
            errors.append(
                f"{rel_path}: ocr_flow must not depend on jobs presentation layer"
            )
        if "crate::services::files::artifacts::" in text:
            errors.append(
                f"{rel_path}: ocr_flow must not depend directly on services::files::artifacts facade"
            )
        if "crate::job_runner::translation_flow" in text or "crate::job_runner::render_flow" in text:
            errors.append(
                f"{rel_path}: ocr_flow must not depend on translation/render runner flows"
            )

        for token in PROVIDER_RAW_INTERNAL_TOKENS:
            if token in text and rel_path not in OCR_FLOW_ALLOWED_RAW_TOKEN_FILES:
                errors.append(
                    f"{rel_path}: only dedicated provider artifact helpers may understand provider raw token '{token}'"
                )



def check_job_runner_boundary(errors: list[str]) -> None:
    # Scan only the shell itself src/：Son crate Of course, you are free to use it internally job_runner。
    for path in scan_logical(Path("src")):
        rel_path = rel(path)
        if rel_path in JOB_RUNNER_IMPORT_ALLOWLIST:
            continue
        if rel_path.parts[:2] == ("src", "api_tests"):
            continue
        text = path.read_text(encoding="utf-8")
        if "job_runner::" in text:
            errors.append(
                f"{rel_path}: shell code must reach the job runtime through "
                f"services/jobs/runtime_gateway.rs (ADR-002); use crate::process:: for "
                f"generic process utilities"
            )


def check_worker_command_boundary(errors: list[str]) -> None:
    text = route_source_without_tests(WORKER_COMMAND_FACADE)
    forbidden_facade_tokens = (
        "enum JobPathArg",
        "enum OcrArg",
        "const JOB_PATH_ARGS",
        "const OCR_ARGS",
        "fn push_job_path_args",
        "fn push_ocr_args",
        "write_normalize_stage_spec(",
        "write_translate_stage_spec(",
        "write_render_stage_spec(",
    )
    for token in forbidden_facade_tokens:
        if token in text:
            errors.append(
                f"src/worker_command.rs: worker command facade must not own OCR args or stage spec assembly ({token})"
            )

    required_modules = (
        abs_src(Path("src/worker_command/legacy_ocr.rs")),
        abs_src(Path("src/worker_command/stage_commands.rs")),
        abs_src(Path("src/worker_command/stage_specs.rs")),
    )
    for path in required_modules:
        if not path.exists():
            errors.append(f"{rel(path)}: expected worker command boundary module is missing")

    job_runner_forbidden_tokens = (
        "build_normalize_ocr_command",
        "build_translate_only_command",
        "build_render_only_command",
    )
    for path in scan_rs_files(abs_src(Path("src/job_runner"))):
        rel_path = rel(path)
        text = route_source_without_tests(path)
        for token in job_runner_forbidden_tokens:
            if token in text:
                errors.append(
                    f"{rel_path}: job_runner must request WorkerStageCommand instead of direct {token}"
                )

    snapshot_factory_path = abs_src(Path("src/services/jobs/lifecycle/snapshot_factory.rs"))
    snapshot_factory_text = route_source_without_tests(snapshot_factory_path)
    # `crate::worker_command`，The task package includes: `retainpdf_data::worker_command`。
    if re.search(r"\bworker_command::", snapshot_factory_text) or "build_ocr_command" in snapshot_factory_text:
        errors.append(
            "src/services/jobs/lifecycle/snapshot_factory.rs: snapshot creation must not build worker commands"
        )

    child_creation_path = abs_src(Path("src/job_runner/translation_flow_child.rs"))
    child_creation_text = route_source_without_tests(child_creation_path)
    if "build_ocr_command" in child_creation_text:
        errors.append(
            "src/job_runner/translation_flow_child.rs: OCR child creation must keep a placeholder command; execute_ocr_job builds provider command"
        )


def check_protocol_docs(errors: list[str]) -> None:
    path = REPO_ROOT / "API_SPEC.md"
    text = path.read_text(encoding="utf-8")
    forbidden_tokens = (
        "logs/events.jsonl",
        "- `mineru_upload`",
        "- `mineru_processing`",
    )
    for token in forbidden_tokens:
        if token in text:
            errors.append(
                f"API_SPEC.md: stale protocol token '{token}' must not appear in the external API spec"
            )


# services It should not form a closed loop：Became a ring，Changing any one of them will likely require changing several others as well——The origin of the idiom "牵一发而动全身".
# Categorize by module（Not by file path，If you need to modify a file, do so in the original location）。 When adding this rule, existing loops are affected in the following way: 2026-10-16 Disassembled
# （`refactor/api-cycles`），The list is empty，Any loops that appear in the future will directly trigger an error. The list only allows for deletion, not addition.
KNOWN_SERVICE_CYCLE_EDGES: set[tuple[str, str]] = set()


# services Categorize based on the unboxing plan 8 This field（AI 2026-11-03 Follow AI Let's delete both of them），Later, a domain will be split into a package（docs/ops/planning/api-reorg/
# 20261015-Modular Monolith Decomposition Planning.md No. 1 3 Segment）. Introducing a new module into a specific field，Do not create a separate top-level directory.
SERVICE_DOMAINS = {
    "accounts", "files", "glossaries", "ingest", "jobs", "library", "platform", "providers",
}

# Allowed dependencies between domains，(Who, Who to use?)。 According to the plan 3 Layered diagram of the festival，Can only go down；Add a clause that first checks whether it will
# Drag the lower layer up to the upper layer. Platform settings are associated with the account, and service provider connectivity needs to be adjusted，Therefore, the account is managed by the service provider（The plan drawing was drawn incorrectly）。
ALLOWED_DOMAIN_DEPENDENCIES = {
    ("accounts", "providers"),
    ("ingest", "accounts"),
    ("jobs", "accounts"),
    ("jobs", "files"),
    ("jobs", "glossaries"),
    ("jobs", "providers"),
    ("library", "files"),
    ("library", "jobs"),
    # Delete Q&A, delete books when clearing pi Saved conversation files（`remove_pi_sessions`，2026-11-26 S53）；Service providers are listed at the bottom，It will not form a cycle.
    ("library", "providers"),
}


# 已拆分为独立包的领域 → The directory where the package is located（backend/packages/<Table of Contents>，The package name is the same as the directory name）。
# The code in these areas is not services/ Down，services/mod.rs Inside `pub(crate) use <Package> as <Domain>;` Continuing from the previous section.
EXTRACTED_DOMAINS = {
    "accounts": "retainpdf-accounts",
    "files": "retainpdf-files",
    "glossaries": "retainpdf-glossaries",
    "ingest": "retainpdf-ingest",
    "jobs": "retainpdf-jobs",
    "library": "retainpdf-library",
    "platform": "retainpdf-platform",
    "providers": "retainpdf-providers",
}


def check_service_domains(errors: list[str]) -> None:
    services_root = SRC_ROOT / "services"
    for entry in sorted(services_root.iterdir()):
        name = entry.stem
        if entry.name == "mod.rs" or (entry.is_dir() and name in SERVICE_DOMAINS):
            continue
        errors.append(
            f"{rel(entry)}: services only holds the domains {sorted(SERVICE_DOMAINS)}; "
            "put new modules inside one of them"
        )


# In each field mod.rs It's the facade：All submodules are private，Things needed from outside the field are: mod.rs Inside `pub(crate) use` Come out.
# Once a submodule is made private,，The path could not be compiled after passing through the gateway；This rule prevents anyone from reverting submodules to a previous state pub。
def _check_private_submodules(path: Path, label: str, errors: list[str]) -> None:
    for match in re.finditer(r"(?m)^pub(?:\([^)]*\))?\s+mod\s+(\w+)\s*;", rust_boundary_source(path)):
        errors.append(
            f"{label}: submodule `{match.group(1)}` must stay private; export what other "
            "domains need from the facade instead"
        )


def extracted_domain_root(domain: str) -> Path:
    return REPO_ROOT.parent / "packages" / EXTRACTED_DOMAINS[domain]


def check_domain_facades(errors: list[str]) -> None:
    services_mod = SRC_ROOT / "services" / "mod.rs"
    services_mod_source = rust_boundary_source(services_mod) if services_mod.exists() else ""
    for domain in sorted(SERVICE_DOMAINS):
        if domain in EXTRACTED_DOMAINS:
            # Areas that are broken down into independent packages：The facade is that of the package lib.rs；services There's only one line left, so continue it，Do not leave any part of the directory incomplete.
            crate_dir = EXTRACTED_DOMAINS[domain]
            if (SRC_ROOT / "services" / domain).exists():
                errors.append(
                    f"src/services/{domain}: {domain} lives in the {crate_dir} crate now; "
                    "do not add code back under services/"
                )
            crate_name = crate_dir.replace("-", "_")
            if not re.search(rf"\buse\s+{crate_name}\s+as\s+{domain}\s*;", services_mod_source):
                errors.append(
                    f"src/services/mod.rs: re-export the {crate_dir} crate as services::{domain} "
                    f"(`pub(crate) use {crate_name} as {domain};`)"
                )
            lib = extracted_domain_root(domain) / "src" / "lib.rs"
            if not lib.exists():
                errors.append(f"{crate_dir}/src/lib.rs: missing domain facade")
            else:
                _check_private_submodules(lib, f"{crate_dir}/src/lib.rs", errors)
            continue
        path = SRC_ROOT / "services" / domain / "mod.rs"
        if not path.exists():
            errors.append(f"{rel(path)}: missing domain facade")
            continue
        _check_private_submodules(path, str(rel(path)), errors)


def check_domain_dependency_direction(errors: list[str]) -> None:
    edges = service_dependency_edges()
    for edge, path in sorted(edges.items()):
        if edge not in ALLOWED_DOMAIN_DEPENDENCIES:
            errors.append(
                f"{path}: services::{edge[0]} -> services::{edge[1]} is not an allowed domain "
                "dependency (ALLOWED_DOMAIN_DEPENDENCIES); depend downward only"
            )
    for edge in sorted(ALLOWED_DOMAIN_DEPENDENCIES - set(edges)):
        errors.append(
            f"ALLOWED_DOMAIN_DEPENDENCIES lists services::{edge[0]} -> services::{edge[1]}, which "
            "nothing uses any more; remove it"
        )


def _rust_use_paths(tree: str) -> list[str]:
    """Expand a use tree such as `a::{b, c::{d, e}}` into flat paths."""
    tree = tree.strip()
    brace = tree.find("{")
    if brace < 0:
        return [tree]
    prefix = tree[:brace].rstrip(":").strip()
    body = tree[brace + 1 : tree.rfind("}")]
    parts, current, depth = [], "", 0
    for char in body:
        depth += (char == "{") - (char == "}")
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    paths = []
    for part in parts:
        part = part.strip()
        if part:
            paths.extend(f"{prefix}::{sub}" if prefix else sub for sub in _rust_use_paths(part))
    return paths


def service_dependency_edges() -> dict[tuple[str, str], Path]:
    """(from, to) top-level services modules -> one file that creates the edge. Tests excluded."""
    edges: dict[tuple[str, str], Path] = {}
    for path in scan_logical(Path("src/services")):
        relative = rel(path).relative_to("src")
        if "tests" in relative.parts or path.name == "tests.rs" or path.name.endswith("_tests.rs"):
            continue
        module_path = list(relative.with_suffix("").parts)
        if module_path[-1] == "mod":
            module_path = module_path[:-1]
        if len(module_path) < 2:
            continue
        source = rust_boundary_source(path)
        candidates = []
        for match in re.finditer(r"\buse\s+([^;]+);", source):
            candidates.extend(_rust_use_paths(match.group(1)))
        candidates.extend(re.findall(r"(?<![:\w])crate::services::[A-Za-z_0-9:]+", source))
        for candidate in candidates:
            segments = [segment.strip() for segment in candidate.split("::") if segment.strip()]
            if segments and segments[0] == "pub":
                segments = segments[1:]
            if not segments:
                continue
            if segments[0] == "crate":
                absolute = segments[1:]
            elif segments[0] in ("super", "self"):
                absolute = list(module_path)
                while segments and segments[0] in ("super", "self"):
                    if segments[0] == "super":
                        absolute = absolute[:-1]
                    segments = segments[1:]
                absolute += segments
            else:
                continue
            if len(absolute) >= 2 and absolute[0] == "services" and absolute[1] != module_path[1]:
                edges.setdefault((module_path[1], absolute[1]), rel(path))
    edges.update({edge: path for edge, path in extracted_domain_dependency_edges().items() if edge not in edges})
    return edges


def extracted_domain_dependency_edges() -> dict[tuple[str, str], Path]:
    """When using the modules in a separate package for a different domain, the package name should be different（`retainpdf_providers::…`），Not `crate::services::…`。"""
    crate_domains = {crate.replace("-", "_"): domain for domain, crate in EXTRACTED_DOMAINS.items()}
    edges: dict[tuple[str, str], Path] = {}
    for domain in sorted(EXTRACTED_DOMAINS):
        root = extracted_domain_root(domain) / "src"
        for path in scan_rs_files(root):
            relative = path.relative_to(root)
            if "tests" in relative.parts or path.name == "tests.rs" or path.name.endswith("_tests.rs"):
                continue
            source = rust_boundary_source(path)
            for crate_name in re.findall(r"(?<![:\w])(retainpdf_\w+)", source):
                target = crate_domains.get(crate_name)
                if target and target != domain:
                    edges.setdefault((domain, target), Path(EXTRACTED_DOMAINS[domain]) / "src" / relative)
    return edges


def _strongly_connected(nodes: set[str], edges: set[tuple[str, str]]) -> list[set[str]]:
    graph: dict[str, list[str]] = {node: [] for node in nodes}
    for source, target in edges:
        graph[source].append(target)
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    groups: list[set[str]] = []

    def visit(node: str) -> None:
        index[node] = low[node] = len(index)
        stack.append(node)
        on_stack.add(node)
        for target in sorted(graph[node]):
            if target not in index:
                visit(target)
                low[node] = min(low[node], low[target])
            elif target in on_stack:
                low[node] = min(low[node], index[target])
        if low[node] == index[node]:
            group = set()
            while True:
                member = stack.pop()
                on_stack.discard(member)
                group.add(member)
                if member == node:
                    break
            if len(group) > 1:
                groups.append(group)

    for node in sorted(nodes):
        if node not in index:
            visit(node)
    return groups


def check_service_dependency_cycles(errors: list[str]) -> None:
    edges = service_dependency_edges()
    nodes = {module for edge in edges for module in edge}
    cycle_edges: set[tuple[str, str]] = set()
    for group in _strongly_connected(nodes, set(edges)):
        for edge in sorted(edge for edge in edges if edge[0] in group and edge[1] in group):
            cycle_edges.add(edge)
            if edge not in KNOWN_SERVICE_CYCLE_EDGES:
                errors.append(
                    f"{edges[edge]}: services::{edge[0]} -> services::{edge[1]} closes a dependency cycle "
                    f"among {sorted(group)}; depend in one direction only (move the shared piece down or "
                    "pass it in)"
                )
    for edge in sorted(KNOWN_SERVICE_CYCLE_EDGES - cycle_edges):
        errors.append(
            f"KNOWN_SERVICE_CYCLE_EDGES lists services::{edge[0]} -> services::{edge[1]}, which is no "
            "longer part of a cycle; remove it"
        )


# The path to the task output can only be accessed through the exit module：The task file is complete services/jobs/files/downloads of `open`，The file has been sent
# library/media.rs，The generation of派 products derived_artifacts，Product list and packaging artifacts（These two are in the package retainpdf-files Inside）。For other locations, specify the full path directly，Once the assembly line is disrupted, the output layout also suffers，
# Furthermore, everyone who reads the document needs to know where it is stored（"Pulling on one thread can set the whole body in motion"One of its sources is）。
ARTIFACT_PATH_RESOLVER = re.compile(
    r"\bresolve_(?:output_pdf|source_pdf|markdown_path|markdown_images_dir|normalized_document"
    r"|normalization_report|typst_source|typst_pdf|translation_manifest|translation_request_journal"
    r"|markdown_bundle_zip)\b"
)
# Another way to express a regular expression that I don't recognize：Task Root Directory（`resolve_job_root`）Then, specify the relative path to the generated file.
# 2026-10-19 In the metadata suggestions, the following specifies the standardized document location:，The inspection didn't stop it（Book repository interface auditing C9）。 Excluding the export module
# String literals should not contain the location of intermediate products；The list only includes names that are no longer present at this location，To prevent accidental injury.
ARTIFACT_LAYOUT_LITERAL = re.compile(r"ocr/normalized|\bdocument\.v1\.json\b")
ARTIFACT_PATH_OWNERS = (
    Path("src/services/jobs/files/downloads"),
    # Original text Markdown export，It turns out that downloads Inside，Moved to "Reading" by category.
    Path("src/services/jobs/reader/markdown.rs"),
    # The file（Original text, cover, original page）Its output.
    Path("src/services/library/media.rs"),
)
# File package retainpdf-files Only these two pieces can be put together，Relative path to the package src/；Download file names, avoid duplication, and do not use any facade names.
FILES_ARTIFACT_PATH_OWNERS = (
    Path("artifacts"),
    Path("derived_artifacts"),
)
# 2026-10-15 The current state of affairs：These files also directly specify the output path. Only deletion is permitted，Do not add；After deleting one, it still remained on the list
# Regarding the error（To prevent the list from becoming unnecessarily long）。2026-10-17 Clear：The output generated within the task package and the book package should all be routed through the task package
# `files/downloads/stored.rs` of `stored_path(Task, data_root, StoredFile::…)`. To read the output, adjust it，Do not add files here.
KNOWN_ARTIFACT_PATH_READERS: set[Path] = set()


def builds_artifact_paths(path: Path) -> bool:
    """`resolve_*` Product analysis function，Location where handwritten materials are stored（Focus only on the literal text, excluding the test code）。"""
    if ARTIFACT_PATH_RESOLVER.search(rust_boundary_source(path)):
        return True
    text = path.read_text(encoding="utf-8")
    test_at = rust_code_only(text).find("\n#[cfg(test)]")
    non_test = text if test_at < 0 else text[:test_at]
    return any(ARTIFACT_LAYOUT_LITERAL.search(literal) for literal in rust_string_literals(non_test))


def check_artifact_path_ownership(errors: list[str]) -> None:
    readers = set()
    for root in (Path("src/services"), Path("src/routes")):
        for path in scan_logical(root):
            if path.stem == "tests" or path.stem.endswith("_tests"):
                continue
            relative = rel(path)
            if any(is_rust_module_path(relative, owner) for owner in ARTIFACT_PATH_OWNERS):
                continue
            if builds_artifact_paths(path):
                readers.add(relative)
    files_root = extracted_domain_root("files")
    for path in scan_rs_files(files_root / "src"):
        if path.stem == "tests" or path.stem.endswith("_tests"):
            continue
        in_crate = path.relative_to(files_root / "src")
        if any(is_rust_module_path(in_crate, owner) for owner in FILES_ARTIFACT_PATH_OWNERS):
            continue
        if builds_artifact_paths(path):
            readers.add(Path(EXTRACTED_DOMAINS["files"]) / "src" / in_crate)
    for relative in sorted(readers - KNOWN_ARTIFACT_PATH_READERS):
        errors.append(
            f"{relative}: builds artifact paths itself (storage_paths::resolve_*, or a hard-coded "
            "artifact location such as \"ocr/normalized/document.v1.json\"); "
            "find stored job files with services::jobs::stored_path(job, data_root, StoredFile::…), "
            "download them through services::jobs downloads (`open`), or use services::files::artifacts"
        )
    for relative in sorted(KNOWN_ARTIFACT_PATH_READERS - readers):
        errors.append(
            f"{relative}: no longer builds artifact paths; remove it from KNOWN_ARTIFACT_PATH_READERS"
        )


# The only entry point for the task is the "Build" task：services/jobs/lifecycle/creation/submit.rs of `submit_job`（New Task）And
# `relaunch_in_place`（Existing tasks for in-place re-running）。 Default values, platform-specific models, validation, credential storage, pre-allocated page credit
# Deposit, assign to a book, launch，Each entry should only be written once. Previously, each of the five entrances was recorded separately，If you miss a deadline, things will go wrong（For example, a one-click translation feature needs to be implemented first
# Platform Model，User-provided key Accessed the server's credentials database）. Create tasks elsewhere，Adjust submit_job。
JOB_ENTRY_PRIMITIVE = re.compile(
    r"\bpersist_job_with_resources\s*\(|\bcreate_ocr_recovery_job_state\s*\(|\bruntime\s*\.\s*launch\s*\("
)
JOB_ENTRY_OWNER = Path("src/services/jobs/lifecycle/creation/submit.rs")


def check_job_entry_ownership(errors: list[str]) -> None:
    for root in (Path("src/services"), Path("src/routes"), Path("src/app")):
        for path in scan_logical(root):
            if path.stem == "tests" or path.stem.endswith("_tests"):
                continue
            relative = rel(path)
            if relative == JOB_ENTRY_OWNER:
                continue
            if JOB_ENTRY_PRIMITIVE.search(rust_boundary_source(path)):
                errors.append(
                    f"{relative}: persists or launches a new job itself; create jobs through "
                    "services::jobs::lifecycle::creation::submit_job (or relaunch_in_place for an existing job)"
                )


# Complete request submitted during task submission（`request_payload`）Only allow modules to directly modify its fields；Ask about the task elsewhere，
# Use retainpdf-core `models/job/questions.rs` Methods within（`job.source_job_id()`、`job.uses_model_executor()`……）。
# Pass the entire request as is to another function（Denoising, external projection, snapshot）No, not like that. After unpacking like this...，Other packages do not depend on the internal structure of the request.
REQUEST_PAYLOAD_FIELD_ACCESS = re.compile(r"\brequest_payload\s*\.\s*[a-z_]")
# 2026-10-16 Freeze：Create task（Evidence）、Repeat, Retry Phase, Virtual Reading Task Combination，All requests are either generated or rewritten. Only deletion is permitted, no additions；
# If an item is deleted, but still appears in the list, an error will occur. You need to read the contents of the request，Go questions.rs Add another method.
KNOWN_REQUEST_PAYLOAD_WRITERS = {
    Path("src/job_loading/merged.rs"),
    Path("src/services/jobs/actions/rerun.rs"),
    Path("src/services/jobs/actions/stage_retry.rs"),
    Path("src/services/jobs/actions/stage_retry_refine.rs"),
    Path("src/services/jobs/actions/stage_retry_request.rs"),
    Path("src/services/jobs/lifecycle/creation/ocr_credentials.rs"),
}


def check_request_payload_access(errors: list[str]) -> None:
    accessors = set()
    for path in scan_logical(Path("src")) + scan_rs_files(abs_src(Path("src/job_loading"))):
        relative = rel(path)
        if path.stem == "tests" or path.stem.endswith("_tests") or "tests" in relative.parts:
            continue
        if relative.parts[:2] in (("src", "api_tests"), ("src", "test_support")):
            continue
        if REQUEST_PAYLOAD_FIELD_ACCESS.search(rust_boundary_source(path)):
            accessors.add(relative)
    for relative in sorted(accessors - KNOWN_REQUEST_PAYLOAD_WRITERS):
        errors.append(
            f"{relative}: reaches into job.request_payload fields; ask the job instead "
            "(retainpdf-core models/job/questions.rs, e.g. job.source_job_id())"
        )
    for relative in sorted(KNOWN_REQUEST_PAYLOAD_WRITERS - accessors):
        errors.append(
            f"{relative}: no longer touches request_payload fields; remove it from KNOWN_REQUEST_PAYLOAD_WRITERS"
        )


# The paths specified in the rules must actually exist. If you have moved directories or extracted files,，Stale, pre-defined paths will not cause errors，It will only make that rule do nothing
# （Font items after unpacking the platform, which are no longer available src/app/state_recovery.rs、I cleaned out several months' worth of empty directories rust_api Below job_runner，This is how it all happened）。
# The following is the list of requirements"Prohibited"The path，Not included.
RULE_PATHS_MUST_NOT_EXIST = {
    Path("src/services/jobs/lifecycle/creation/context.rs"),
}
RULE_SOURCE = Path(__file__).resolve()


def check_rule_paths(errors: list[str]) -> None:
    source = RULE_SOURCE.read_text(encoding="utf-8")
    meta_start = source.find("\nRULE_PATHS_MUST_NOT_EXIST")
    body = source[:meta_start] if meta_start >= 0 else source
    for literal in sorted(set(re.findall(r'Path\("(src/[^"]+)"\)', body))):
        logical = Path(literal)
        if logical in RULE_PATHS_MUST_NOT_EXIST:
            continue
        physical = abs_src(logical)
        if not (physical.exists() or physical.with_suffix(".rs").exists()):
            errors.append(
                f"check_architecture.py: rule path {literal} does not exist; update the rule (it checks nothing now)"
            )
    for literal in sorted(RULE_PATHS_MUST_NOT_EXIST):
        if literal.as_posix() not in body:
            errors.append(f"check_architecture.py: RULE_PATHS_MUST_NOT_EXIST lists {literal}, which no rule uses")
    files_root = extracted_domain_root("files") / "src"
    for relative in (*FILES_ARTIFACT_BOUNDARY_FILES, *FILES_ARTIFACT_PATH_OWNERS):
        physical = files_root / relative
        if not (physical.exists() or physical.with_suffix(".rs").exists()):
            errors.append(
                f"check_architecture.py: rule path {EXTRACTED_DOMAINS['files']}/src/{relative.as_posix()} does not exist"
            )
    # The removed module（_CRATE_OF_MODULE）And the area that is hanging elsewhere（DOMAIN_MOUNTS）Cannot be written directly SRC_ROOT / ...，Must pass abs_src、scan_logical。
    for match in re.finditer(r'SRC_ROOT((?:\s*/\s*"[^"]+")+)', body):
        parts = re.findall(r'"([^"]+)"', match.group(1))
        moved_module = parts[0].removesuffix(".rs") in _CRATE_OF_MODULE
        mounted = parts[0] == "services" and len(parts) > 1 and parts[1] in DOMAIN_MOUNTS
        if moved_module or mounted:
            line = body[: match.start()].count("\n") + 1
            errors.append(
                f"check_architecture.py:{line}: SRC_ROOT / {' / '.join(parts)} bypasses the module map; "
                "use abs_src(Path(...)) or scan_logical(Path(...))"
            )
    for match in re.finditer(r'scan_rs_files\(SRC_ROOT(?:\s*/\s*"services")?\)', body):
        line = body[: match.start()].count("\n") + 1
        errors.append(
            f"check_architecture.py:{line}: scanning SRC_ROOT directly misses mounted domains; use scan_logical(Path(...))"
        )


def main() -> int:
    errors: list[str] = []
    check_appstate_boundaries(errors)
    check_route_runner_dependency(errors)
    check_route_input_extractors(errors)
    check_multipart_field_buffering(errors)
    check_jobs_route_deps_dedup(errors)
    check_route_state_resource_access(errors)
    check_route_service_imports(errors)
    check_route_model_boundary(errors)
    check_service_model_facade_boundaries(errors)
    check_upload_boundaries(errors)
    check_runtime_ownership(errors)
    check_jobs_dependency_boundaries(errors)
    check_process_runtime_deps_usage(errors)
    check_job_persist_deps_usage(errors)
    check_shared_artifact_presentation(errors)
    check_runtime_deps_module_boundary(errors)
    check_state_recovery_boundary(errors)
    check_lifecycle_helper_boundaries(errors)
    check_provider_markdown_fallback(errors)
    check_artifact_boundary_layer(errors)
    check_downloads_do_not_generate_artifacts(errors)
    check_stage_view_projection_boundary(errors)
    check_job_readiness_boundary(errors)
    check_translation_debug_boundary(errors)
    check_reader_regions_boundary(errors)
    check_summary_loaders_boundary(errors)
    check_ocr_flow_boundaries(errors)
    check_unconditional_job_writes(errors)
    check_failure_catalogue_covers_python_codes(errors)
    check_job_runner_boundary(errors)
    check_worker_command_boundary(errors)
    check_protocol_docs(errors)
    check_service_dependency_cycles(errors)
    check_service_domains(errors)
    check_domain_facades(errors)
    check_domain_dependency_direction(errors)
    check_request_payload_access(errors)
    check_rule_paths(errors)
    check_artifact_path_ownership(errors)
    check_job_entry_ownership(errors)

    if errors:
        print("rust_api architecture check failed:", file=sys.stderr)
        for item in errors:
            print(f"- {item}", file=sys.stderr)
        return 1

    print("rust_api architecture check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
