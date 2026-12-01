> English translation of [docs/core/contributing/testing.md](../../../../../docs/core/contributing/testing.md). The Chinese original is authoritative.

# Contribution Guidelines for Testing

Contributions to testing are just as important as contributions to code. Professional testers don't necessarily need to understand the entire internal implementation to contribute valuable work.

## What You Can Contribute

- Publicly available or anonymized PDF samples, along with the expected behavior, page numbers, bounding boxes (bboxes), screenshots, and job IDs.
- Regression test cases for OCR normalization, translation, formula protection, rendering, downloading, the reader, the library, and resume processing.
- Performance benchmarks for large sample sizes, such as the processing time, memory usage, and output size for 100, 500, and 1000-page PDFs.
- End-to-end acceptance checklists, such as for the initial launch on the desktop, Docker upgrades, retry mechanisms after network interruptions, token errors, task cancellations, re-rendering, and batch deletions.
- Manual test reports, including the environment, version, reproduction steps, expected results, actual results, and attachments.
- Automated test scripts or fixtures, but these must not contain private tokens, real user files, or content that cannot be made public.

## Suggested Format for Test Issues

```md
## Environment

- RetainPDF Version:
- Execution Method: Desktop / Docker / Local Development
- Operating System and Browser:
- OCR Provider:
- Model Provider:

## Sample

- Is Publicly Available:
- Number of Pages:
- Relevant Page Numbers / Bounding Boxes:
- Job ID:

## Steps

1. ...
2. ...

## Expected Result

...

## Actual Result

...

## Attachments

- Screenshots / Anonymized PDF / Logs / Event Stream Snippets
```

## Suggested Practices for Test Pull Requests (PRs)

- Keep fixtures as small as possible. If a problem can be reproduced with 1 to 3 pages, don't submit the entire book.
- Large files, batches of PDFs, and benchmark outputs should typically be placed in the `experiments/` directory or linked externally. Only small sample sizes that are explicitly needed for automated testing should be submitted to the repository.
- When adding new tests, explain which bug, module, or user flow they protect against.
- For performance tests, clearly state the machine environment, sample page count, command used, old processing time, new processing time, and the acceptable range of variation.
- For visual/rendering issues, try to include the page number, bounding box, screenshot, and expected behavior. Simply saying "it looks wrong" makes it difficult to create a regression test.

## Common Test Entry Points

Rust API:

```bash
npm run test:api
```

Python:

```bash
BACKEND_ROOT="$(python3 .github/scripts/resolve_backend_source.py --print-path)"
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/translation" -q
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/document_schema" -q
uv run --project "$BACKEND_ROOT" python -m pytest "$BACKEND_ROOT/pipeline/devtools/tests/rendering" -q
python3 "$BACKEND_ROOT/pipeline/devtools/check_pipeline_architecture.py"
```

Frontend and Desktop:

```bash
npm --prefix frontend/web test
npm --prefix frontend/web run build
npm --prefix frontend/desktop run verify-frontend-sync
```

`npm --prefix frontend/web test` uses the Node native test runner and prioritizes regression tests for pure functions that do not depend on the browser or backend services, such as task progress and status formatting.

The frontend end-to-end status smoke test actually submits tasks and typically requires a local Rust API, OCR token, model key, and sample PDF. Run this only if you have these prerequisites:

```bash
cd frontend/web
npm run smoke:status -- --file ../data/temPDF/test1.pdf
```