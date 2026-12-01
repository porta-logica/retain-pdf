> English translation of [docs/core/contributing/process-and-style.md](../../../../../docs/core/contributing/process-and-style.md). The Chinese original is authoritative.

# Issue, Pull Request, Code Style, and Release Notes

## Issue Process

When submitting a bug report, please include as much of the following as possible:

- RetainPDF version and how it's being run (desktop, Docker, or local development).
- Operating system and browser.
- OCR provider, model provider, and task workflow.
- job_id, failure stage, error summary, or screenshot.
- Steps to reproduce the issue.
- Expected result and actual result.
- If the report involves PDF samples, indicate whether they can be made public. If not, provide a minimized screenshot, page number, bounding box, or a sanitized sample.

When submitting a feature request, please include as much of the following as possible:

- Use case.
- How you envision the feature being exposed through the frontend, API, or command line.
- Whether the feature needs to be compatible with existing jobs, artifacts, readers, libraries, or Docker deployments.
- Modules that might be affected.

For security issues, key leaks, or privacy data concerns, do not post them directly in a public issue. Please contact the maintainers first through the communication channels listed in the README or via a private channel on GitHub. If you must submit an issue publicly, only describe the scope of the impact and do not include keys, real files, or user-identifiable data.

## Pull Request Process

Recommended process:

1.  Before starting work, open an issue or discuss your proposed solution in an existing issue, especially for changes that span Rust, Python, frontend, web, or Docker.
2.  Create a new branch from the latest `main` branch.
3.  Keep your pull request focused, addressing only one topic at a time.
4.  Include tests or explain why tests are temporarily unavailable with any code changes.
5.  Update relevant documentation.
6.  Clearly describe the changes in the pull request description, including what was changed, why, and how to verify it.

The pull request description should include:

```md
## Changes

- ...

## Verification

- [ ] npm run test:api
- [ ] BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)" && python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
- [ ] npm --prefix frontend/desktop run verify-frontend-sync

## Risks

- ...
```

If the pull request changes user-visible behavior, please include screenshots, API examples, sample job IDs, or before-and-after comparisons.

## Adhering to Existing Style

"Adhering to existing module styles and naming conventions" means:

-   Look for 2-3 similar implementations in the same directory and follow their naming conventions, error handling, return types, testing practices, and file organization.
-   If existing modules use names like `*_view`, `*_payload`, `*_manifest`, or `*_contract`, try to use the same naming scheme for new fields or helper functions instead of creating a new set of names like `dto/result/response/entity`.
-   Avoid reverting to passing the entire `AppState`, global config, or a large dictionary when existing code uses narrow dependency parameters.
-   Avoid temporarily concatenating JSON in the route if existing APIs use a view/projection layer.
-   Avoid bypassing existing Python pipeline stages, manifests, or document.v1 to read the raw JSON from the provider.

## When to Introduce Abstractions

Avoid introducing new abstraction layers for small, isolated requirements. The following situations typically do not warrant new framework-level abstractions:

-   Adding a single field, button, download link, or validation branch.
-   Having only two call sites with minor code duplication.
-   Simply making names "more generic" without reducing actual complexity.
-   Wrapping clear sequential logic in multiple layers of classes, factories, or managers.

You can introduce abstractions when:

-   The same logic is repeated in more than three places, and it's easy to miss during modifications.
-   Existing functions have become overly complex, mixing IO, strategies, data transformations, and error handling, making them difficult to test.
-   The new abstraction can narrow down cross-layer dependencies, such as moving business logic from the route to a service.
-   The new abstraction can establish a stable contract, such as an artifact manifest, reader region, or translation diagnostics.

When introducing a new abstraction, explain in the pull request description:

-   What existing code or dependencies it replaces.
-   Which layer it belongs to.
-   Which modules are allowed to depend on it, and which modules should not.

## Scope of Changes

-   Do not mix unrelated refactoring with feature-related changes in a pull request. Function fixes, renames, directory migrations, and formatting should be separated.
-   Avoid making sweeping changes to unrelated files, sorting imports, rearranging CSS, or rewriting historical logic unless that is the goal of the pull request.
-   Do not commit local keys, tokens, real user files, the `data/db/jobs.db` database, large amounts of output from `data/jobs/*`, the `tmp/*` directory, or large experimental output files.

## Performance and Large Sample Changes

Changes to rendering, PDF processing, batch translation, or OCR adapters can significantly impact performance with PDFs of 500 pages or more. When performance is involved, please provide:

-   Sample page count and file type.
-   Old and new processing times.
-   The command or job ID used.
-   Whether the output PDF content, size, or initial preview experience has changed.

Large samples, temporary CSV files, and benchmark outputs should be placed in the `experiments/` or `tmp/` directories and should not be committed to the repository by default.

## Release and Maintenance

Regular contributors typically do not need to create tags or release packages. Maintainers will perform version commits, tagging, GitHub pushes, desktop synchronization, and Docker/release processes separately when releasing.

If your pull request affects the release package, please indicate in the pull request description:

-   Whether it affects the desktop bundle.
-   Whether it affects the Docker runtime configuration.
-   Whether it requires database migration or compatibility with old jobs.
-   Whether it requires updating the README, API documentation, or user installation instructions.

Release, Docker deployment, and online maintenance logs are available in the [Operations and Process Documentation](../../ops/README.md) and the Docker documentation.