> English translation of [docs/core/frontend/status_smoke.md](../../../../../docs/core/frontend/status_smoke.md). The Chinese original is authoritative.

# Frontend Status Smoke Test

The purpose of this test is not to "take screenshots of the frontend pages," but to automatically verify:

- Whether the upload was successful.
- Whether `/api/v1/jobs` was successfully submitted.
- Whether the status labels displayed in the task details section on the frontend are progressing as expected.

Current script location:

- `frontend/web/scripts/frontend-status-smoke.mjs`

Current npm entry point:

```bash
cd frontend/web
npm run smoke:status -- --file ../../data/temPDF/test1.pdf
```

Repository-level fixed entry point:

```bash
./.github/scripts/smoke_frontend_status.sh
```

By default, the latest results are written to:

```text
docs/ops/reports/frontend-status-smoke-latest.json
```

## Default Behavior

The script automatically retrieves configurations in the following order:

1. Command-line arguments
2. Environment variables
3. `frontend/web/runtime-config.local.js`
4. `backend/pipeline/.env/*.env`

By default, the following are read:

- API Base: `frontend/web/runtime-config.local.js` / `frontend/web/runtime-config.js`
- `X-API-Key`: `frontend/web/runtime-config.local.js`
- Paddle token: `backend/pipeline/.env/paddle.env`
- MinerU token: `backend/pipeline/.env/mineru.env`
- Translation API key: `backend/pipeline/.env/deepseek.env`

## Common Examples

Run the complete `book` workflow:

```bash
cd frontend/web
npm run smoke:status -- --file ../../data/temPDF/test1.pdf
```

Specify the OCR provider:

```bash
cd frontend/web
npm run smoke:status -- \
  --file ../../data/temPDF/test1.pdf \
  --ocr-provider paddle
```

Run directly from the repository root:

```bash
./.github/scripts/smoke_frontend_status.sh data/temPDF/test1.pdf --ocr-provider paddle
```

Run only the translation process, without rendering:

```bash
cd frontend/web
npm run smoke:status -- \
  --file ../../data/temPDF/test1.pdf \
  --workflow translate \
  --expect-labels "OCR 中,翻译中,处理完成"
```

Specify the API endpoint and timeout:

```bash
cd frontend/web
npm run smoke:status -- \
  --file ../../data/temPDF/test1.pdf \
  --api-base http://127.0.0.1:41000 \
  --max-wait-ms 3600000
```

Output in JSON format:

```bash
cd frontend/web
npm run smoke:status -- \
  --file ../../data/temPDF/test1.pdf \
  --json
```

## Key Output

The script prints each status change, for example:

```text
2026-04-25T14:00:00.000Z | running | OCR 中 | 已完成第 3/12 页 OCR (Completed page 3/12 of OCR)
2026-04-25T14:00:20.000Z | running | 翻译中 | 已完成第 5/18 批翻译 (Completed translating batch 5/18)
2026-04-25T14:01:10.000Z | running | 渲染中 | 已完成第 9/12 页渲染 (Completed rendering page 9/12)
2026-04-25T14:01:30.000Z | succeeded | 处理完成 | 处理完成 (Processing complete)
```

The summary at the end includes:

- `job_id`
- `final_status`
- `observed_labels`
- `missing_labels`
- `event_count`

If any expected labels are missing, or the task does not ultimately `succeeded`, the script will return a non-zero exit code.

## Fixed Report

The repository-level script always writes to:

- `docs/ops/reports/frontend-status-smoke-latest.json`

The report includes:

- `jobId`
- `finalStatus`
- `observedLabels`
- `missingLabels`
- `observations`
- `eventSamples`

## Scope of Application

This smoke test primarily verifies the "frontend status mapping process":

- Whether the backend generates a job detail.
- What labels the frontend's status normalization logic will produce.
- Whether these labels actually appear in the actual process.

It does not verify browser layout, component animations, or the visibility of buttons, which are purely UI details. If those aspects need to be tested later, a separate Playwright test can be created for them.