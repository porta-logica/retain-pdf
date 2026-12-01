> English translation of [docs/core/contributing/ai-development.md](../../../../../docs/core/contributing/ai-development.md). The Chinese original is authoritative.

# AI-Assisted Development Guide

RetainPDF encourages the use of AI-assisted development. We recommend prioritizing coding agents like Codex or Claude Code that can read and write to the local repository, execute commands, and run tests, rather than simply having the model generate solutions in a chat window.

AI can improve efficiency, but it cannot replace judgment, testing, and ultimate responsibility. Contributors submitting pull requests must ensure that the changes adhere to the project's architecture, pass necessary checks, and can explain any potential risks.

## Recommended Tools

- Codex: Suitable for making code changes, refactoring, testing, documentation, and pre-release checks within the local repository.
- Claude Code: Suitable for reading long contexts of code, cross-file refactoring, generating tests, and summarizing complex changes.

Contributors are not required to use a specific tool, but if AI is used in development, please briefly explain in the pull request description which aspects of the process were assisted by AI, such as "assisted in generating tests," "assisted in organizing documentation," or "assisted in refactoring import boundaries."

## Recommended AI Skills

The following skills can be implemented as Codex skills, Claude Code commands, or as an agent checklist within the project.

### RetainPDF Project Context

Purpose: To help the AI understand the repository boundaries before making changes.

Should include:

- Project root directory: The root directory of the current product repository, avoiding hardcoded absolute paths.
- Backend source code: Run `.github/scripts/resolve_backend_source.py --json` to parse the self-contained packages within the current product commit.
- Major backend modules: `api/`, `ai/`, `pipeline/`, `translation/`, `contracts/`, `packages/` (Rust packages). Product integrations are located in `.github/`, `ops/deployment/docker/`, and `backend-package.json`.
- Rust workspace: `api` is the HTTP composition root, and stable boundaries are located in `backend/packages/` under `retainpdf-core`, `retainpdf-data`, `retainpdf-runner`, `retainpdf-proc`, and individual domain packages, as well as `backend/jobs` (`retain-jobsd`). Do not re-merge these responsibilities into `rust_api/src`.
- Core rules: Do not revert unrelated changes; use patches for manual edits; read adjacent code before making changes; run tests for each module.
- Documentation entry points: The root directory's `CONTRIBUTING.md` and `docs/core/contributing/README.md`.

### Rust API Boundary Checks

Purpose: To prevent the AI from mixing routes, services, runners, and databases.

The AI should be reminded:

- `src/app/router/*` should only be used for routing, and `src/routes/*` should only be used as HTTP adapters.
- Application use cases, facades, and security views/projections are located in the 8 domain packages (`backend/packages/retainpdf-<domain>`), and `src/services/mod.rs` is only responsible for connecting to them.
- `backend/packages/retainpdf-runner/src/job_runner/*` is responsible for runtime execution, while general process control is handled by `retainpdf-proc`.
- Database access is performed through the `retainpdf-data::Db` facade and domain submodules, and should not directly write SQL in routes or services.
- New API fields must be synchronized with the domain-specific API documentation, dual-mirrored JSON schemas, and producer/consumer contract tests.

Common checks:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
cargo fmt --manifest-path "$BACKEND_ROOT/api/Cargo.toml" --check
cargo test --locked --workspace --manifest-path "$BACKEND_ROOT/api/Cargo.toml"
python3 "$BACKEND_ROOT/api/scripts/check_architecture.py"
```

### Python Pipeline Boundary Checks

Purpose: To prevent the AI from introducing cross-layer imports or bypassing stable manifests.

The AI should be reminded:

- OCR raw payloads first go to `document_schema` and produce `document.v1`.
- `translation` should not import `rendering`.
- `rendering` only consumes the source PDF, translation manifest, per-page payloads, and render specs.
- When adding new formulas, terms, bounding boxes, or rendering strategies, include a minimal regression test.

Common checks:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/translation" -q
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/rendering" -q
```

### Frontend and Desktop Synchronization

Purpose: To prevent the AI from only modifying the web source code and forgetting the desktop bundle.

The AI should be reminded:

- After modifying `frontend/web/**`, run `npm --prefix frontend/desktop run verify-frontend-sync`.
- Do not only modify `frontend/desktop/app/frontend/**`.
- `frontend/web-react/` is a migration area and is not intended to replace `frontend/web/` by default.
- The default local static frontend port is `40001`.

Common checks:

```bash
npm --prefix frontend/web run build
npm --prefix frontend/desktop run verify-frontend-sync
```

### Test and Regression Generation

Purpose: To help professional testers turn issues into reproducible use cases.

The AI should output:

- Environment, version, provider, workflow.
- Whether the sample is publicly available.
- Page number, bounding box, screenshot, job ID.
- Replication steps, expected result, actual result.
- Minimal fixture or automation test suggestions.

### Documentation Consistency Checks

Purpose: To prevent documentation from becoming outdated after code changes.

The AI should check:

- Whether API fields, request responses, and error codes are synchronized with `docs/api/` (the sole external interface documentation).
- Whether internal implementation details are synchronized with `docs/core/api/`.
- Whether Rust boundaries are synchronized with `docs/core/rust_api/`.
- Whether the shared schema is byte-identical to `backend/contracts` and `contracts`.
- Whether Python boundaries are synchronized with `docs/core/python/`.
- Whether frontend, Docker, and desktop ports and commands are consistent.
- Whether the root directory's `CONTRIBUTING.md` is still just a brief introduction.

## Recommended Workflow

1. Have the AI first read the relevant sub-documents before making any code changes.
2. Ask the AI to provide the scope of impact and a verification plan.
3. Have the AI submit small patches, avoiding unnecessary formatting.
4. Run the corresponding tests or checks.
5. Have the AI perform a review: focusing on cross-layer dependencies, backward compatibility, test gaps, and documentation gaps.
6. Manually confirm the output, risks, and pull request description.

## Prompt Suggestions

You can directly tell Codex or Claude Code the following:

```text
You are working within the RetainPDF repository. First, read CONTRIBUTING.md and the relevant `docs/core/contributing` sub-documents.
Only modify files related to the task at hand and do not revert unrelated changes.
Before making changes, explain the scope of impact. After making changes, run the corresponding tests.
If you cannot run the tests, explain the reason and any remaining risks.
```

For the backend:

```text
Check if this Rust API change violates the routes -> services -> job_runner/db boundary.
Pay particular attention to whether the route includes business JSON, whether the service directly depends on the HTTP response, or whether the job runner indirectly depends on the service.
Provide the file and line number, and directly fix the issue if necessary.
```

For Python:

```text
Check if `translation`, `rendering`, or `ocr_provider` have any cross-layer imports.
`translation` should not import `render`.
If data needs to be shared, use a manifest/spec/document.v1.
```

For testing:

```text
Convert this bug report into a reproducible test case.
It should include the environment, sample, page number, bounding box, replication steps, expected result, actual result, and suggested automation test location.
```

## Important Notes

- AI-generated code must be reviewed by a human.
- The AI should not submit real user files, private tokens, local databases, or large runtime artifacts.
- When refactoring, the AI must explain which redundant or coupled code is being replaced and should not add new abstractions simply to make the code "appear more generic."
- When the AI modifies the release, Docker, or desktop build processes, it must also explain how to roll back and verify the changes.